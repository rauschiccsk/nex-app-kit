"""AppKit — the template's server in one object. An app on the template creates it once and mounts it:

    kit = AppKit(
        manifest=load_manifest(BASE_DIR / "app.manifest.json"),
        version=settings.app_version,
        session_factory=SessionLocal,
        settings=[SettingDefinition(key="search_limit", default="20", value_type="int", label="Počet výsledkov",
                                    description="Koľko výsledkov ukáže hľadanie.", min=1, max=100)],
        docs_dir=BASE_DIR / "docs",
        manager=ManagerLink.from_env() if manifest.auth == "manager" else None,
    )
    kit.install(app)                     # the standard interface under /api/v1
    kit.upgrade_database(engine)         # the kit's own tables, before the app's migrations
    kit.bootstrap_admin(os.environ.get("ADMIN_INITIAL_PASSWORD"))   # own password: the first admin

The app's own routes ask for the signed-in person with ``Depends(kit.current_user)`` (or ``kit.require_admin``)
and read its settings with ``kit.settings.get_int("search_limit")``."""

from __future__ import annotations

import dataclasses
import logging
import uuid
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Request
from sqlalchemy import select, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session as Db

from . import claude, protected
from .errors import KitError, forbidden, kit_error_handler, not_signed_in
from .i18n import DEFAULT_LANGUAGE, check_server_messages, use_app_messages
from .installation import Installation
from .manager import ManagerLink
from .manifest import Manifest
from .migrate import upgrade_database
from .models import AgentSetting, User
from .passwords import hash_password
from .sessions import SAFE_METHODS, AccountChanged, Sessions, same_origin
from .system_settings import SettingChanged, SettingDefinition, SystemSettings, check_definitions
from .web import WebSessions

logger = logging.getLogger("nex_app_kit")

ADMIN_USERNAME = "admin"
#: DEV-746: how long past its time cap a question that forgets its marks counts as running — its answer is put back in
#: that time; after it, a process that fell over no longer holds the marks it used.
MARKS_MARGIN_SECONDS = 60
ADMIN_ROLE = "admin"


@dataclass(frozen=True)
class AgentChoice:
    """What an agent role runs with; ``None`` = the app's own default."""

    model: str | None
    effort: str | None


#: What the app is told when an admin changed what an agent role runs with in Nastavenia → Agenti — ``(db, role, old,
#: new, person)``, inside the same transaction, so the app's own record of the change (its diary) stands or falls with
#: the change (DEV-814). NEX Archive keeps every change of its settings, the AI's model and effort among them, in its
#: activity record; without this it could only compare the kit's tables.
AgentChanged = Callable[[Db, str, AgentChoice, AgentChoice, User], None]


def _utcnow() -> datetime:
    return datetime.now(UTC)


class AppKit:
    def __init__(
        self,
        *,
        manifest: Manifest,
        version: str,
        session_factory: Callable[[], Db],
        settings: Iterable[SettingDefinition] = (),
        docs_dir: Path | None = None,
        secure_cookies: bool = True,
        manager: ManagerLink | None = None,
        clock: Callable[[], datetime] = _utcnow,
        bcrypt_rounds: int = 12,
        after_launch: str = "/",
        on_setting_change: SettingChanged | None = None,
        on_account_change: AccountChanged | None = None,
        on_agent_change: AgentChanged | None = None,
        server_messages: Mapping[str, Mapping[str, str]] | None = None,
    ) -> None:
        definitions = list(settings)
        problems = check_definitions(definitions)
        # DEV-415: the app's own server sentences, in every language it speaks — or it does not start.
        problems.extend(check_server_messages(server_messages or {}, list(manifest.languages)))
        if manifest.auth == "password" and manager is not None:
            problems.append(
                "Aplikácia má vlastné heslo (auth: password), prepojenie s NEX Managerom (manager) nepatrí k nej."
            )
        if problems:
            raise ValueError("AppKit nie je nastavený správne:\n- " + "\n- ".join(problems))
        use_app_messages(server_messages or {}, manifest.languages[0] if manifest.languages else DEFAULT_LANGUAGE)
        if manifest.auth == "manager" and manager is None:
            # The first deploy of a launched app often comes before its NEX Manager is paired (the cockpit says so as
            # a warning). The app starts; the launch says the pairing is missing.
            logger.warning("Launched from NEX Manager, but not paired with it: the launch answers 503")
        self.manifest = manifest
        self.version = version
        self.docs_dir = docs_dir
        self.manager = manager
        self.clock = clock
        self.bcrypt_rounds = bcrypt_rounds
        self.after_launch = after_launch
        self.on_agent_change = on_agent_change
        self._session_factory = session_factory
        self.settings = SystemSettings(definitions, session_factory, clock, on_change=on_setting_change)
        self.sessions = Sessions(self.settings, clock, secure_cookies, manager, on_account_change)
        # DEV-523: the web's own sessions — used only when the manifest says the app has a web.
        self.web_sessions = WebSessions(self.settings, clock, secure_cookies)
        #: The account signed in to the web (a dependency, set when the web is mounted); ``None`` without a web.
        self.web_account = None

        def db() -> Iterator[Db]:
            session = session_factory()
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise
            finally:
                session.close()

        def signed_in(request: Request, session: Db = Depends(db)) -> User:
            return self._signed_in(request, session, password_change_allowed=True)

        def current_user(request: Request, session: Db = Depends(db)) -> User:
            return self._signed_in(request, session, password_change_allowed=False)

        def require_admin(user: User = Depends(current_user)) -> User:
            if user.role != ADMIN_ROLE:
                raise forbidden("kit.server.adminOnly")
            return user

        #: The database session of a request; committed when the request succeeds.
        self.db = db
        #: Signed in — also while a password change is still due (Moje konto, the password form, logout).
        self.signed_in = signed_in
        #: Signed in and nothing due — every other route, the app's own included.
        self.current_user = current_user
        self.require_admin = require_admin

        from .routes import build_router

        self.router = build_router(self)
        if manifest.web:
            from .web import build_web_router

            self.router.include_router(build_web_router(self))
        if manifest.guide:
            from .guide import build_guide_router

            self.router.include_router(build_guide_router(self))

    # ── who is asking ──────────────────────────────────────────────────────────────────────────────
    def _signed_in(self, request: Request, db: Db, *, password_change_allowed: bool) -> User:
        found = self.sessions.resolve(db, request)
        if found is None:
            if self.manifest.auth == "manager":
                raise not_signed_in("kit.server.managerExpired")
            raise not_signed_in("kit.server.notSignedIn")
        session, user = found
        if request.method not in SAFE_METHODS and not same_origin(request):
            raise KitError(403, "KIT-ORIGIN", "kit.server.origin")
        if user.must_change_password and not password_change_allowed:
            raise KitError(403, "KIT-PASSWORD-CHANGE", "kit.server.passwordChangeFirst")
        request.state.kit_session = session
        return user

    # ── mounting and start ─────────────────────────────────────────────────────────────────────────
    def install(self, app: FastAPI, prefix: str = "/api/v1") -> None:
        app.include_router(self.router, prefix=prefix)
        app.add_exception_handler(KitError, kit_error_handler)
        # DEV-394: a refusal is said in the language the request asks for, among the app's; else the installation's.
        app.state.nex_languages = tuple(self.manifest.languages)
        app.state.nex_language = Installation.from_env().language
        # The same health answer at /health too — the cockpit's probes and the Docker healthcheck ask there.
        health = next(r for r in self.router.routes if getattr(r, "path", None) == "/health")
        app.add_api_route("/health", health.endpoint, methods=["GET"], include_in_schema=False)

    def upgrade_database(self, bind: Engine | Connection) -> None:
        """Create or bring up to date the kit's own tables (its own record ``kit_alembic_version``)."""
        upgrade_database(bind)

    def bootstrap_admin(self, initial_password: str | None) -> bool:
        """Own password: the first admin, ``admin`` with the initial password and a password change due at the first
        sign-in. Nothing happens when the admin exists (the password is never overwritten) or no password is given."""
        if self.manifest.auth != "password":
            return False
        if not initial_password:
            logger.info("Admin bootstrap skipped: no initial password")
            return False
        with self._session_factory() as db:
            if db.scalars(select(User).where(User.username == ADMIN_USERNAME)).first() is not None:
                return False
            now = self.clock()
            db.add(
                User(
                    username=ADMIN_USERNAME,
                    password_hash=hash_password(initial_password, self.bcrypt_rounds),
                    role=ADMIN_ROLE,
                    is_active=True,
                    must_change_password=True,
                    failed_logins=0,
                    source="local",
                    created_at=now,
                    updated_at=now,
                )
            )
            db.commit()
        return True

    # ── for the app's own code ─────────────────────────────────────────────────────────────────────
    def ask(
        self,
        prompt: str,
        *,
        family: str = "sonnet",
        effort: str | None = None,
        system: str | None = None,
        schema: Mapping[str, Any] | None = None,
        images: Sequence[claude.Image] = (),
        timeout: float = claude.DEFAULT_TIMEOUT_SECONDS,
        known: Mapping[str, Iterable[str]] | None = None,
        unprotected: str | None = None,
        forget_marks: bool = False,
    ) -> claude.Answer:
        """DEV-707 — one turn with Claude (``claude.ask``), protected. Before it goes, every protected value of the
        prompt and the system prompt becomes its mark (``[OSOBA-0012]``): the values of the app's columns named in the
        manifest (``protected``), the values the code gives (*known*, by kind) and everything protected by its shape
        (``protected.find``). The table of marks stays in the app's database; Claude's answer — its text and structured
        data — comes back with the values. Protected data left after the replacement stops the turn
        (``PROTECTED_DATA_LEFT``).

        *effort* — DEV-746: the effort of Settings → Agents (``claude.EFFORTS``), ``None`` = Claude Code's own.

        *forget_marks* — DEV-746: the marks of this question do not outlive it. After the answer is put back — also
        when the question failed — they are deleted unless another running question uses them or a question that keeps
        its marks gave or used them; after a process fell over, the next question deletes them once the time cap and
        :data:`MARKS_MARGIN_SECONDS` passed. Every protected question first deletes such leftovers.

        *unprotected* — the turn goes as it is, only with a reason the code says (a picture of an invoice cannot be
        replaced); the log says the reason, never the text. A picture without it is refused — it cannot be protected."""
        chosen = {"effort": effort} if effort is not None else {}
        if unprotected is not None:
            if not unprotected.strip():
                raise ValueError("an unprotected turn says why (unprotected='…')")
            logger.info("Claude turn without protection — %s", unprotected.strip())
            return claude.ask(
                prompt, family=family, system=system, schema=schema, images=images, timeout=timeout, **chosen
            )
        if images:
            raise ValueError("a picture cannot be protected — say why it goes as it is (unprotected='…')")
        question = uuid.uuid4() if forget_marks else None
        until = self.clock() + timedelta(seconds=timeout + MARKS_MARGIN_SECONDS) if forget_marks else None
        with self._session_factory() as db:
            protected.forget(db, self.clock())  # holds the lock of the table of marks until the commit
            table = protected.DbPseudonyms(db, question=question, until=until)
            # DEV-784: made ready once — the question and the system sentence are replaced and checked with it.
            lists = protected.Listing.of(protected.merge(self._protected_values(db), known))
            safe = protected.pseudonymize(prompt, table, lists)
            safe_system = protected.pseudonymize(system, table, lists) if system else None
            left = protected.find(safe.text, lists) + (protected.find(safe_system.text, lists) if safe_system else [])
            db.commit()
        try:
            if left:
                kinds = ", ".join(sorted({finding.kind for finding in left}))
                logger.warning("Claude turn stopped — protected data left after the replacement: %s", kinds)
                raise claude.ClaudeFailure(claude.PROTECTED_DATA_LEFT, kinds)
            counts = dict(safe.counts)
            for kind, count in (safe_system.counts if safe_system else {}).items():
                counts[kind] = counts.get(kind, 0) + count
            logger.info(
                "Claude turn protected — %s", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "nothing"
            )
            answer = claude.ask(
                safe.text,
                family=family,
                system=safe_system.text if safe_system else None,
                schema=schema,
                timeout=timeout,
                **chosen,
            )
            with self._session_factory() as db:
                table = protected.DbPseudonyms(db)
                return dataclasses.replace(
                    answer,
                    text=protected.restore(answer.text, table),
                    data=protected.restore_data(answer.data, table),
                    protected=counts,
                )
        finally:
            if question is not None:
                with self._session_factory() as db:
                    protected.forget(db, self.clock(), question)
                    db.commit()

    def _protected_values(self, db: Db) -> dict[str, list[str]]:
        """DEV-707 — the values of the app's columns the manifest names as protected, by kind."""
        values: dict[str, list[str]] = {}
        for source in self.manifest.protected:
            # The names were checked by the manifest (small letters, digits, underscores) — never a value of a person.
            rows = db.execute(
                text(
                    f'SELECT DISTINCT "{source.column}" FROM "{source.table}" '  # noqa: S608
                    f'WHERE "{source.column}" IS NOT NULL'
                )
            ).scalars()
            values.setdefault(source.kind, []).extend(str(value) for value in rows)
        return values

    def agent_choice(self, role: str) -> AgentChoice:
        if role not in {r.id for r in self.manifest.ai_roles}:
            raise ValueError(f"Rola agenta „{role}“ nie je v manifeste.")
        with self._session_factory() as db:
            row = db.get(AgentSetting, role)
        return AgentChoice(model=(row.model or None) if row else None, effort=(row.effort or None) if row else None)

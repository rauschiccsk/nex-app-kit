"""The app's manifest as the server reads it — the same file the frontend reads (``app.manifest.json``).

The server needs three facts from it: which template, how people sign in (own password or launched from NEX
Manager) and which agent roles the app runs. A wrong value stops the server before it starts, with every problem in
one sentence each — the same sentences the frontend's ``defineApp`` says (the shared cases in
``tests/manifest_cases.json`` are run by both)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

#: The templates the kit knows — the same list as ``src/templates/ids.ts`` of the frontend.
TEMPLATE_IDS = ("nsv-standard",)
AUTH_MODES = ("password", "manager")
#: DEV-394 — the languages the template speaks (``i18n.LANGUAGES``, nex-shared's ``LANGUAGES``).
KNOWN_LANGUAGES = ("sk", "hu", "en")

AuthMode = Literal["password", "manager"]
#: DEV-707 — a table or column the manifest names: small letters, digits and underscores, as SQL names them unquoted.
_SQL_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
#: DEV-707 — the kinds a table's column may hold (``protected.KINDS`` without passwords — no app keeps a list of them).
PROTECTED_KINDS = ("person", "company", "address", "email", "phone", "iban", "birth_number", "ico", "dic", "ic_dph")


@dataclass(frozen=True)
class ProtectedSource:
    """DEV-707 — a column of the app's table whose values are protected (people, companies, addresses …): every value
    in it is replaced by its mark before a question goes to AI."""

    table: str
    column: str
    kind: str


@dataclass(frozen=True)
class AgentRole:
    id: str
    label: str


@dataclass(frozen=True)
class Manifest:
    template: str
    name: str
    auth: AuthMode
    ai_roles: tuple[AgentRole, ...]
    #: DEV-394 — the languages the app speaks, its main one first.
    languages: tuple[str, ...] = ("sk",)
    #: DEV-523 — the app has a web (``web/``) beside its administration: own accounts, sign-in by e-mail.
    web: bool = False
    #: DEV-535 — Sprievodca: on unless the app says ``"guide": false`` (DEV-737: chosen when the project is founded).
    guide: bool = True
    #: DEV-707 — the app's columns with protected values, replaced by marks before every question to AI.
    protected: tuple[ProtectedSource, ...] = ()

    @property
    def ai(self) -> bool:
        return bool(self.ai_roles)


class ManifestError(ValueError):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("Manifest aplikácie nie je v poriadku:\n- " + "\n- ".join(problems))
        self.problems = problems


def _duplicates(values: list[str]) -> list[str]:
    seen: set[str] = set()
    twice: list[str] = []
    for value in values:
        if value in seen and value not in twice:
            twice.append(value)
        seen.add(value)
    return twice


def manifest_from_data(data: Any) -> Manifest:
    if not isinstance(data, dict):
        raise ManifestError(["Manifest musí byť objekt JSON."])
    problems: list[str] = []
    template = data.get("template")
    if template not in TEMPLATE_IDS:
        problems.append(f"Šablóna „{template}“ neexistuje — sú tieto: {', '.join(TEMPLATE_IDS)}.")
    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        problems.append("Chýba názov aplikácie (name).")
    auth = data.get("auth")
    if auth not in AUTH_MODES:
        problems.append(
            "Spôsob prihlásenia (auth) je „password“ (vlastné heslo) alebo „manager“ (spustenie z NEX Managera), "
            f"nie „{auth}“."
        )
    roles: list[AgentRole] = []
    ai = data.get("ai", False)
    if ai:
        raw = ai.get("roles") if isinstance(ai, dict) else None
        if not raw:
            problems.append("Aplikácia s AI (ai) menuje aspoň jednu rolu agenta.")
        else:
            roles = [AgentRole(id=str(r.get("id", "")), label=str(r.get("label", ""))) for r in raw]
            for role_id in _duplicates([r.id for r in roles]):
                problems.append(f"Rola agenta „{role_id}“ je uvedená dvakrát.")
    languages = data.get("languages", ["sk"])
    if not isinstance(languages, list) or not all(isinstance(code, str) for code in languages):
        languages = []
        problems.append("Zoznam jazykov (languages) je prázdny — aplikácia hovorí aspoň jedným.")
    elif not languages:
        problems.append("Zoznam jazykov (languages) je prázdny — aplikácia hovorí aspoň jedným.")
    for code in languages:
        if code not in KNOWN_LANGUAGES:
            problems.append(f"Jazyk „{code}“ šablóna nepozná — pozná tieto: {', '.join(KNOWN_LANGUAGES)}.")
    for code in _duplicates(languages):
        problems.append(f"Jazyk „{code}“ je uvedený dvakrát.")
    web = data.get("web", False)
    if not isinstance(web, bool):
        problems.append("Webový frontend (web) je true alebo false.")
    elif web and auth == "manager":
        problems.append(
            "Webový frontend (web) má len aplikácia s vlastným heslom (auth „password“) — web sa prihlasuje e-mailom."
        )
    guide = data.get("guide", True)
    if not isinstance(guide, bool):
        problems.append("Sprievodca (guide) je true alebo false.")
    protected = _protected_sources(data.get("protected", []), problems)
    if problems:
        raise ManifestError(problems)
    return Manifest(
        template=template,
        name=name,
        auth=auth,
        ai_roles=tuple(roles),
        languages=tuple(languages),
        web=web is True,
        guide=guide is not False,
        protected=protected,
    )


def _protected_sources(raw: Any, problems: list[str]) -> tuple[ProtectedSource, ...]:
    """DEV-707 — ``"protected": [{"table": "suppliers", "column": "name", "kind": "company"}, …]``."""
    if not isinstance(raw, list):
        problems.append("Chránené údaje (protected) sú zoznam stĺpcov — table, column, kind.")
        return ()
    sources: list[ProtectedSource] = []
    for item in raw:
        table = item.get("table") if isinstance(item, dict) else None
        column = item.get("column") if isinstance(item, dict) else None
        kind = item.get("kind") if isinstance(item, dict) else None
        if not (
            isinstance(table, str) and _SQL_NAME.match(table) and isinstance(column, str) and _SQL_NAME.match(column)
        ):
            problems.append(
                f"Chránený stĺpec {json.dumps(item, ensure_ascii=False)} nemá tabuľku a stĺpec malými písmenami, "
                "číslicami a podčiarknikmi (table, column)."
            )
            continue
        if kind not in PROTECTED_KINDS:
            problems.append(f"Druh chránených údajov „{kind}“ v {table}.{column} šablóna nepozná — pozná tieto: "
                            f"{', '.join(PROTECTED_KINDS)}.")  # fmt: skip
            continue
        sources.append(ProtectedSource(table=table, column=column, kind=kind))
    return tuple(sources)


def load_manifest(path: str | Path) -> Manifest:
    """Read and check ``app.manifest.json``; a missing or broken file is said in a sentence too."""
    file = Path(path)
    try:
        text = file.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ManifestError([f"Manifest aplikácie {file} neexistuje."]) from None
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ManifestError([f"Manifest aplikácie {file} nie je platný JSON (riadok {exc.lineno})."]) from None
    return manifest_from_data(data)

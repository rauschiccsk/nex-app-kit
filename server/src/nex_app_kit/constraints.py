"""DEV-785 — a broken constraint of the database is an ``IntegrityError`` whichever driver an app runs on.

PEP 249 names a broken constraint ``IntegrityError`` and psycopg keeps to it. pg8000 (1.31) does so only for a unique
key (SQLSTATE 23505): a foreign key (23503), a check (23514), NOT NULL (23502) or an exclusion (23P01) comes as
``ProgrammingError``. Every app on the kit runs on pg8000 (``scaffold/nsv-standard/backend/pyproject.toml``), so an
``except IntegrityError`` — in the kit and in the apps — missed all of them but the unique key: on 17.12.2026 deleting
an account a record of Orthodox Register points at ended in an error of the server instead of 409 KIT-USER-IN-USE.
The kit's own tests ran on psycopg and could not see it; they run on pg8000 now.

:func:`install` — done when the kit is imported — makes every engine of the process raise the whole class 23 as
``IntegrityError``, the original error of the driver kept as ``orig``."""

from __future__ import annotations

from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

#: SQLSTATE class 23 — integrity constraint violation (PostgreSQL, appendix A „Error codes“).
INTEGRITY_CLASS = "23"


def sqlstate(error: BaseException | None) -> str | None:
    """The SQLSTATE of a driver's error — psycopg names it ``sqlstate``, pg8000 keeps it under ``C`` in its first
    argument; ``None`` when the error carries none."""
    if error is None:
        return None
    code = getattr(error, "sqlstate", None) or getattr(error, "pgcode", None)
    if not code and error.args and isinstance(error.args[0], dict):
        code = error.args[0].get("C")
    return str(code) if code else None


def _as_integrity_error(context: Any) -> None:
    """``handle_error`` of every engine: a broken constraint the driver reported otherwise is raised as
    ``IntegrityError``; every other error goes on as it is."""
    raised = context.sqlalchemy_exception
    if raised is None or isinstance(raised, IntegrityError):
        return
    original = context.original_exception
    if not (sqlstate(original) or "").startswith(INTEGRITY_CLASS):
        return
    raise IntegrityError(
        context.statement,
        context.parameters,
        original,
        hide_parameters=getattr(raised, "hide_parameters", False),
        connection_invalidated=context.is_disconnect,
        ismulti=getattr(raised, "ismulti", None),
    ) from original


def install() -> None:
    """Every engine of the process — the app's, the migrations', a test's — reports a broken constraint as
    ``IntegrityError``; a second call changes nothing."""
    if not event.contains(Engine, "handle_error", _as_integrity_error):
        event.listen(Engine, "handle_error", _as_integrity_error)

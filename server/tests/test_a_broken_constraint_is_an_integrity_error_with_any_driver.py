"""DEV-785 — a broken constraint of the database is an ``IntegrityError`` on pg8000 as on psycopg.

17.12.2026 Orthodox Register 0.2.0: deleting an administrator a record of the app points at (a foreign key to
``kit_users``) ended in an error of the server instead of 409 KIT-USER-IN-USE — pg8000, the driver of every app on the
kit, reports a foreign key as ``ProgrammingError`` and only a unique key as ``IntegrityError``; the kit's tests ran on
psycopg. The kit now makes every engine raise the whole SQLSTATE class 23 as ``IntegrityError``.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DBAPIError, IntegrityError

from nex_app_kit import constraints
from nex_app_kit.layout import SIDEBAR_WIDTH

DRIVERS = ["pg8000", "psycopg"]

NEW_USER = (
    "INSERT INTO kit_users (id, username, role, is_active, must_change_password, failed_logins, source)"
    " VALUES (:id, :name, 'user', true, false, 0, 'local')"
)


@pytest.fixture(params=DRIVERS)
def engine_of(request, migrated: Engine) -> Iterator[Engine]:
    """An engine on the kit's test database through *driver* — made as an app makes its own (``create_engine``)."""
    engine = create_engine(migrated.url.set(drivername=f"postgresql+{request.param}"))
    yield engine
    engine.dispose()


BROKEN = {
    "unique key": (
        "23505",
        [(NEW_USER, {"id": uuid.uuid4(), "name": "dvaja"}), (NEW_USER, {"id": uuid.uuid4(), "name": "dvaja"})],
    ),
    "foreign key": (
        "23503",
        [
            (
                "INSERT INTO kit_user_layouts (user_id, sidebar_width, sidebar_collapsed) VALUES (:u, 240, false)",
                {"u": uuid.uuid4()},
            )
        ],
    ),
    "check": (
        "23514",
        [
            (NEW_USER, {"id": (user := uuid.uuid4()), "name": "siroky"}),
            (
                "INSERT INTO kit_user_layouts (user_id, sidebar_width, sidebar_collapsed) VALUES (:u, :w, false)",
                {"u": user, "w": SIDEBAR_WIDTH.max + 1},
            ),
        ],
    ),
    "not null": (
        "23502",
        [
            (
                "INSERT INTO kit_users (id, username, role, is_active, must_change_password, failed_logins, source)"
                " VALUES (:id, NULL, 'user', true, false, 0, 'local')",
                {"id": uuid.uuid4()},
            )
        ],
    ),
}


@pytest.mark.parametrize("broken", BROKEN, ids=list(BROKEN))
def test_a_broken_constraint_is_an_integrity_error(engine_of, broken):
    code, statements = BROKEN[broken]

    with pytest.raises(IntegrityError) as refused, engine_of.begin() as connection:
        for statement, values in statements:
            connection.execute(text(statement), values)

    assert constraints.sqlstate(refused.value.orig) == code


def test_another_error_of_the_database_stays_what_it_is(engine_of):
    with pytest.raises(DBAPIError) as refused, engine_of.connect() as connection:
        connection.execute(text("SELECT 1 / 0"))

    assert not isinstance(refused.value, IntegrityError)
    assert constraints.sqlstate(refused.value.orig) == "22012"


def test_the_engine_works_on_after_a_broken_constraint(engine_of):
    with pytest.raises(IntegrityError), engine_of.begin() as connection:
        connection.execute(text(BROKEN["foreign key"][1][0][0]), BROKEN["foreign key"][1][0][1])

    with engine_of.connect() as connection:
        assert connection.execute(text("SELECT 1")).scalar() == 1


def test_importing_the_kit_is_enough():
    """An app does nothing for it — the kit is imported before its engine is made (``app/db.py``)."""
    import nex_app_kit  # noqa: F401

    assert event.contains(Engine, "handle_error", constraints._as_integrity_error)

"""DEV-753 — Nastavenia → Relácie shows who is signed in: only sessions that still work, and ended ones are forgotten.

14.12.2026 NEX Inbox 2.2.0 in UAT MÁGERSTAV: Relácie listed 20 sessions back to 7.12., 18 of them long ended — the
kit dropped an ended session only when the same browser came back. The Director: „majú tam byť aj tie staré relácie?“
KONTRAKT.md promises Relácie show „kto je prihlásený“.
"""

from __future__ import annotations

from sqlalchemy import func, select

from nex_app_kit.models import Session, User

IDLE_MINUTES = 480  # auth_session_idle_minutes, the kit's default
MAX_HOURS = 24  # auth_session_max_hours, the kit's default


def _signed_in(app) -> list[str]:
    response = app.client.get("/api/v1/sessions")
    assert response.status_code == 200, response.text
    return sorted(s["username"] for s in response.json())


def test_relacie_list_only_sessions_that_still_work(make_app):
    app = make_app()
    app.user("spravca", role="admin")
    app.user("eva")
    app.login("eva", client=app.other_browser())
    app.login("spravca")
    assert _signed_in(app) == ["eva", "spravca"]

    app.clock.advance(minutes=IDLE_MINUTES - 1)
    assert _signed_in(app) == ["eva", "spravca"]  # the admin's own request keeps the admin's session alive
    app.clock.advance(minutes=2)  # eva idle past the idle time — her session no longer signs anyone in

    assert _signed_in(app) == ["spravca"]


def test_a_sign_in_forgets_the_sessions_that_ended(make_app):
    app = make_app()
    app.user("spravca", role="admin")
    app.user("eva")
    app.login("eva", client=app.other_browser())
    app.clock.advance(hours=MAX_HOURS + 1)

    app.login("spravca")

    with app.db() as db:
        eva = db.scalars(select(User).where(User.username == "eva")).one()
        assert db.scalar(select(func.count()).select_from(Session).where(Session.user_id == eva.id)) == 0
        assert db.scalar(select(func.count()).select_from(Session)) == 1

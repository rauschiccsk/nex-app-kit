"""DEV-698 — every conversation with an agent can be renamed and deleted by the person it belongs to: the template's
routes over the app's own model of its conversations.

09.12.2026 the Director: „Ak v aplikáciach robíme chat s agentom, vždy sa zakladá rozhovor. Tak je to teraz v NEX
Finance pri dynamických výkazov. Problém je v tom, že nedá sa premenovať alebo zrušiť rozhovor. Chcel by som, aby sme
to urobili tak, že všade kde bude rozhovor tieto funkcie budú automaticky pridané.“
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest
from sqlalchemy import Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from nex_app_kit import conversation_routes


class _Base(DeclarativeBase):
    pass


class Talk(_Base):
    """An app's conversation as an app writes it — its own table, its owner and its title."""

    __tablename__ = "test_talks"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    title: Mapped[str] = mapped_column(String(120))


@pytest.fixture
def talks(make_app, migrated) -> Iterator:
    _Base.metadata.create_all(migrated)
    app = make_app()
    app.client.app.include_router(conversation_routes(app.kit, Talk, owner="owner_id"), prefix="/api/v1/talks")
    yield app
    _Base.metadata.drop_all(migrated)


def _talk(app, owner, title: str = "Nový rozhovor") -> int:
    with app.db() as db:
        talk = Talk(owner_id=owner.id, title=title)
        db.add(talk)
        db.commit()
        return talk.id


def test_the_owner_renames_a_conversation(talks):
    jana = talks.user("jana")
    talk = _talk(talks, jana)
    talks.login("jana")

    response = talks.client.patch(f"/api/v1/talks/{talk}", json={"title": "  Doklady nad 1000 €  "})

    assert response.status_code == 200, response.text
    assert response.json() == {"id": talk, "title": "Doklady nad 1000 €"}
    with talks.db() as db:
        assert db.get(Talk, talk).title == "Doklady nad 1000 €"


def test_an_empty_name_is_refused(talks):
    jana = talks.user("jana")
    talk = _talk(talks, jana)
    talks.login("jana")

    assert talks.client.patch(f"/api/v1/talks/{talk}", json={"title": "   "}).status_code == 422


def test_the_owner_deletes_a_conversation(talks):
    jana = talks.user("jana")
    talk = _talk(talks, jana)
    talks.login("jana")

    assert talks.client.delete(f"/api/v1/talks/{talk}").status_code == 204
    with talks.db() as db:
        assert db.get(Talk, talk) is None


def test_someone_else_s_conversation_is_neither_renamed_nor_deleted(talks):
    jana, peter = talks.user("jana"), talks.user("peter")
    talk = _talk(talks, jana, "Jana")
    talks.login("peter")

    assert talks.client.patch(f"/api/v1/talks/{talk}", json={"title": "Peter"}).status_code == 404
    assert talks.client.delete(f"/api/v1/talks/{talk}").status_code == 404
    assert talks.client.delete("/api/v1/talks/not-a-number").status_code == 404
    with talks.db() as db:
        assert db.get(Talk, talk).title == "Jana"
    assert peter is not None


def test_nobody_signed_in_changes_nothing(talks):
    jana = talks.user("jana")
    talk = _talk(talks, jana)

    assert talks.client.delete(f"/api/v1/talks/{talk}").status_code == 401

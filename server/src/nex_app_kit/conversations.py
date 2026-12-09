"""DEV-698 — every conversation with an agent can be renamed and deleted by the person it belongs to.

09.12.2026 the Director: „Ak v aplikáciach robíme chat s agentom, vždy sa zakladá rozhovor. … nedá sa premenovať alebo
zrušiť rozhovor. Chcel by som, aby sme to urobili tak, že všade kde bude rozhovor tieto funkcie budú automaticky
pridané.“ An app keeps its conversations in its own model (their messages, kinds and jobs differ); the template gives
the two routes over it — ``PATCH /{id}`` with a new title and ``DELETE /{id}`` — only for the person who owns it, and
the frontend gives the list that calls them (``ConversationList``). The app mounts them beside its own routes:

    app.include_router(conversation_routes(kit, ChatConversation, owner="user_id"), prefix="/api/v1/chat/conversations")

Deleting a conversation deletes what the app's foreign keys cascade from it (its messages) — the app's own schema.
"""

from typing import Any

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field, field_validator

from .errors import not_found

#: How long a conversation's title may be.
TITLE_MAX = 120
NOT_FOUND = "kit.server.conversationNotFound"


class ConversationTitle(BaseModel):
    title: str = Field(max_length=TITLE_MAX)

    @field_validator("title")
    @classmethod
    def _said(cls, value: str) -> str:
        value = " ".join(value.split())
        if not value:
            raise ValueError("empty")
        return value


def conversation_routes(
    kit: Any, model: type, *, owner: str = "user_id", title: str = "title", id_type: type = int
) -> APIRouter:
    """The rename and delete routes over *model*, for the conversations whose *owner* column holds the person's id."""
    router = APIRouter()

    def _own(session: Any, conversation_id: str, user: Any) -> Any:
        try:
            key = id_type(conversation_id)
        except (TypeError, ValueError):
            raise not_found(NOT_FOUND) from None
        row = session.get(model, key)
        if row is None or getattr(row, owner) != user.id:
            raise not_found(NOT_FOUND)
        return row

    @router.patch("/{conversation_id}")
    def rename(
        conversation_id: str,
        body: ConversationTitle,
        session: Any = Depends(kit.db),
        user: Any = Depends(kit.current_user),
    ) -> dict[str, Any]:
        row = _own(session, conversation_id, user)
        setattr(row, title, body.title)
        session.flush()
        return {"id": row.id, "title": getattr(row, title)}

    @router.delete("/{conversation_id}", status_code=204)
    def delete(conversation_id: str, session: Any = Depends(kit.db), user: Any = Depends(kit.current_user)) -> Response:
        session.delete(_own(session, conversation_id, user))
        session.flush()
        return Response(status_code=204)

    return router


__all__ = ["TITLE_MAX", "ConversationTitle", "conversation_routes"]

"""DEV-814 — the app is told when an admin changes what an agent role runs with, in the same transaction.

18.12.2026 NEX Archive 0.1.0 stopped in its design: its specification keeps every change of its settings — the AI's
model and effort among them — in an activity record nobody can change. The kit told the app of a change of a system
setting (``on_setting_change``, DEV-257), but a change in Nastavenia → Agenti (``PUT /agent-settings/{role}``) was
saved and committed without a word; the app could have learned of it only by comparing the kit's tables, which its
specification and the template's rules forbid. Now ``AppKit(on_agent_change=…)`` is told ``(db, role, old, new,
person)`` before the commit, so the app's record stands or falls with the change. Director 18.12.2026: „Súhlasím“.
"""

from __future__ import annotations

import pytest
from sqlalchemy import text

from nex_app_kit import AgentChoice

from .test_settings import as_admin


def test_the_app_is_told_of_each_change_with_the_old_and_the_new_choice(make_app):
    told = []

    def record(db, role, old, new, user):
        told.append((role, old, new, user.username))
        db.execute(text("SELECT 1"))  # the app writes its record on the same session

    app = as_admin(make_app, ai=True, on_agent_change=record)

    app.client.put("/api/v1/agent-settings/assistant", json={"model": "opus", "effort": "high"})
    app.client.put("/api/v1/agent-settings/assistant", json={"model": "opus", "effort": "high"})  # unchanged
    app.client.put("/api/v1/agent-settings/assistant", json={"model": "sonnet", "effort": "high"})
    app.client.put("/api/v1/agent-settings/assistant", json={"model": "", "effort": ""})  # back to the app's default

    assert told == [
        ("assistant", AgentChoice(None, None), AgentChoice("opus", "high"), "spravca"),
        ("assistant", AgentChoice("opus", "high"), AgentChoice("sonnet", "high"), "spravca"),
        ("assistant", AgentChoice("sonnet", "high"), AgentChoice(None, None), "spravca"),
    ]


def test_a_change_the_app_cannot_record_is_not_kept(make_app):
    def refuse(db, role, old, new, user):
        raise RuntimeError("záznam činností sa nedá zapísať")

    app = as_admin(make_app, ai=True, on_agent_change=refuse)

    with pytest.raises(RuntimeError):
        app.client.put("/api/v1/agent-settings/assistant", json={"model": "opus", "effort": "high"})

    assert app.kit.agent_choice("assistant") == AgentChoice(None, None)


def test_a_refused_choice_tells_the_app_nothing(make_app):
    told = []
    app = as_admin(make_app, ai=True, on_agent_change=lambda db, role, old, new, user: told.append(role))

    response = app.client.put("/api/v1/agent-settings/assistant", json={"model": "claude-opus-4"})

    assert response.status_code == 422
    assert told == []


def test_an_app_that_asks_nothing_saves_as_before(make_app):
    app = as_admin(make_app, ai=True)

    response = app.client.put("/api/v1/agent-settings/reviewer", json={"model": "haiku", "effort": "low"})

    assert response.json() == {"role": "reviewer", "model": "haiku", "effort": "low"}
    assert app.kit.agent_choice("reviewer") == AgentChoice("haiku", "low")

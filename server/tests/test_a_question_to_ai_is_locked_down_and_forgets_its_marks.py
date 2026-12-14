"""DEV-746 — a question to AI gets only the allowed environment and the chosen effort, forgets its marks when asked to,
and Sprievodca asks through it, one question at a time.

14.12.2026 the build of NEX Knowledge 1.3.0 stopped at its prefill: its specification (§9.1 points 1, 7, 10, 11, 13)
asks of the template what the app's own locked-down call of Claude had — the server's environment kept out of the
process, the effort of Settings → Agents, no value left in the table of marks after the question, Sprievodca protected
and one at a time. The Director: „Súhlasím, založ tiket a urob novú verziu šablóny.“
"""

from __future__ import annotations

import threading
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select, text

from nex_app_kit import claude, guide, protected
from nex_app_kit.models import GuideEvent, Pseudonym, PseudonymUse

from . import test_claude, test_protected_data_never_reaches_claude
from .test_claude import OK, REJECTED
from .test_guide import PATH, FakeClaude, ask, planned
from .test_protected_data_never_reaches_claude import SENTENCE, _kit, _sent

#: The stand-ins for Claude Code of the tests next door, as fixtures of this module.
fake = test_claude.fake
turn = test_protected_data_never_reaches_claude.turn

EMAIL = "jan.novak@firma.sk"
SECRETS = {
    "DATABASE_URL": "postgresql://app:db-password-of-the-app@db:5432/app",
    "NEX_MANAGER_API_KEY": "manager-key-of-the-app",
    "PROVISIONING_TOKEN": "provisioning-token-of-the-app",
}


def marks(factory) -> list[tuple[str, str, bool]]:
    with factory() as db:
        return sorted((p.kind, p.value, p.kept) for p in db.scalars(select(Pseudonym)))


def uses(factory) -> int:
    with factory() as db:
        return db.scalar(select(func.count()).select_from(PseudonymUse))


def used_by(factory, question: uuid.UUID, until: datetime, value: str = EMAIL) -> None:
    """A question that forgets its marks runs elsewhere — it holds the mark of *value* until *until*."""
    with factory() as db:
        protected.lock(db)
        protected.DbPseudonyms(db, question=question, until=until).number(protected.EMAIL, value)
        db.commit()


# ── point 1: the environment ────────────────────────────────────────────────────────────────────────────────────────


def test_the_process_gets_only_the_allowed_environment_never_a_secret_of_the_server(fake, monkeypatch):
    for name, value in SECRETS.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("LANG", "sk_SK.UTF-8")
    given = fake(OK)

    claude.ask("Capital?", family="haiku")

    assert set(given["env"]) == {"PATH", "LANG", "HOME", "CLAUDE_CONFIG_DIR", claude.TOKEN_VARIABLE}
    assert given["env"]["LANG"] == "sk_SK.UTF-8"
    assert given["env"]["HOME"] == given["env"]["CLAUDE_CONFIG_DIR"]
    for value in [*SECRETS.values(), "a-key-that-must-not-be-used"]:
        assert value not in given["env"].values()


def test_a_variable_the_server_does_not_have_is_left_out_not_made_up(fake, monkeypatch):
    monkeypatch.delenv("LANG", raising=False)
    given = fake(OK)

    claude.ask("Capital?", family="haiku")

    assert "LANG" not in given["env"]


# ── point 7: the effort ─────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("effort", claude.EFFORTS)
def test_the_effort_of_settings_goes_to_claude_code(fake, effort):
    given = fake(OK)

    claude.ask("Capital?", family="haiku", effort=effort)

    assert given["argv"][given["argv"].index("--effort") + 1] == effort


def test_without_an_effort_claude_code_takes_its_own(fake):
    given = fake(OK)
    claude.ask("Capital?", family="haiku")
    assert "--effort" not in given["argv"]


def test_an_unknown_effort_is_a_programming_error_and_nothing_runs(fake):
    given = fake(OK)
    with pytest.raises(ValueError, match="unknown Claude effort"):
        claude.ask("Capital?", family="haiku", effort="ultracode")
    assert given == {}


def test_the_protected_question_passes_the_effort(factory, turn):
    given = turn("ok")
    _kit(factory).ask("Otázka.", effort="max")
    assert given["argv"][given["argv"].index("--effort") + 1] == "max"
    _kit(factory).ask("Otázka.")
    assert "--effort" not in given["argv"]


# ── point 10: the marks are forgotten ───────────────────────────────────────────────────────────────────────────────


def test_a_question_that_forgets_its_marks_leaves_no_value_behind_and_still_gets_its_answer_back(factory, turn):
    given = turn()  # echo

    answer = _kit(factory).ask(SENTENCE, known={"person": ["Ján Novák"]}, forget_marks=True)

    assert EMAIL not in _sent(given) and "[EMAIL-" in _sent(given)
    assert answer.text == SENTENCE
    assert (marks(factory), uses(factory)) == ([], 0)


def test_a_question_that_failed_forgets_its_marks_too(factory, fake):
    fake(REJECTED)

    with pytest.raises(claude.ClaudeFailure):
        _kit(factory).ask(f"Napíš na {EMAIL}", forget_marks=True)

    assert (marks(factory), uses(factory)) == ([], 0)


def test_a_question_that_keeps_its_marks_keeps_them_as_before(factory, turn):
    turn("ok")
    _kit(factory).ask(f"Napíš na {EMAIL}")
    assert marks(factory) == [("email", EMAIL, True)]


def test_a_mark_another_running_question_uses_stays_until_that_one_ends(factory, turn):
    turn()
    other = uuid.uuid4()
    used_by(factory, other, datetime.now(UTC) + timedelta(minutes=5))

    answer = _kit(factory).ask(f"Napíš na {EMAIL}", forget_marks=True)

    assert answer.text == f"Napíš na {EMAIL}"
    assert marks(factory) == [("email", EMAIL, False)], "the other question still needs it to put its answer back"
    with factory() as db:
        assert protected.forget(db, datetime.now(UTC), other) == 1
        db.commit()
    assert (marks(factory), uses(factory)) == ([], 0)


def test_a_mark_a_question_that_keeps_its_marks_also_used_is_kept(factory, turn):
    turn("ok")
    other = uuid.uuid4()
    used_by(factory, other, datetime.now(UTC) + timedelta(minutes=5))

    _kit(factory).ask(f"Napíš na {EMAIL}")  # keeps its marks
    with factory() as db:
        protected.forget(db, datetime.now(UTC), other)
        db.commit()

    assert marks(factory) == [("email", EMAIL, True)]


def test_after_a_process_fell_over_the_next_question_deletes_its_marks_once_past_their_time(factory, turn):
    turn("ok")
    used_by(factory, uuid.uuid4(), datetime.now(UTC) - timedelta(seconds=1), "fell.over@firma.sk")
    used_by(factory, uuid.uuid4(), datetime.now(UTC) + timedelta(minutes=5), "still.running@firma.sk")

    _kit(factory).ask("Otázka bez chránených údajov.")

    assert marks(factory) == [("email", "still.running@firma.sk", False)]
    assert uses(factory) == 1


def test_the_question_holds_its_marks_for_its_time_cap_and_a_margin(factory, turn, monkeypatch):
    seen: list[datetime] = []
    turn("ok")
    real = protected.DbPseudonyms

    def recording(session, *, question=None, until=None):
        if question is not None:
            seen.append(until)
        return real(session, question=question, until=until)

    monkeypatch.setattr(protected, "DbPseudonyms", recording)
    before = datetime.now(UTC)

    _kit(factory).ask(f"Napíš na {EMAIL}", forget_marks=True, timeout=180)

    assert len(seen) == 1
    assert timedelta(seconds=180 + 59) < seen[0] - before < timedelta(seconds=180 + 61)


def test_while_the_table_of_marks_is_locked_no_question_gives_a_mark(factory, migrated, turn):
    turn("ok")
    holder = migrated.connect()
    transaction = holder.begin()
    holder.execute(select(func.pg_advisory_xact_lock(protected.MARKS_LOCK)))
    done = threading.Event()

    def question() -> None:
        _kit(factory).ask(f"Napíš na {EMAIL}", forget_marks=True)
        done.set()

    runner = threading.Thread(target=question)
    runner.start()
    try:
        assert not done.wait(0.5), "the question gave its marks while another writer held the table"
    finally:
        transaction.commit()
        holder.close()
        runner.join(10)
    assert done.is_set()


def test_a_question_that_forgets_its_marks_says_until_when():
    with pytest.raises(ValueError, match="until when"):
        protected.DbPseudonyms(None, question=uuid.uuid4())  # type: ignore[arg-type]


# ── points 11 and 13: Sprievodca ────────────────────────────────────────────────────────────────────────────────────


def test_sprievodca_sends_the_persons_goal_only_with_marks_and_forgets_them(make_app, monkeypatch):
    app = make_app()
    app.user("peter")
    app.login("peter")
    stand_in = FakeClaude({"kind": "plan", "text": "ok", "steps": PATH})
    monkeypatch.setattr(claude, "ask", stand_in)

    r = ask(app, message=f"Chcem poslať výsledok importu na {EMAIL}.")

    assert r.status_code == 200, r.text
    assert EMAIL not in stand_in.calls[0]["prompt"] and "[EMAIL-" in stand_in.calls[0]["prompt"]
    with app.db() as db:
        assert db.scalars(select(Pseudonym)).all() == []


def test_sprievodca_answers_one_person_at_a_time_the_next_one_reads_why(make_app, monkeypatch):
    app = make_app()
    app.user("peter")
    app.login("peter")
    stand_in = FakeClaude({"kind": "plan", "text": "ok", "steps": PATH})
    monkeypatch.setattr(claude, "ask", stand_in)
    monkeypatch.setattr(guide, "TURN_WAIT_SECONDS", 0.05)

    assert guide._turns.acquire(timeout=1)  # another person's question is running
    try:
        busy = ask(app)
    finally:
        guide._turns.release()
    free = ask(app)

    assert (busy.status_code, busy.json()["code"]) == (503, "KIT-GUIDE-BUSY")
    assert busy.json()["detail"] == "Sprievodca práve odpovedá inému — skúste to o chvíľu."
    assert free.status_code == 200 and len(stand_in.calls) == 1


def test_a_question_of_sprievodca_that_failed_frees_its_turn(make_app, monkeypatch):
    app = make_app()
    app.user("peter")
    app.login("peter")
    monkeypatch.setattr(
        claude,
        "ask",
        FakeClaude(claude.ClaudeFailure(claude.LIMIT, "limit"), {"kind": "plan", "text": "ok", "steps": PATH}),
    )
    monkeypatch.setattr(guide, "TURN_WAIT_SECONDS", 0.05)

    assert ask(app).json()["code"] == "KIT-GUIDE-CLAUDE"
    assert ask(app).status_code == 200


def test_the_note_waits_for_its_turn_and_without_one_is_left_out(make_app, monkeypatch):
    app = make_app()
    app.user("peter")
    app.login("peter")
    session = planned(app, monkeypatch, "Táto veta sa nezapíše.")
    monkeypatch.setattr(guide, "TURN_WAIT_SECONDS", 0.05)

    assert guide._turns.acquire(timeout=1)
    try:
        r = app.client.post(
            f"/api/v1/guide/sessions/{session}/progress",
            json={"status": "stopped", "current_step": 1, "reason": "unclear"},
        )
    finally:
        guide._turns.release()

    assert r.status_code == 200
    with app.db() as db:
        assert [e.kind for e in db.scalars(select(GuideEvent))] == ["stopped"]


def test_the_lock_key_is_one_the_database_takes(migrated):
    with migrated.connect() as connection:
        assert connection.execute(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": protected.MARKS_LOCK}).scalar()

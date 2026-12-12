"""DEV-707 — protected data never reaches Claude: found, replaced by marks before the turn, put back in the answer.

10.12.2026 the Director, after a training on using AI agents safely: „Celé školenie bolo o tom, aby zabezpečiť to, že
pri použití externých AI agentov neboli odoslané chránené údaje. … Pri anonymizácii všetky takto chránené údaje sú len
na jednom mieste (v jednej tabuľke) formou unikátneho ID a samotný text.“ — on the proposal: „Súhlasím“ (12.12.2026,
with NEX Knowledge's DEV-739 to DEV-742).
"""

from __future__ import annotations

import json
import re

import pytest
from sqlalchemy import select, text

from nex_app_kit import AppKit, ManifestError, claude, manifest_from_data, protected
from nex_app_kit.models import Pseudonym

from .conftest import TEST_ROUNDS
from .test_claude import OK

SENTENCE = (
    "Ján Novák, rodné číslo 900101/0007, IBAN SK31 1200 0000 1987 4263 7541, tel. +421 905 123 456, "
    "jan.novak@firma.sk, IČO: 12345678, DIČ 2020123456, IČ DPH SK2020123456, heslo: Tajne123"
)


def kinds_and_values(text_: str, known=None) -> list[tuple[str, str]]:
    return [(f.kind, f.value) for f in protected.find(text_, known)]


# ── what is found ───────────────────────────────────────────────────────────────────────────────────────────────────


def test_every_kind_is_found_by_its_shape_or_by_the_apps_list():
    assert kinds_and_values(SENTENCE, {"person": ["Ján Novák"]}) == [
        ("person", "Ján Novák"),
        ("birth_number", "900101/0007"),
        ("iban", "SK31 1200 0000 1987 4263 7541"),
        ("phone", "+421 905 123 456"),
        ("email", "jan.novak@firma.sk"),
        ("ico", "12345678"),
        ("dic", "2020123456"),
        ("ic_dph", "SK2020123456"),
        ("secret", "Tajne123"),
    ]


@pytest.mark.parametrize(
    "ordinary",
    [
        "Suma 12 345,67 € za faktúru 2026001234 z 11.12.2026.",
        "Objednávka 12345678 bez IČO pri čísle.",
        "Verzia 1.12.0, krok 4 z 14, 0905 12.",
        "IBAN SK31 1200 0000 1987 4263 7542 má zlé kontrolné číslice.",
        "Číslo 900101/0008 nemá kontrolu rodného čísla.",
    ],
)
def test_an_ordinary_number_is_left_alone(ordinary):
    assert kinds_and_values(ordinary) == []


def test_a_birth_number_of_a_woman_and_a_nine_digit_one_before_1954_are_found():
    assert kinds_and_values("rč 905101/0001 a 450101/123") == [
        ("birth_number", "905101/0001"),
        ("birth_number", "450101/123"),
    ]


def test_a_word_after_an_iban_is_not_part_of_it():
    assert kinds_and_values("účet SK31 1200 0000 1987 4263 7541 ABCD") == [("iban", "SK31 1200 0000 1987 4263 7541")]


def test_a_listed_name_is_found_without_regard_to_small_letters_and_diacritics_but_only_as_a_whole_word():
    known = {"person": ["Ján Novák"], "company": ["Stavebniny Kováč s.r.o."]}

    assert kinds_and_values("JAN NOVAK objednal u stavebniny kovac s.r.o.", known) == [
        ("person", "JAN NOVAK"),
        ("company", "stavebniny kovac s.r.o."),
    ]
    assert kinds_and_values("Jánošík Nováková", {"person": ["Ján"]}) == [], "a name shorter than four letters"
    assert kinds_and_values("pani Nováková", {"person": ["Novák"]}) == [], "a name inside a longer word"


@pytest.mark.parametrize(
    "secret",
    [
        "password=hunter2xyz",
        "token: abcdefghijklmnopqrstuv",
        "Authorization: Bearer abcdefghijklmnopqrstuvwxyz0123",
        "sk-ant-oat01-abcdefghijklmnop",
        "ghp_abcdefghijklmnopqrstuvwxyz0123",
        "-----BEGIN OPENSSH PRIVATE KEY-----\nAAAA\n-----END OPENSSH PRIVATE KEY-----",
    ],
)
def test_a_password_a_key_or_a_token_is_found(secret):
    assert [kind for kind, _ in kinds_and_values(secret)] == ["secret"]


def test_kinds_says_how_many_never_what():
    assert protected.kinds(SENTENCE, {"person": ["Ján Novák"]}) == {
        "person": 1,
        "birth_number": 1,
        "iban": 1,
        "phone": 1,
        "email": 1,
        "ico": 1,
        "dic": 1,
        "ic_dph": 1,
        "secret": 1,
    }


# ── marks ───────────────────────────────────────────────────────────────────────────────────────────────────────────


def test_the_marks_replace_the_values_the_same_value_keeps_its_mark_and_the_answer_comes_back():
    table = protected.MemoryPseudonyms()

    safe = protected.pseudonymize("Ján Novák a JAN NOVAK, jan.novak@firma.sk", table, {"person": ["Ján Novák"]})

    assert safe.text == "[OSOBA-0001] a [OSOBA-0001], [EMAIL-0002]"
    assert safe.counts == {"person": 2, "email": 1}
    assert protected.restore("Napíš [OSOBA-0001] na EMAIL-0002, nie [OSOBA-0099].", table) == (
        "Napíš Ján Novák na jan.novak@firma.sk, nie [OSOBA-0099]."
    )
    assert protected.restore_data({"to": ["[EMAIL-0002]"], "n": 2}, table) == {"to": ["jan.novak@firma.sk"], "n": 2}


# ── the turn ────────────────────────────────────────────────────────────────────────────────────────────────────────


@pytest.fixture
def turn(monkeypatch):
    """A stand-in for Claude Code that records what it got; it answers *result_text*, or with what it got (echo) —
    text and structured data — so a round trip shows the marks come back as the values."""
    given: dict = {}
    monkeypatch.setattr(claude.shutil, "which", lambda name: f"/usr/local/bin/{name}")
    monkeypatch.setenv(claude.TOKEN_VARIABLE, "the-yearly-code")

    def answer(result_text: str | None = None):
        def run(argv, *, cwd, env, input, capture_output, text, timeout):
            given.update(argv=argv[1:], stdin=input)
            sent = json.loads(input)["message"]["content"][-1]["text"]
            reply = sent if result_text is None else result_text
            result = {**OK, "result": reply, "structured_output": {"echo": reply}}
            lines = json.dumps({"type": "system", "subtype": "init"}) + "\n" + json.dumps(result) + "\n"
            return claude.subprocess.CompletedProcess(argv, 0, lines, "")

        monkeypatch.setattr(claude.subprocess, "run", run)
        return given

    return answer


def _sent(given: dict) -> str:
    return json.loads(given["stdin"])["message"]["content"][-1]["text"]


def _kit(factory, protected_columns=None) -> AppKit:
    data = {"template": "nsv-standard", "name": "NEX Skúška", "auth": "password"}
    if protected_columns is not None:
        data["protected"] = protected_columns
    return AppKit(
        manifest=manifest_from_data(data), version="1.2.3", session_factory=factory, bcrypt_rounds=TEST_ROUNDS
    )


def test_claude_gets_only_marks_and_the_answer_comes_back_with_the_values(factory, turn):
    given = turn()  # echo: Claude answers with exactly what it got

    answer = _kit(factory).ask(SENTENCE, known={"person": ["Ján Novák"]}, schema={"type": "object"})

    sent = _sent(given)
    for value in ("Ján Novák", "900101/0007", "SK31", "905 123 456", "jan.novak@firma.sk", "12345678", "Tajne123"):
        assert value not in sent, f"{value} reached Claude"
    assert re.match(r"\[OSOBA-\d{4}\], rodné číslo \[RC-\d{4}\], IBAN \[IBAN-\d{4}\], tel\. \[TELEFON-\d{4}\]", sent)
    assert answer.text == SENTENCE
    assert answer.data == {"echo": SENTENCE}
    assert answer.protected == {
        "person": 1,
        "birth_number": 1,
        "iban": 1,
        "phone": 1,
        "email": 1,
        "ico": 1,
        "dic": 1,
        "ic_dph": 1,
        "secret": 1,
    }
    with factory() as db:
        kept = {(row.kind, row.value) for row in db.execute(select(Pseudonym)).scalars()}
    assert ("person", "Ján Novák") in kept and ("email", "jan.novak@firma.sk") in kept


def test_the_values_of_the_apps_protected_columns_are_replaced(factory, turn, migrated):
    with migrated.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS suppliers"))
        connection.execute(text("CREATE TABLE suppliers (name text)"))
        connection.execute(text("INSERT INTO suppliers VALUES ('Stavebniny Kováč s.r.o.'), (NULL)"))
    given = turn("ok")
    kit = _kit(factory, [{"table": "suppliers", "column": "name", "kind": "company"}])
    try:
        answer = kit.ask("Faktúra od Stavebniny Kováč s.r.o. za piesok.", system="Odpovedaj stručne.")
    finally:
        with migrated.begin() as connection:
            connection.execute(text("DROP TABLE suppliers"))

    assert re.fullmatch(r"Faktúra od \[FIRMA-\d{4}\] za piesok\.", _sent(given))
    assert answer.protected == {"company": 1}


def test_protected_data_left_after_the_replacement_stops_the_turn(factory, turn, monkeypatch):
    given = turn("ok")
    monkeypatch.setattr(protected, "pseudonymize", lambda text_, table, known=None: protected.Protected(text_, {}))

    with pytest.raises(claude.ClaudeFailure) as stopped:
        _kit(factory).ask("Napíš na jan.novak@firma.sk")

    assert stopped.value.code == claude.PROTECTED_DATA_LEFT
    assert stopped.value.detail == "email"
    assert "stdin" not in given, "the question went to Claude"
    assert stopped.value.sentence("sk").startswith("Otázka pre AI obsahovala chránené údaje")


def test_a_turn_without_protection_says_why_and_a_picture_needs_it(factory, turn):
    given = turn("ok")
    kit = _kit(factory)

    with pytest.raises(ValueError, match="says why"):
        kit.ask("jan.novak@firma.sk", unprotected=" ")
    with pytest.raises(ValueError, match="picture cannot be protected"):
        kit.ask("Prečítaj faktúru.", images=[claude.Image(b"png")])
    assert "stdin" not in given

    kit.ask("Prečítaj faktúru od jan.novak@firma.sk.", images=[claude.Image(b"png")], unprotected="obraz faktúry")
    assert _sent(given) == "Prečítaj faktúru od jan.novak@firma.sk."


# ── the manifest ────────────────────────────────────────────────────────────────────────────────────────────────────


def test_the_manifest_names_the_protected_columns_and_refuses_what_is_no_column():
    base = {"template": "nsv-standard", "name": "NEX Skúška", "auth": "password"}
    good = manifest_from_data({**base, "protected": [{"table": "suppliers", "column": "name", "kind": "company"}]})
    assert [(s.table, s.column, s.kind) for s in good.protected] == [("suppliers", "name", "company")]

    with pytest.raises(ManifestError) as refused:
        manifest_from_data(
            {
                **base,
                "protected": [
                    {"table": "suppliers; drop table x", "column": "name", "kind": "company"},
                    {"table": "suppliers", "column": "name", "kind": "password"},
                ],
            }
        )
    assert refused.value.problems[0].startswith("Chránený stĺpec ")
    assert refused.value.problems[1].startswith("Druh chránených údajov „password“ v suppliers.name šablóna nepozná")

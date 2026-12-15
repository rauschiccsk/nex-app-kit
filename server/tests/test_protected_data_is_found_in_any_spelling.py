"""DEV-759 — a protected value is found in any spelling a text gives it: as it is, in JSON (also with its letters as
``\\u`` escapes), in JSON inside JSON, in a Python repr, and with its spaces, tabs or line breaks written otherwise.

15.12.2026 the Auditor of NEX Inbox 2.3.0 found Sprievodca sending a supplier „Stavebniny "DOM" s.r.o.“ to AI whole:
the catalog goes into the question as JSON, where the name reads ``Stavebniny \\"DOM\\" s.r.o.``, while the protection
looked for the name only as it is — and so did the check „protected data left“, which let the question go. A goal put
in by ``!r``, a tab or a line break in a value, a person's message with its spaces joined: the same blind spot.
Director: „Áno, pokračuj v oprave šablóny DEV-759“.
"""

from __future__ import annotations

import json

import pytest
from sqlalchemy import select, text

from nex_app_kit import claude, protected
from nex_app_kit.models import Pseudonym

from . import test_protected_data_never_reaches_claude
from .test_guide import PATH, FakeClaude, catalog
from .test_protected_data_never_reaches_claude import _kit, _sent

turn = test_protected_data_never_reaches_claude.turn

COMPANY = 'Stavebniny "DOM" s.r.o.'  # a quote: JSON writes \"
BACKSLASH = "Ferona\\Trade a.s."  # a backslash: JSON and repr write \\
TABBED = "Pekáreň\tKlasik s.r.o."  # a tab: JSON and repr write \t, a message a space
ADDRESS = "Hlavná 12\n040 01 Košice"  # a line break: JSON and repr write \n, a message a space
PERSON = "Ľudmila O'Brienová"  # diacritics: JSON writes \u013d; an apostrophe: a repr beside a quote writes \'
VALUES = (COMPANY, BACKSLASH, TABBED, ADDRESS, PERSON)
KIND = {COMPANY: "company", BACKSLASH: "company", TABBED: "company", ADDRESS: "address", PERSON: "person"}
KNOWN = {"company": [COMPANY, BACKSLASH, TABBED], "address": [ADDRESS], "person": [PERSON]}
#: A part of each value that stays the same in every spelling — when it reached Claude, the value did.
CORE = {COMPANY: "Stavebniny", BACKSLASH: "Ferona", TABBED: "Klasik", ADDRESS: "Hlavn", PERSON: "Brien"}

SPELLINGS = {
    "as it is": lambda v: f"Dodávateľ {v} poslal faktúru.",
    "JSON": lambda v: json.dumps({"label": v}, ensure_ascii=False),
    "JSON with \\u escapes": lambda v: json.dumps({"label": v}),
    "JSON in JSON": lambda v: json.dumps({"catalog": json.dumps({"label": v})}),
    "repr": lambda v: repr({"label": v}),
    "repr beside both quotes": lambda v: repr(f"Cieľ \"nahrať\" a 'spustiť': {v}"),
    "spaces of a message": lambda v: " ".join(f"Chcem nahrať súbory pre {v}.".split()),
}

#: The app's protected columns, as its manifest names them.
PROTECTED = [
    {"table": "dev759_parties", "column": "company", "kind": "company"},
    {"table": "dev759_parties", "column": "address", "kind": "address"},
    {"table": "dev759_parties", "column": "person", "kind": "person"},
]


def leaked(text_: str) -> list[str]:
    """The values whose part stands in *text_*."""
    return [value for value in VALUES if CORE[value].casefold() in text_.casefold()]


@pytest.fixture
def parties(migrated):
    """The app's table holding the protected values."""
    with migrated.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS dev759_parties"))
        connection.execute(text("CREATE TABLE dev759_parties (company text, address text, person text)"))
        connection.execute(
            text("INSERT INTO dev759_parties VALUES (:a, :d, :p), (:b, NULL, NULL), (:c, NULL, NULL)"),
            {"a": COMPANY, "b": BACKSLASH, "c": TABBED, "d": ADDRESS, "p": PERSON},
        )
    yield
    with migrated.begin() as connection:
        connection.execute(text("DROP TABLE dev759_parties"))


# ── finding and marks ───────────────────────────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("spell", SPELLINGS.values(), ids=SPELLINGS)
@pytest.mark.parametrize("value", VALUES, ids=["quote", "backslash", "tab", "line-break", "apostrophe-diacritics"])
def test_a_protected_value_is_replaced_in_every_spelling(value, spell):
    written = spell(value)
    assert leaked(written) == [value]

    safe = protected.pseudonymize(written, protected.MemoryPseudonyms(), KNOWN)

    assert leaked(safe.text) == [], safe.text
    assert safe.counts == {KIND[value]: 1}
    assert protected.find(safe.text, KNOWN) == [], "the check „protected data left“ finds what it should not"


def test_one_value_keeps_one_mark_in_any_spelling_and_comes_back_as_it_is():
    table = protected.MemoryPseudonyms()
    written = json.dumps({"label": COMPANY}) + f" Dodávateľ {COMPANY}, " + repr(COMPANY)

    safe = protected.pseudonymize(written, table, KNOWN)

    assert safe.text == '{"label": "[FIRMA-0001]"} Dodávateľ [FIRMA-0001], \'[FIRMA-0001]\''
    assert table.value("company", 1) == COMPANY, "the mark keeps the name, not its JSON spelling"
    assert protected.restore("Napíš [FIRMA-0001].", table) == f"Napíš {COMPANY}."


def test_the_marks_keep_a_json_text_json():
    catalog_ = {
        "steps": [{"hint": f"Pošli {TABBED} na {ADDRESS}"}],
        "objects": [{"label": COMPANY}, {"label": BACKSLASH}],
    }

    safe = protected.pseudonymize(json.dumps(catalog_), protected.MemoryPseudonyms(), KNOWN)

    assert json.loads(safe.text) == {
        "steps": [{"hint": "Pošli [FIRMA-0001] na [ADRESA-0002]"}],
        "objects": [{"label": "[FIRMA-0003]"}, {"label": "[FIRMA-0004]"}],
    }


def test_a_value_found_by_its_shape_is_found_behind_json_escapes_too():
    written = json.dumps({"note": "IČO: 12345678, DIČ 2020123456, prístupový kód: Tajné123 platí do piatku"})

    assert [(f.kind, f.value) for f in protected.find(written)] == [
        ("ico", "12345678"),
        ("dic", "2020123456"),
        ("secret", "Tajné123"),
    ]
    # found both as it stands and with its escapes undone: the mark keeps the password, not its JSON spelling
    assert [(f.kind, f.value) for f in protected.find(json.dumps("heslo: Tajné123 dnes"))] == [("secret", "Tajné123")]


def test_a_character_json_writes_as_two_escapes_is_one_character_of_the_value():
    smiley = "Kaviareň 😀 Rohová"  # JSON writes the smiley as a surrogate pair 😀
    table = protected.MemoryPseudonyms()

    safe = protected.pseudonymize(json.dumps({"label": smiley}), table, {"company": [smiley]})

    assert safe.text == '{"label": "[FIRMA-0001]"}'
    assert table.value("company", 1) == smiley


@pytest.mark.parametrize(
    "ordinary",
    [
        r"C:\temp\new\x41.txt",
        r"Regex \d{4}\s+\w a \u00e1, koniec \\",
        json.dumps({"path": "C:\\temp\\new", "text": 'Povedal "áno".\n'}),
    ],
)
def test_a_text_with_backslashes_and_nothing_protected_stays_as_it_is(ordinary):
    assert protected.find(ordinary, KNOWN) == []
    assert protected.pseudonymize(ordinary, protected.MemoryPseudonyms(), KNOWN).text == ordinary


# ── the question ────────────────────────────────────────────────────────────────────────────────────────────────────


def test_protected_data_left_in_an_encoded_spelling_stops_the_question(factory, turn, monkeypatch):
    given = turn("ok")
    monkeypatch.setattr(protected, "pseudonymize", lambda text_, table, known=None: protected.Protected(text_, {}))

    with pytest.raises(claude.ClaudeFailure) as stopped:
        _kit(factory).ask("Katalóg: " + json.dumps({"label": COMPANY}), known={"company": [COMPANY]})

    assert stopped.value.code == claude.PROTECTED_DATA_LEFT
    assert stopped.value.detail == "company"
    assert "stdin" not in given, "the question went to Claude"


def test_a_question_with_the_apps_names_in_json_sends_only_marks_and_comes_back_with_the_names(factory, turn, parties):
    given = turn()  # echo: Claude answers with exactly what it got

    answer = _kit(factory, PROTECTED).ask("Katalóg: " + json.dumps({"objects": [{"label": v} for v in VALUES]}))

    assert leaked(_sent(given)) == [], _sent(given)
    assert all(value in answer.text for value in VALUES), "the names come back as they are"
    assert answer.protected == {"company": 3, "address": 1, "person": 1}
    with factory() as db:
        kept = sorted((row.kind, row.value) for row in db.execute(select(Pseudonym)).scalars())
    assert kept == sorted((KIND[value], value) for value in VALUES), "one mark for each, with the value as it is"


def test_sprievodca_sends_the_apps_names_only_as_marks_whatever_they_hold(make_app, monkeypatch, parties):
    app = make_app(protected=PROTECTED)
    app.user("peter")
    assert app.login("peter").status_code == 200
    stand_in = FakeClaude({"kind": "plan", "text": "ok", "steps": PATH}, "Chýbal krok na kontrolu dodávateľa.")
    monkeypatch.setattr(claude, "ask", stand_in)
    steps = catalog()
    steps[0]["hint"] = f"Nahrajte zmluvu s {BACKSLASH} a adresu {ADDRESS}."
    steps[1]["title"] = f"Potvrdiť {COMPANY}"
    body = {
        "message": f'Chcem nahrať súbory pre {COMPANY}, kontakt {PERSON} "hneď", adresa {ADDRESS}.',
        "catalog": steps,
        "subjects": {"collection": [{"id": "c1", "label": f"Zbierka {TABBED}"}]},
    }

    planned = app.client.post("/api/v1/guide/plan", json=body)
    assert planned.status_code == 200, planned.text
    assert planned.json()["kind"] == "plan"
    session = planned.json()["session_id"]
    stop = {"status": "stopped", "current_step": 1, "reason": "unclear"}
    assert app.client.post(f"/api/v1/guide/sessions/{session}/progress", json=stop).status_code == 200

    assert len(stand_in.calls) == 2, "the path and the note of what would have helped"
    for call in stand_in.calls:
        assert leaked(call["prompt"]) == [], call["prompt"]
        assert leaked(call["system"] or "") == []
    assert "[FIRMA-" in stand_in.calls[0]["prompt"] and "[ADRESA-" in stand_in.calls[0]["prompt"]
    assert "[OSOBA-" in stand_in.calls[1]["prompt"], "the goal put in by !r goes with its marks"

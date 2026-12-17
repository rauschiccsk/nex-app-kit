"""DEV-784 — the values an app knows are found as quickly with ~100 000 of them as with ten, and exactly as before.

17.12.2026 the Staviteľ of Orthodox Register measured a question of Sprievodca at ~45 s: 50 000 records, 17 protected
columns, ~100 000 distinct values. Every value was looked for in every text by its own regular expression — compiled
anew past the 4096 the cache keeps, for the question, the system sentence, both checks after the replacement and every
view of a text with its escapes undone (DEV-759). Now the values are made ready once (:class:`protected.Listing`) and a
text is searched only for the values all of whose words it has.

What must stay: a whole word, without regard to small letters and diacritics, any run of spaces between the parts of a
value, :data:`protected.MIN_LISTED_LENGTH` and the search in a text with its escapes undone — the old way of finding is
kept here as the reference and both are run over the same texts.
"""

from __future__ import annotations

import json
import random
import re
import time
import unicodedata

from nex_app_kit import protected

from . import test_protected_data_never_reaches_claude
from .test_protected_data_never_reaches_claude import _kit

turn = test_protected_data_never_reaches_claude.turn

# ── the reference: how values were found before DEV-784 ────────────────────────────────────────────────────────────


def _old_fold(text: str) -> str:
    return "".join(unicodedata.normalize("NFD", ch)[0].casefold()[:1] or ch for ch in text)


def _old_listed(text: str, known: dict[str, list[str]]) -> set[tuple[str, int, int, str]]:
    folded = _old_fold(text)
    found = set()
    for kind, values in known.items():
        for value in {v.strip() for v in values if v and len(v.strip()) >= protected.MIN_LISTED_LENGTH}:
            needle = re.compile(
                r"(?<!\w)" + r"\s+".join(re.escape(part) for part in _old_fold(value).split()) + r"(?!\w)"
            )
            found.update((kind, m.start(), m.end(), text[m.start() : m.end()]) for m in needle.finditer(folded))
    return found


def _new_listed(text: str, known: dict[str, list[str]]) -> set[tuple[str, int, int, str]]:
    return {(f.kind, f.start, f.end, f.value) for f in protected._listed(text, protected.Listing.of(known))}


# ── values and texts that try the edges ─────────────────────────────────────────────────────────────────────────────

KNOWN = {
    "person": [
        "Ján Novák",
        "Novák",
        "Jána Nováka",
        "Ľudmila O'Brienová",
        "Nováková-Kováčová",
        "(Mária Kováčová)",
        "Ján",  # shorter than MIN_LISTED_LENGTH: never looked for
        "Ján  Novák ",  # its spaces as an app keeps them
        "Ab12 Cd",
        "İlker Straße",
        "ﬁrmová Eva",
    ],
    "company": [
        'Stavebniny "DOM" s.r.o.',
        '"DOM" s.r.o.',
        "Ferona\\Trade a.s.",
        "Pekáreň\tKlasik s.r.o.",
        "a.s. Holding",
        "----",  # no letter or digit at all
        "…!!!",
    ],
    "address": ["Hlavná 12\n040 01 Košice", "Hlavná 12", "12 345", "Námestie SNP 1, Martin"],
}
_PLAIN = "Kolega poslal faktúru, dodávateľ zaplatil a sklad prijal tovar podľa dodacieho listu včera ráno."


def _spell(value: str, rng: random.Random) -> str:
    """The value as a text may write it: other letters' size, without diacritics, other spaces, glued to a word."""
    out = value
    if rng.random() < 0.3:
        out = out.upper()
    if rng.random() < 0.3:
        out = "".join(ch for ch in unicodedata.normalize("NFD", out) if not unicodedata.combining(ch))
    if rng.random() < 0.3:
        out = re.sub(r"\s+", lambda _: rng.choice([" ", "  ", "\n", "\t", " \n "]), out)
    if rng.random() < 0.15:
        out = rng.choice(["x", "1", "_"]) + out
    if rng.random() < 0.15:
        out = out + rng.choice(["x", "1", "_", "ová"])
    return out


def _texts(count: int) -> list[str]:
    rng = random.Random(784)
    values = [v for vs in KNOWN.values() for v in vs]
    words = _PLAIN.split()
    texts = []
    for _ in range(count):
        parts = []
        for _ in range(rng.randint(1, 6)):
            parts.append(rng.choice(words) if rng.random() < 0.4 else _spell(rng.choice(values), rng))
        sep = rng.choice([" ", ", ", "; ", " (", "\n", ""])
        text = sep.join(parts)
        if rng.random() < 0.3:
            text = json.dumps({"label": text}, ensure_ascii=rng.random() < 0.5)
        if rng.random() < 0.1:
            text = repr({"goal": text})
        texts.append(text)
    return texts


def test_the_values_are_found_exactly_where_they_were_found_before():
    texts = _texts(2500)
    found = 0
    for text in texts:
        for view in [text] + [v for _d, v, _s, _e in protected._decoded(text)]:
            old, new = _old_listed(view, KNOWN), _new_listed(view, KNOWN)
            assert new == old, view
            found += len(old)
    assert found > 2000, "the texts hardly hold a value — the comparison would prove nothing"


def test_the_quick_fold_is_the_fold_character_for_character():
    every = "".join(chr(code) for code in range(0x30000))
    assert protected._fold(every) == _old_fold(every)


# ── quick ──────────────────────────────────────────────────────────────────────────────────────────────────────────


def _many(count: int) -> dict[str, list[str]]:
    """~*count* distinct names, companies and addresses — as an app's protected columns give them."""
    rng = random.Random(4096)
    first = ["Ján", "Mária", "Peter", "Anna", "Jozef", "Eva", "Michal", "Zuzana", "Tomáš", "Katarína", "Pavol", "Jana"]
    syllables = ["no", "vák", "ko", "váč", "hor", "váth", "sza", "bó", "kis", "lu", "ček", "mar", "tin", "ec", "ová"]

    def surname() -> str:
        return "".join(rng.choice(syllables) for _ in range(rng.randint(2, 4))).capitalize()

    persons = {f"{rng.choice(first)} {surname()}" for _ in range(count * 7 // 10)}
    companies = {f"{surname()} {rng.choice(['s.r.o.', 'a.s.', 'spol. s r.o.'])}" for _ in range(count * 3 // 20)}
    addresses = {f"{surname()}ská {rng.randint(1, 200)}, {surname()}" for _ in range(count * 3 // 20)}
    return {"person": sorted(persons), "company": sorted(companies), "address": sorted(addresses)}


def _question(known: dict[str, list[str]]) -> str:
    person, company, address = known["person"][123], known["company"][5], known["address"][77]
    return f"Krstný otec {person}, matka {known['person'][4567].upper()}, z obce {address}? " + json.dumps(
        {"firma": company, "poznámka": "Novák"}
    )


def test_a_text_is_searched_only_for_the_values_whose_words_it_has(monkeypatch):
    known = _many(20_000)
    compiled: list[str] = []
    needle = protected._needle
    monkeypatch.setattr(protected, "_needle", lambda value: compiled.append(value) or needle(value))

    findings = protected.find(_question(known), known)

    assert {f.kind for f in findings} == {"person", "company", "address"}
    assert 0 < len(compiled) <= 40, f"{len(compiled)} regular expressions for one text of a few names"


def test_a_question_with_a_hundred_thousand_values_is_replaced_and_checked_within_seconds():
    known = _many(100_000)
    text = _question(known)
    started = time.monotonic()
    for _ in range(4):  # the question and its system sentence, each replaced and checked after the replacement — even
        protected.find(text, known)  # with the values handed as they are, not made ready once as a question does
    took = time.monotonic() - started
    assert took < 5, f"{took:.1f} s"  # before DEV-784: ~60 s here


def test_a_question_makes_its_values_ready_once(factory, turn, monkeypatch):
    given = turn("ok")
    built: list[object] = []
    ready = protected.Listing.of.__func__
    handed: list[object] = []
    real = protected.pseudonymize

    def counted(cls, known):
        if not isinstance(known, protected.Listing):
            built.append(known)
        return ready(cls, known)

    def pseudonymize(text_, table, known=None):
        handed.append(known)
        return real(text_, table, known)

    monkeypatch.setattr(protected.Listing, "of", classmethod(counted))
    monkeypatch.setattr(protected, "pseudonymize", pseudonymize)

    _kit(factory).ask("Otázka o Jánovi Novákovi", system="Systém pre Jána Nováka", known={"person": ["Ján Novák"]})

    assert "stdin" in given, "the question did not go"
    assert len(handed) == 2 and all(isinstance(known, protected.Listing) for known in handed)
    assert len(built) == 1, f"the values made ready {len(built)} times for one question"

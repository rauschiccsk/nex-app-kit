"""Protected data before a question goes to AI — found, replaced by marks, and put back in the answer (DEV-707).

10.12.2026 the Director, after a training on using AI agents safely: „Celé školenie bolo o tom, aby zabezpečiť to, že
pri použití externých AI agentov neboli odoslané chránené údaje. … jedná sa aj o údaje chránené s GDPR. … Pri
anonymizácii všetky takto chránené údaje sú len na jednom mieste (v jednej tabuľke) formou unikátneho ID a samotný
text.“ GDPR protects the data of natural persons (also a sole trader, a contact person, an e-mail name.surname@); a
company's name and IČO are a trade secret and confidential by contract — both are protected.

* :func:`find` — what is protected in a text, deterministically: the values the app knows (people, companies,
  addresses — from its tables or given by its code) and the shapes that say themselves what they are — a birth number
  with a valid date and check, an IBAN with its check digits, an e-mail, a phone number, an IČO, DIČ or IČ DPH named as
  such, a password, a key or a token. A name the app does not know cannot be found — that is the app's list to give.
* :func:`pseudonymize` — every finding becomes a mark like ``[OSOBA-0012]``; the table of marks (mark → value) is in
  the app's database (:class:`DbPseudonyms`) and never leaves. The same value keeps its mark.
* :func:`restore` / :func:`restore_data` — the marks in Claude's answer back to the values.
* :func:`forget` — DEV-746: the marks of a question that forgets them deleted once no running question uses them.

Nothing here logs a value; what is said about a text are kinds and counts.
"""

from __future__ import annotations

import re
import unicodedata
import uuid
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .models import Pseudonym, PseudonymUse

# The kinds of protected data — the app names its lists by them, the marks carry their label.
PERSON = "person"
COMPANY = "company"
ADDRESS = "address"
EMAIL = "email"
PHONE = "phone"
IBAN = "iban"
BIRTH_NUMBER = "birth_number"
ICO = "ico"
DIC = "dic"
IC_DPH = "ic_dph"
SECRET = "secret"

#: The label of each kind in a mark — what Claude reads in place of the value.
LABELS: dict[str, str] = {
    PERSON: "OSOBA",
    COMPANY: "FIRMA",
    ADDRESS: "ADRESA",
    EMAIL: "EMAIL",
    PHONE: "TELEFON",
    IBAN: "IBAN",
    BIRTH_NUMBER: "RC",
    ICO: "ICO",
    DIC: "DIC",
    IC_DPH: "ICDPH",
    SECRET: "HESLO",
}
#: The kinds an app gives as lists of values (its tables, its code) — the rest is found by shape.
LISTED_KINDS = (PERSON, COMPANY, ADDRESS)
KINDS = tuple(LABELS)
#: When two findings overlap at the same place, the earlier kind here wins.
_PRIORITY = (SECRET, PERSON, COMPANY, ADDRESS, IBAN, BIRTH_NUMBER, EMAIL, IC_DPH, ICO, DIC, PHONE)
#: A listed value shorter than this is no name — „Ján“ alone would replace every Ján.
MIN_LISTED_LENGTH = 4

_MARK = re.compile(r"\[?\b(" + "|".join(LABELS.values()) + r")-(\d{4,})\b\]?")


@dataclass(frozen=True)
class Finding:
    """One protected value in a text: its kind and where it stands (``text[start:end]`` is the value)."""

    kind: str
    start: int
    end: int
    value: str


@dataclass(frozen=True)
class Protected:
    """A text with every protected value replaced by its mark, and how many values of each kind were replaced."""

    text: str
    counts: Mapping[str, int] = field(default_factory=dict)


class Pseudonyms(Protocol):
    """The table of marks: a value's number (the same value keeps it) and the value of a number."""

    def number(self, kind: str, value: str) -> int: ...

    def value(self, kind: str, number: int) -> str | None: ...


# ── finding ─────────────────────────────────────────────────────────────────────────────────────────────────────────


def _fold(text: str) -> str:
    """The text without diacritics and in small letters, character for character — the same length, so a place found
    in it is the same place in the text."""
    return "".join(unicodedata.normalize("NFD", ch)[0].casefold()[:1] or ch for ch in text)


_EMAIL = re.compile(r"(?<![\w.+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?![\w-])")
_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b")
_BIRTH_SLASH = re.compile(r"(?<!\d)(\d{2})(\d{2})(\d{2}) ?/ ?(\d{3,4})(?!\d)")
_BIRTH_PLAIN = re.compile(r"(?<!\d)(\d{2})(\d{2})(\d{2})(\d{4})(?!\d)")
_PHONE_INTERNATIONAL = re.compile(r"(?<![\w+])(?:\+|00)[1-9](?:[ \-/]?\d){7,13}(?!\d)")
_PHONE_LOCAL = re.compile(r"(?<![\d+])0[1-9](?:[ \-/]?\d){7,9}(?!\d)")
_ICO = re.compile(r"\bI[ČC]O?\s*[:.]?\s*(\d{2} ?\d{3} ?\d{3})(?!\d)", re.IGNORECASE)
_DIC = re.compile(r"\bDI[ČC]\s*[:.]?\s*(\d{10})(?!\d)", re.IGNORECASE)
_IC_DPH = re.compile(r"\b(SK ?\d{10})(?!\d)")
_SECRET_NAMED = re.compile(
    r"\b(?:heslo|hesl[aá]|password|passwd|pwd|pass|passcode|pin|token|api[_ -]?key|secret|tajn[ée] heslo|"
    r"pr[ií]stupov[ýé] (?:k[oó]d|[uú]daj))\s*[:=]\s*(\S+)",
    re.IGNORECASE,
)
_SECRET_SHAPED = re.compile(
    r"\bsk-ant-[A-Za-z0-9_\-]{10,}"
    r"|\bgh[pousr]_[A-Za-z0-9]{20,}"
    r"|\bgithub_pat_[A-Za-z0-9_]{20,}"
    r"|\bxox[abprs]-[A-Za-z0-9-]{10,}"
    r"|\bAKIA[0-9A-Z]{16}\b"
    r"|\bnkapp_[A-Za-z0-9_\-]{20,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----"
)
_BEARER = re.compile(r"\b[Bb]earer\s+([A-Za-z0-9._\-]{20,})")


def _iban_valid(compact: str) -> bool:
    if not 15 <= len(compact) <= 34:
        return False
    moved = compact[4:] + compact[:4]
    digits = "".join(str(int(ch, 36)) for ch in moved)
    return int(digits) % 97 == 1


def _birth_date_valid(month: str, day: str) -> bool:
    m, d = int(month), int(day)
    for shift in (70, 50, 20, 0):  # women +50, and from 2004 +20 / +70 when a day's numbers ran out
        if m > shift:
            m -= shift
            break
    return 1 <= m <= 12 and 1 <= d <= 31


def _birth_check_valid(digits: str) -> bool:
    if len(digits) == 9:
        return True  # before 1954 the number had nine digits and no check
    number = int(digits)
    return number % 11 == 0 or (int(digits[:9]) % 11 == 10 and digits[9] == "0")


def _digit_count(text: str) -> int:
    return sum(ch.isdigit() for ch in text)


def _shaped(text: str) -> list[Finding]:
    found: list[Finding] = []

    def add(kind: str, start: int, end: int) -> None:
        found.append(Finding(kind, start, end, text[start:end]))

    for m in _SECRET_SHAPED.finditer(text):
        add(SECRET, m.start(), m.end())
    for regex in (_SECRET_NAMED, _BEARER):
        for m in regex.finditer(text):
            add(SECRET, m.start(1), m.end(1))
    for m in _EMAIL.finditer(text):
        add(EMAIL, m.start(), m.end())
    for m in _IBAN.finditer(text):
        groups = m.group(0).split(" ")
        # the longest run of its groups whose check digits hold — a word after the number is not part of it
        for keep in range(len(groups), 0, -1):
            candidate = " ".join(groups[:keep])
            if _iban_valid(candidate.replace(" ", "")):
                add(IBAN, m.start(), m.start() + len(candidate))
                break
    for m in _BIRTH_SLASH.finditer(text):
        _yy, month, day, tail = m.groups()
        if _birth_date_valid(month, day) and _birth_check_valid(m.group(1) + month + day + tail):
            add(BIRTH_NUMBER, m.start(), m.end())
    for m in _BIRTH_PLAIN.finditer(text):
        _yy, month, day, tail = m.groups()
        whole = m.group(0)
        if not whole.startswith("0") and _birth_date_valid(month, day) and _birth_check_valid(whole):
            add(BIRTH_NUMBER, m.start(), m.end())
    for m in _IC_DPH.finditer(text):
        add(IC_DPH, m.start(1), m.end(1))
    for m in _ICO.finditer(text):
        add(ICO, m.start(1), m.end(1))
    for m in _DIC.finditer(text):
        add(DIC, m.start(1), m.end(1))
    for m in _PHONE_INTERNATIONAL.finditer(text):
        if 9 <= _digit_count(m.group(0)) <= 15:
            add(PHONE, m.start(), m.end())
    for m in _PHONE_LOCAL.finditer(text):
        if 9 <= _digit_count(m.group(0)) <= 10:
            add(PHONE, m.start(), m.end())
    return found


def _listed(text: str, known: Mapping[str, Iterable[str]]) -> list[Finding]:
    """Every whole-word occurrence of a value the app knows — without regard to small letters and diacritics."""
    folded = _fold(text)
    found: list[Finding] = []
    for kind, values in known.items():
        if kind not in LABELS:
            raise ValueError(f"unknown kind of protected data {kind!r}; one of {', '.join(KINDS)}")
        for value in {v.strip() for v in values if v and len(v.strip()) >= MIN_LISTED_LENGTH}:
            needle = re.compile(r"(?<!\w)" + re.escape(_fold(value)) + r"(?!\w)")
            for m in needle.finditer(folded):
                found.append(Finding(kind, m.start(), m.end(), text[m.start() : m.end()]))
    return found


def find(text: str, known: Mapping[str, Iterable[str]] | None = None) -> list[Finding]:
    """What is protected in *text*, in its order, never two findings over one place. *known* — the values the app
    knows by kind (``{"person": [...], "company": [...]}``): its people, companies, addresses, or any other value of a
    kind it wants replaced for sure."""
    found = _shaped(text) + (_listed(text, known) if known else [])
    # a mark is no value — „heslo: [HESLO-0009]“ after the replacement is not a password left behind
    found = [f for f in found if not _MARK.fullmatch(f.value)]
    found.sort(key=lambda f: (f.start, -(f.end - f.start), _PRIORITY.index(f.kind)))
    kept: list[Finding] = []
    for finding in found:
        if kept and finding.start < kept[-1].end:
            continue
        kept.append(finding)
    return kept


def kinds(text: str, known: Mapping[str, Iterable[str]] | None = None) -> dict[str, int]:
    """How many protected values of each kind *text* holds — never the values (what an app may keep or show)."""
    counts: dict[str, int] = {}
    for finding in find(text, known):
        counts[finding.kind] = counts.get(finding.kind, 0) + 1
    return counts


# ── marks ───────────────────────────────────────────────────────────────────────────────────────────────────────────


def key_of(kind: str, value: str) -> str:
    """The form a value is kept under — one mark for its spellings (``Ján Novák`` and ``JAN NOVAK``, a phone with or
    without spaces)."""
    if kind in (PHONE, IBAN, BIRTH_NUMBER, ICO, DIC, IC_DPH):
        return re.sub(r"[\s/\-]", "", value).upper()
    return " ".join(_fold(value).split())


def mark(kind: str, number: int) -> str:
    return f"[{LABELS[kind]}-{number:04d}]"


def pseudonymize(text: str, table: Pseudonyms, known: Mapping[str, Iterable[str]] | None = None) -> Protected:
    """*text* with every protected value replaced by its mark from *table*."""
    findings = find(text, known)
    counts: dict[str, int] = {}
    parts: list[str] = []
    at = 0
    for finding in findings:
        parts.append(text[at : finding.start])
        parts.append(mark(finding.kind, table.number(finding.kind, finding.value)))
        counts[finding.kind] = counts.get(finding.kind, 0) + 1
        at = finding.end
    parts.append(text[at:])
    return Protected("".join(parts), counts)


_KIND_OF_LABEL = {label: kind for kind, label in LABELS.items()}


def restore(text: str, table: Pseudonyms) -> str:
    """Every mark in *text* back to its value — also a mark Claude wrote without its brackets; a mark the table does
    not know stays as it is."""

    def back(m: re.Match[str]) -> str:
        value = table.value(_KIND_OF_LABEL[m.group(1)], int(m.group(2)))
        return m.group(0) if value is None else value

    return _MARK.sub(back, text)


def restore_data(data: Any, table: Pseudonyms) -> Any:
    """:func:`restore` in every text of a structured answer (dicts, lists, strings)."""
    if isinstance(data, str):
        return restore(data, table)
    if isinstance(data, list):
        return [restore_data(item, table) for item in data]
    if isinstance(data, dict):
        return {key: restore_data(item, table) for key, item in data.items()}
    return data


# ── the table ───────────────────────────────────────────────────────────────────────────────────────────────────────


class MemoryPseudonyms:
    """The table of marks in memory — for tests and for one turn of an app without a database."""

    def __init__(self) -> None:
        self._numbers: dict[tuple[str, str], int] = {}
        self._values: dict[int, tuple[str, str]] = {}

    def number(self, kind: str, value: str) -> int:
        key = (kind, key_of(kind, value))
        if key not in self._numbers:
            self._numbers[key] = len(self._numbers) + 1
            self._values[self._numbers[key]] = (kind, value)
        return self._numbers[key]

    def value(self, kind: str, number: int) -> str | None:
        found = self._values.get(number)
        return found[1] if found and found[0] == kind else None


#: DEV-746: the key of the database lock every writer of the table of marks holds until its transaction ends — giving
#: or using a mark and deleting marks never run into each other (a question must not get a mark another one deletes).
MARKS_LOCK = 7_460_001


def lock(session: Session) -> None:
    """Hold the lock of the table of marks until *session*'s transaction ends (DEV-746)."""
    session.execute(select(func.pg_advisory_xact_lock(MARKS_LOCK)))


class DbPseudonyms:
    """The table of marks in the app's database (``kit_pseudonyms``) — the one place where a mark meets its value.

    DEV-746: *question* given — the question forgets its marks: a mark it gives is not kept and every mark it uses is
    recorded as used by it until *until* (:func:`forget` deletes them after it). Without — the marks are kept for good,
    also a mark a forgetting question gave before. A writer holds :func:`lock`."""

    def __init__(self, session: Session, *, question: uuid.UUID | None = None, until: datetime | None = None) -> None:
        if (question is None) != (until is None):
            raise ValueError("a question that forgets its marks says until when it may run")
        self._session = session
        self._question = question
        self._until = until

    def number(self, kind: str, value: str) -> int:
        key = key_of(kind, value)
        keep = self._question is None
        query = select(Pseudonym.id, Pseudonym.kept).where(Pseudonym.kind == kind, Pseudonym.key == key)
        found = self._session.execute(query).one_or_none()
        if found is None:
            try:
                with self._session.begin_nested():
                    row = Pseudonym(kind=kind, key=key, value=value, kept=keep)
                    self._session.add(row)
                number = row.id
            except IntegrityError:  # another turn gave the same value its mark meanwhile
                number = self._session.execute(query).one().id
        else:
            number = found.id
            if keep and not found.kept:
                self._session.execute(update(Pseudonym).where(Pseudonym.id == number).values(kept=True))
        if self._question is not None:
            self._session.execute(
                insert(PseudonymUse)
                .values(question=self._question, pseudonym_id=number, until=self._until)
                .on_conflict_do_nothing()
            )
        return number

    def value(self, kind: str, number: int) -> str | None:
        return self._session.execute(
            select(Pseudonym.value).where(Pseudonym.id == number, Pseudonym.kind == kind)
        ).scalar_one_or_none()


def forget(session: Session, now: datetime, question: uuid.UUID | None = None) -> int:
    """DEV-746 — *question* is over (also when it failed): its uses end. Uses past their time end too — the question of
    a process that fell over. Then every mark no question keeps and no running question uses is deleted, its value
    with it. Returns how many marks were deleted; the caller commits."""
    lock(session)
    if question is not None:
        session.execute(delete(PseudonymUse).where(PseudonymUse.question == question))
    session.execute(delete(PseudonymUse).where(PseudonymUse.until < now))
    in_use = exists().where(PseudonymUse.pseudonym_id == Pseudonym.id)
    deleted = session.execute(delete(Pseudonym).where(Pseudonym.kept.is_(False), ~in_use))
    return deleted.rowcount or 0


#: What gives an app's lists of values for one turn — e.g. its tables named in the manifest.
KnownSource = Callable[[Session], Mapping[str, Iterable[str]]]


def merge(*sources: Mapping[str, Iterable[str]] | None) -> dict[str, list[str]]:
    """Several lists by kind as one."""
    merged: dict[str, list[str]] = {}
    for source in sources:
        for kind, values in (source or {}).items():
            merged.setdefault(kind, []).extend(values)
    return merged

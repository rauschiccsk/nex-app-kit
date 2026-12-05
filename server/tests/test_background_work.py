"""DEV-630 — the server gives a background work in one shape, the one KONTRAKT.md names in „Práca na pozadí“ and the
kit's ``BackgroundWork`` draws: what runs, its state, how much of how much is done, when it started, why it failed.

05.12.2026 Orthodox Hermenia: the pairing ran 19 minutes with 181 calls of Claude while its screen said only
„Párovanie“ — its job counted nothing (0 of 0). The Director: „…ja tam nevidím, že prebieha niečo v pozadí.“"""

from __future__ import annotations

import re
import typing
from datetime import UTC, datetime
from pathlib import Path

import pytest
from pydantic import ValidationError

from nex_app_kit import BackgroundWork, BackgroundWorkState

CONTRACT = Path(__file__).resolve().parents[2] / "KONTRAKT.md"


def section() -> str:
    text = CONTRACT.read_text("utf-8")
    start = text.index("## Práca na pozadí")
    return text[start : text.index("\n## ", start + 3)]


def test_the_shape_has_exactly_the_contracts_fields_in_its_order() -> None:
    fields = re.findall(r"^\| `([a-z_]+)` \|", section(), re.MULTILINE)

    assert fields == list(BackgroundWork.model_fields)


def test_the_states_are_exactly_the_contracts() -> None:
    row = next(line for line in section().splitlines() if line.startswith("| `state` |"))

    assert re.findall(r"`([a-z]+)`", row)[1:] == list(typing.get_args(BackgroundWorkState))


def test_a_running_work_reads_as_the_kits_screen_expects_it() -> None:
    work = BackgroundWork(
        kind="pair_collection", state="running", done=95, total=250, started_at=datetime(2026, 12, 5, 11, 1, tzinfo=UTC)
    )

    assert work.model_dump(mode="json") == {
        "kind": "pair_collection",
        "state": "running",
        "done": 95,
        "total": 250,
        "started_at": "2026-12-05T11:01:00Z",
        "error_code": None,
    }


def test_a_work_that_cannot_count_yet_needs_only_its_kind_and_state() -> None:
    assert BackgroundWork(kind="convert_file", state="queued").model_dump(mode="json") == {
        "kind": "convert_file",
        "state": "queued",
        "done": None,
        "total": None,
        "started_at": None,
        "error_code": None,
    }


@pytest.mark.parametrize(
    "changes",
    [{"state": "working"}, {"done": -1}, {"total": -5}, {"done": 3, "total": 2}],
    ids=["a state the screen does not know", "less than nothing done", "a negative total", "more done than all"],
)
def test_a_work_the_screen_could_not_show_truthfully_is_refused(changes: dict) -> None:
    with pytest.raises(ValidationError):
        BackgroundWork(**{"kind": "pair_collection", "state": "running", **changes})

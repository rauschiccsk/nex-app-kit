"""DEV-630 — a work that runs in the background, in the one shape every app's server gives its screens.

KONTRAKT.md („Práca na pozadí“) names the fields; the kit's ``BackgroundWork`` draws them — that the work runs, how
much of how much is done, how long it runs and still takes, how it ended. An app's job keeps ``done`` and ``total``
current as soon as it knows how much awaits it; without them the screen can show only that it moves and for how long.

05.12.2026 Orthodox Hermenia: the pairing of an etalon collection ran 19 minutes with 181 calls of Claude while its
job counted nothing and its screen said only „Párovanie“."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Self

from pydantic import BaseModel, Field, model_validator

BackgroundWorkState = Literal["queued", "running", "paused", "failed", "done"]


class BackgroundWork(BaseModel):
    """What the screen needs to show a background work truthfully."""

    kind: str = Field(min_length=1)
    state: BackgroundWorkState
    done: int | None = Field(default=None, ge=0)
    total: int | None = Field(default=None, ge=0)
    started_at: datetime | None = None
    error_code: str | None = None

    @model_validator(mode="after")
    def _done_within_total(self) -> Self:
        if self.done is not None and self.total is not None and self.done > self.total:
            raise ValueError("done exceeds total")
        return self

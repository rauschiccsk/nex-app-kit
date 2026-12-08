"""The bounds of the person's own layout — one place for the table's CHECK, the server's refusal and the
frontend's handle (sent in every answer as ``limits``)."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Limit:
    min: int
    max: int
    default: int


#: The cockpit's bounds (DEV-82): narrow enough for a laptop, wide enough for long names.
SIDEBAR_WIDTH = Limit(min=180, max=360, default=224)


#: DEV-642 — what a colour theme's word looks like (``sede``, ``ostre``; a word nex-shared no longer knows —
#: ``tlmene``, ``ziva``, ``zakladna`` — reads there as Šedé, DEV-686): the list of themes is nex-shared's.
THEME_WORD = re.compile(r"[a-z][a-z0-9-]{0,31}")

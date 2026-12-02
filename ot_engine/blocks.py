"""BR-04 block release: a specialty's block is released to others if it is not filled >= 75%
by 14:00 on the previous day."""
from __future__ import annotations
from datetime import date, datetime, time, timedelta
from typing import Iterable

from .models import Block, Case, Theatre

FILL_THRESHOLD_PCT = 75
CUTOFF = time(14, 0)


def cutoff_for(day: date) -> datetime:
    """The deadline for `day`'s blocks: 14:00 the previous day."""
    return datetime.combine(day - timedelta(days=1), CUTOFF)


def booked_minutes(cases: Iterable[Case], block: Block, day: date) -> int:
    """Case minutes booked in the block's theatre by the block's specialty on `day`.
    Turnover is not counted. The caller passes only cases booked by the cutoff."""
    return sum(c.duration_min for c in cases
               if c.is_placed and c.theatre_id == block.theatre_id
               and c.start.date() == day and c.specialty == block.specialty)


def fill_percent(cases: Iterable[Case], block: Block, theatre: Theatre, day: date) -> float:
    return 100.0 * booked_minutes(cases, block, day) / theatre.open_minutes


def is_block_released(block: Block, theatre: Theatre, cases_booked_by_cutoff: Iterable[Case],
                      day: date) -> bool:
    """True if the block is NOT filled to at least 75%. Exactly 75% is NOT released.
    Integer arithmetic avoids float rounding at the boundary."""
    booked = booked_minutes(cases_booked_by_cutoff, block, day)
    return booked * 100 < FILL_THRESHOLD_PCT * theatre.open_minutes

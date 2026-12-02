"""Shared data classes. Agree any change to these with the whole team first."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional

GENERAL, LOCAL, REGIONAL = "GENERAL", "LOCAL", "REGIONAL"
LIGHT_ANAESTHESIA = (LOCAL, REGIONAL)   # may share an anaesthetist across 2 theatres


@dataclass(frozen=True)
class Theatre:
    theatre_id: str
    type: str                 # general / cardiac / ortho
    open_min: int = 8 * 60    # minutes after midnight (08:00)
    close_min: int = 20 * 60  # 20:00

    @property
    def open_minutes(self) -> int:
        return self.close_min - self.open_min


@dataclass(frozen=True)
class Block:
    theatre_id: str
    weekday: int              # 0 = Monday ... 6 = Sunday
    specialty: str


@dataclass(frozen=True)
class EquipmentItem:
    name: str
    count: int


@dataclass(frozen=True)
class Surgeon:
    surgeon_id: str
    name: str = ""
    specialty: str = ""


@dataclass(frozen=True)
class Anaesthetist:
    anaesthetist_id: str
    name: str = ""


@dataclass
class Case:
    """A surgery request, and a scheduled case once theatre_id and start are set.
    duration_min comes from the estimator (Member B). end = start + duration_min."""
    case_id: str
    surgeon_id: str
    anaesthetist_id: Optional[str] = None
    anaesthesia: str = GENERAL
    equipment: tuple = field(default_factory=tuple)
    duration_min: int = 0
    specialty: str = ""
    theatre_id: Optional[str] = None
    start: Optional[datetime] = None

    @property
    def end(self) -> Optional[datetime]:
        if self.start is None:
            return None
        return self.start + timedelta(minutes=self.duration_min)

    @property
    def is_placed(self) -> bool:
        return self.theatre_id is not None and self.start is not None


ScheduledCase = Case  # same class; "scheduled" just means placed

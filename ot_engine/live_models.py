"""C-owned state for live events; shared Case objects remain unchanged."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from .models import Block, Case, Theatre


@dataclass
class LiveEvent:
    seq: int
    timestamp: datetime
    type: str
    case_id: Optional[str] = None
    surgeon_id: Optional[str] = None
    payload: dict[str, Any] = field(default_factory=dict)


@dataclass
class LiveCaseInfo:
    case_id: str
    priority: str = "ELECTIVE"
    status: str = "SCHEDULED"
    bumped_once: bool = False
    scheduled_start: Optional[datetime] = None
    infectious: Optional[bool] = None
    premedication_timestamp: Optional[datetime] = None


@dataclass
class BumpRecord:
    event_time: datetime
    emergency_case_id: str
    case_id: str
    theatre_id: str
    scheduled_start: datetime
    reschedule_status: str = "PENDING"


@dataclass
class LiveState:
    schedule: list[Case] = field(default_factory=list)
    info: dict[str, LiveCaseInfo] = field(default_factory=dict)
    bump_log: list[BumpRecord] = field(default_factory=list)
    unscheduled: list[str] = field(default_factory=list)
    event_log: list[str] = field(default_factory=list)
    now: Optional[datetime] = None
    cases: dict[str, Case] = field(default_factory=dict)
    theatres: list[Theatre] = field(default_factory=list)
    blocks: list[Block] = field(default_factory=list)
    equipment_counts: dict[str, int] = field(default_factory=dict)
    emergency_theatre_id: Optional[str] = None
    cases_booked_by_cutoff: dict[Any, list[Case]] = field(default_factory=dict)
    surgeon_unavailable: dict[str, list[tuple[datetime, datetime]]] = field(default_factory=dict)
    reschedule_queue: list[str] = field(default_factory=list)
    rescheduling: bool = False

    def __post_init__(self) -> None:
        for case in self.schedule:
            self.cases.setdefault(case.case_id, case)
            info = self.info.setdefault(case.case_id, LiveCaseInfo(case.case_id))
            if info.scheduled_start is None:
                info.scheduled_start = case.start
        for case_id, case in self.cases.items():
            self.info.setdefault(
                case_id,
                LiveCaseInfo(case_id, status="SCHEDULED" if case.is_placed else "UNSCHEDULED",
                             scheduled_start=case.start),
            )

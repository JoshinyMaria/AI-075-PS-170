"""Request and history loaders with validation (Member B).

Bad rows are skipped and reported as "file line N: reason", the same style as loaders.py.

ASSUMED CSV HEADERS (change the tuples below when the official files arrive in Week 2):
  requests.csv  case_id,patient,procedure,surgeon_id,specialty,urgency,requested_date,anaesthesia,asa
                optional: equipment (items split by ;), paediatric, diabetic, infectious (yes/no), age
  history.csv   surgeon_id,procedure,duration_min,date
"""
from __future__ import annotations
import csv
import re
from dataclasses import dataclass
from datetime import date

from .models import Case, GENERAL, LOCAL, REGIONAL

ELECTIVE, URGENT, EMERGENCY = "ELECTIVE", "URGENT", "EMERGENCY"
URGENCIES = (ELECTIVE, URGENT, EMERGENCY)
ANAESTHESIA_TYPES = (GENERAL, LOCAL, REGIONAL)

REQUEST_COLUMNS = ("case_id", "patient", "procedure", "surgeon_id", "specialty",
                   "urgency", "requested_date", "anaesthesia", "asa")
HISTORY_COLUMNS = ("surgeon_id", "procedure", "duration_min", "date")
PAEDIATRIC_AGE = 18

# Other header names the official files might use, mapped to the names used in this module.
ALIASES = {
    "request_id": "case_id", "patient_id": "patient", "patient_name": "patient",
    "procedure_code": "procedure", "surgeon": "surgeon_id",
    "request_date": "requested_date",
    "equipment_needed": "equipment", "equipment_required": "equipment",
    "anaesthesia_type": "anaesthesia", "anaesthesia_type_planned": "anaesthesia",
    "asa_grade": "asa", "duration": "duration_min", "duration_minutes": "duration_min",
}


@dataclass
class SurgeryRequest:
    case_id: str
    patient: str
    procedure: str
    surgeon_id: str
    specialty: str
    urgency: str
    requested_date: date
    anaesthesia: str
    asa: int
    equipment: tuple = ()
    paediatric: bool = False
    diabetic: bool = False
    infectious: bool = False
    duration_min: int = 0          # filled by the estimator (BR-05)

    def to_case(self, theatre_id=None, start=None, anaesthetist_id=None) -> Case:
        return Case(self.case_id, self.surgeon_id, anaesthetist_id, self.anaesthesia,
                    self.equipment, self.duration_min, self.specialty, theatre_id, start)


@dataclass(frozen=True)
class HistoryRecord:
    surgeon_id: str
    procedure: str
    duration_min: int
    date: date


def _flag(text: str) -> bool:
    return text.strip().lower() in ("1", "y", "yes", "true")


def _rows(path, name, required, errors, extra_aliases=None):
    aliases = {**ALIASES, **(extra_aliases or {})}
    try:
        f = open(path, newline="", encoding="utf-8-sig")
    except OSError as e:
        errors.append(f"{name}: cannot open file ({e})")
        return
    with f:
        reader = csv.DictReader(f)
        reader.fieldnames = [aliases.get(h.strip().lower(), h.strip().lower())
                             for h in (reader.fieldnames or [])]
        headers = reader.fieldnames
        missing = [c for c in required if c not in headers]
        if missing:
            errors.append(f"{name}: missing column(s) {', '.join(missing)}")
            return
        for row in reader:
            clean = {(k or ""): (v or "").strip() for k, v in row.items()}
            yield reader.line_num, clean


def load_history(path):
    out, errors = [], []
    for ln, r in _rows(path, "history", HISTORY_COLUMNS, errors):
        try:
            if not r["surgeon_id"] or not r["procedure"]:
                raise ValueError("surgeon_id and procedure are required")
            mins = int(r["duration_min"])
            if mins <= 0:
                raise ValueError("duration_min must be positive")
            out.append(HistoryRecord(r["surgeon_id"], r["procedure"], mins,
                                     date.fromisoformat(r["date"])))
        except ValueError as e:
            errors.append(f"history line {ln}: {e}")
    return out, errors


def load_requests(path, equipment_counts=None, surgeon_ids=None):
    """equipment_counts and surgeon_ids (from Member A's load_resources) are optional;
    when given, unknown equipment or surgeons are rejected."""
    out, errors, seen = [], [], set()
    for ln, r in _rows(path, "requests", REQUEST_COLUMNS, errors, {"date": "requested_date"}):
        try:
            cid = r["case_id"]
            if not cid:
                raise ValueError("empty case_id")
            if cid in seen:
                raise ValueError(f"duplicate case_id {cid}")
            if not r["procedure"] or not r["specialty"]:
                raise ValueError("procedure and specialty are required")
            if surgeon_ids is not None and r["surgeon_id"] not in surgeon_ids:
                raise ValueError(f"unknown surgeon_id {r['surgeon_id']}")
            urgency = r["urgency"].upper()
            if urgency not in URGENCIES:
                raise ValueError(f"urgency '{r['urgency']}' must be one of {URGENCIES}")
            anaes = r["anaesthesia"].upper()
            if anaes not in ANAESTHESIA_TYPES:
                raise ValueError(f"anaesthesia '{r['anaesthesia']}' must be one of {ANAESTHESIA_TYPES}")
            asa = int(r["asa"])
            if not 1 <= asa <= 6:
                raise ValueError("asa must be between 1 and 6")
            equip = tuple(x.strip() for x in re.split(r"[;|]", r.get("equipment", "")) if x.strip())
            if equipment_counts is not None:
                bad = [x for x in equip if x not in equipment_counts]
                if bad:
                    raise ValueError(f"unknown equipment {bad}")
            paed = _flag(r.get("paediatric", ""))
            if r.get("age"):
                paed = paed or int(r["age"]) < PAEDIATRIC_AGE
            seen.add(cid)
            out.append(SurgeryRequest(
                cid, r["patient"], r["procedure"], r["surgeon_id"], r["specialty"], urgency,
                date.fromisoformat(r["requested_date"]), anaes, asa, equip, paed,
                _flag(r.get("diabetic", "")), _flag(r.get("infectious", ""))))
        except ValueError as e:
            errors.append(f"requests line {ln}: {e}")
    return out, errors


def load_cases(history_path, requests_path, equipment_counts=None, surgeon_ids=None):
    """Returns (requests, history, errors)."""
    history, e1 = load_history(history_path)
    requests, e2 = load_requests(requests_path, equipment_counts, surgeon_ids)
    return requests, history, e1 + e2

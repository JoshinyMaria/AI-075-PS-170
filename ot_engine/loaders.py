"""Loaders and validators for the resource files (theatres, blocks, equipment, rosters).

Each loader returns (records, errors). Bad rows are skipped and reported with file, line number and
reason, so one bad record never crashes the run. load_resources() bundles all four files.

ASSUMED CSV HEADERS (adjust COLUMNS below when the real sample files arrive in Week 2):
  theatres.csv      theatre_id,type,open,close          (open/close as HH:MM, default 08:00/20:00)
  blocks.csv        theatre_id,weekday,specialty        (weekday as Mon..Sun or 0..6)
  equipment.csv     item,count
  surgeons.csv      surgeon_id,name,specialty
  anaesthetists.csv anaesthetist_id,name
"""
from __future__ import annotations
import csv
from dataclasses import dataclass, field

from .models import Theatre, Block, EquipmentItem, Surgeon, Anaesthetist

COLUMNS = {
    "theatres": ("theatre_id", "type"),
    "blocks": ("theatre_id", "weekday", "specialty"),
    "equipment": ("item", "count"),
    "surgeons": ("surgeon_id", "name"),
    "anaesthetists": ("anaesthetist_id", "name"),
}
THEATRE_TYPES = {"general", "cardiac", "ortho"}
WEEKDAYS = {n: i for i, n in enumerate(["mon", "tue", "wed", "thu", "fri", "sat", "sun"])}


def _hhmm(text: str) -> int:
    h, m = text.strip().split(":")
    h, m = int(h), int(m)
    if not (0 <= h < 24 and 0 <= m < 60):
        raise ValueError(f"invalid time '{text}'")
    return h * 60 + m


def _read(path, name, errors):
    """Yield (line_number, row dict) after checking required headers exist."""
    try:
        f = open(path, newline="", encoding="utf-8-sig")
    except OSError as e:
        errors.append(f"{name}: cannot open file ({e})")
        return
    with f:
        reader = csv.DictReader(f)
        headers = [h.strip().lower() for h in (reader.fieldnames or [])]
        missing = [c for c in COLUMNS[name] if c not in headers]
        if missing:
            errors.append(f"{name}: missing column(s) {', '.join(missing)}")
            return
        for row in reader:
            clean = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            yield reader.line_num, clean


def load_theatres(path):
    out, errors, seen = [], [], set()
    for ln, r in _read(path, "theatres", errors):
        try:
            if not r["theatre_id"]:
                raise ValueError("empty theatre_id")
            if r["theatre_id"] in seen:
                raise ValueError(f"duplicate theatre_id {r['theatre_id']}")
            t = r["type"].lower()
            if t not in THEATRE_TYPES:
                raise ValueError(f"type '{r['type']}' must be one of {sorted(THEATRE_TYPES)}")
            o = _hhmm(r["open"]) if r.get("open") else 8 * 60
            c = _hhmm(r["close"]) if r.get("close") else 20 * 60
            if c <= o:
                raise ValueError("close must be after open")
            out.append(Theatre(r["theatre_id"], t, o, c))
            seen.add(r["theatre_id"])
        except ValueError as e:
            errors.append(f"theatres line {ln}: {e}")
    return out, errors


def load_blocks(path, theatre_ids=None):
    out, errors, seen = [], [], set()
    for ln, r in _read(path, "blocks", errors):
        try:
            if theatre_ids is not None and r["theatre_id"] not in theatre_ids:
                raise ValueError(f"unknown theatre_id {r['theatre_id']}")
            w = r["weekday"].lower()
            wd = int(w) if w.isdigit() else WEEKDAYS.get(w[:3])
            if wd is None or not 0 <= wd <= 6:
                raise ValueError(f"invalid weekday '{r['weekday']}'")
            if not r["specialty"]:
                raise ValueError("empty specialty")
            key = (r["theatre_id"], wd)
            if key in seen:
                raise ValueError(f"theatre {r['theatre_id']} already has a block on weekday {wd}")
            seen.add(key)
            out.append(Block(r["theatre_id"], wd, r["specialty"]))
        except ValueError as e:
            errors.append(f"blocks line {ln}: {e}")
    return out, errors


def load_equipment(path):
    out, errors, seen = [], [], set()
    for ln, r in _read(path, "equipment", errors):
        try:
            if not r["item"]:
                raise ValueError("empty item name")
            if r["item"] in seen:
                raise ValueError(f"duplicate item {r['item']}")
            n = int(r["count"])
            if n < 1:
                raise ValueError("count must be at least 1")
            seen.add(r["item"])
            out.append(EquipmentItem(r["item"], n))
        except ValueError as e:
            errors.append(f"equipment line {ln}: {e}")
    return out, errors


def _load_roster(path, name, id_col, cls, extra=()):
    out, errors, seen = [], [], set()
    for ln, r in _read(path, name, errors):
        if not r[id_col]:
            errors.append(f"{name} line {ln}: empty {id_col}")
        elif r[id_col] in seen:
            errors.append(f"{name} line {ln}: duplicate {id_col} {r[id_col]}")
        else:
            seen.add(r[id_col])
            out.append(cls(r[id_col], r.get("name", ""), *[r.get(x, "") for x in extra]))
    return out, errors


def load_surgeons(path):
    return _load_roster(path, "surgeons", "surgeon_id", Surgeon, extra=("specialty",))


def load_anaesthetists(path):
    return _load_roster(path, "anaesthetists", "anaesthetist_id", Anaesthetist)


@dataclass
class Resources:
    theatres: list = field(default_factory=list)
    blocks: list = field(default_factory=list)
    equipment: list = field(default_factory=list)
    surgeons: list = field(default_factory=list)
    anaesthetists: list = field(default_factory=list)
    errors: list = field(default_factory=list)

    @property
    def equipment_counts(self) -> dict:
        return {e.name: e.count for e in self.equipment}


def load_resources(theatres, blocks, equipment, surgeons, anaesthetists) -> Resources:
    """Load all five resource files (paths). Errors from every file are collected in .errors."""
    r = Resources()
    r.theatres, e1 = load_theatres(theatres)
    r.blocks, e2 = load_blocks(blocks, {t.theatre_id for t in r.theatres})
    r.equipment, e3 = load_equipment(equipment)
    r.surgeons, e4 = load_surgeons(surgeons)
    r.anaesthetists, e5 = load_anaesthetists(anaesthetists)
    r.errors = e1 + e2 + e3 + e4 + e5
    return r

"""Provisional command-file entry point for the OT scheduling engine."""
from __future__ import annotations

import argparse
import csv
import importlib
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

from ot_engine import b_adapter
from ot_engine.b_adapter import BNotIntegratedError
from ot_engine.bump_report import format_bump_report, write_bump_report
from ot_engine.dispatcher import run_all_events
from ot_engine.event_loader import load_events
from ot_engine.live_models import LiveState
from ot_engine.loaders import load_resources

COMMANDS = (
    "theatres",
    "blocks",
    "equipment",
    "surgeons",
    "anaesthetists",
    "cases",
    "requests",
    "events",
    "output",
    "run_date",
    "emergency_theatre_id",
    "b_module",
)

RESOURCE_COMMANDS = ("theatres", "blocks", "equipment", "surgeons", "anaesthetists")


def parse_command_file(path):
    """Read provisional CSV key,value commands; unknown keys are explicit errors."""
    values = {}
    with open(path, newline="", encoding="utf-8-sig") as stream:
        for line_number, row in enumerate(csv.reader(stream), start=1):
            if not row or not any(cell.strip() for cell in row):
                continue
            if len(row) != 2:
                raise ValueError(f"{path} line {line_number}: expected command,value")
            key, value = (item.strip() for item in row)
            if key.lower() in {"command", "key"} and value.lower() in {"value", "path"}:
                continue
            key = key.lower()
            if key not in COMMANDS:
                raise ValueError(f"{path} line {line_number}: unknown command '{key}'")
            if key in values:
                raise ValueError(f"{path} line {line_number}: duplicate command '{key}'")
            values[key] = value
    return values


def _resolve_command_paths(values, command_file, output_override=None):
    base = Path(command_file).resolve().parent
    resolved = dict(values)
    for key in (*RESOURCE_COMMANDS, "cases", "requests", "events", "output"):
        if key not in resolved:
            continue
        path = Path(resolved[key])
        resolved[key] = str(path if path.is_absolute() else base / path)
    if output_override:
        resolved["output"] = str(Path(output_override).resolve())
    return resolved


def _b_functions(module_name):
    if not module_name:
        return b_adapter.load_cases, b_adapter.schedule_day, b_adapter
    module = importlib.import_module(module_name)
    load_cases = getattr(module, "load_cases", None)
    schedule_day = getattr(module, "schedule_day", None)
    if not callable(load_cases):
        raise BNotIntegratedError(
            f"B module '{module_name}' does not provide load_cases(command, resources)"
        )
    if not callable(schedule_day):
        raise BNotIntegratedError(
            f"B module '{module_name}' does not provide schedule_day(day, cases, resources)"
        )
    return load_cases, schedule_day, module


def _case_map(loaded):
    if isinstance(loaded, dict):
        return {case.case_id: case for case in loaded.values()}
    return {case.case_id: case for case in loaded}


def _report(module, name, schedule, missing_text, day=None, state=None):
    function = getattr(module, name, None) if module is not None else None
    if not callable(function):
        return missing_text
    import inspect
    try:
        signature = inspect.signature(function)
        signature.bind(schedule, day, state)
    except (TypeError, ValueError):
        try:
            signature.bind(schedule, day)
            return str(function(schedule, day))
        except (TypeError, ValueError):
            return str(function(schedule))
    return str(function(schedule, day, state))


def _render_output(schedule_text, utilisation_text, state):
    bump_text = format_bump_report(state.bump_log)
    sections = [
        "THEATRE SCHEDULES",
        schedule_text,
        "UTILISATION",
        utilisation_text,
        "EVENT LOG",
        "\n".join(state.event_log) if state.event_log else "(no events)",
        "BUMP REPORT",
        bump_text.rstrip("\n"),
    ]
    return "\n\n".join(sections) + "\n"


def run_command_file(command_file, output_override=None):
    values = parse_command_file(command_file)
    missing = [key for key in (*RESOURCE_COMMANDS, "cases", "requests", "events", "output")
               if not values.get(key)]
    if missing:
        raise ValueError(f"missing command(s): {', '.join(missing)}")
    values = _resolve_command_paths(values, command_file, output_override)

    resources = load_resources(*(values[key] for key in RESOURCE_COMMANDS))
    if resources.errors:
        raise ValueError("resource loading failed:\n" + "\n".join(resources.errors))

    load_cases, schedule_day, b_module = _b_functions(values.get("b_module"))
    cases = _case_map(load_cases(values, resources))
    current_day = date.fromisoformat(values["run_date"]) if values.get("run_date") else date.today()
    schedule_day_value = current_day + timedelta(days=1)
    schedule_warning = ""
    try:
        schedule = list(schedule_day(schedule_day_value, list(cases.values()), resources))
    except BNotIntegratedError as exc:
        schedule = []
        schedule_warning = str(exc)
    if schedule_warning:
        print(f"WARNING: {schedule_warning}; live events will run against an empty day schedule.")
    for case in schedule:
        cases.setdefault(case.case_id, case)

    state = LiveState(
        schedule=schedule,
        cases=cases,
        theatres=resources.theatres,
        blocks=resources.blocks,
        equipment_counts=resources.equipment_counts,
        emergency_theatre_id=values.get("emergency_theatre_id") or None,
        now=datetime.combine(schedule_day_value, time.min),
    )
    events, errors = load_events(
        values["events"], state.cases, resources.surgeons
    )
    for error in errors:
        state.event_log.append(f"event load error: {error}")
    run_all_events(events, state)

    schedule_text = _report(
        b_module, "schedule_report", state.schedule,
        "Member B schedule_report not integrated; no schedule report available.",
        schedule_day_value,
        state,
    )
    utilisation_text = _report(
        b_module, "utilisation_report", state.schedule,
        "Member B utilisation_report not integrated; no utilisation report available.",
        schedule_day_value,
        state,
    )
    output = Path(values["output"])
    output.mkdir(parents=True, exist_ok=True)
    rendered = _render_output(schedule_text, utilisation_text, state)
    (output / "run_output.txt").write_text(rendered, encoding="utf-8", newline="")
    write_bump_report(output / "bump_report.csv", state.bump_log)
    (output / "event_log.txt").write_text(
        "\n".join(state.event_log) + ("\n" if state.event_log else ""),
        encoding="utf-8", newline="",
    )
    print(rendered, end="")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command_file", help="provisional CSV key,value command file")
    parser.add_argument("--output-folder", help="override output folder for this run")
    args = parser.parse_args(argv)
    try:
        return run_command_file(args.command_file, args.output_folder)
    except (OSError, ValueError, ImportError, BNotIntegratedError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

import os
import subprocess
import sys
from datetime import datetime, time, timedelta
from pathlib import Path


ROOT = Path(__file__).parents[1]


def _write(path, text):
    path.write_text(text, encoding="utf-8", newline="")
    return path


def test_main_runs_with_b_stub_and_writes_bump_report(tmp_path):
    run_date = datetime(2032, 5, 6).date()
    schedule_day = run_date + timedelta(days=1)
    theatre_path = _write(
        tmp_path / "theatres.csv",
        "theatre_id,type,open,close\nRUN-OT,general,08:00,17:00\n",
    )
    block_path = _write(
        tmp_path / "blocks.csv",
        "theatre_id,weekday,specialty\n"
        f"RUN-OT,{(schedule_day + timedelta(days=1)).weekday()},ORTHO\n"
        f"RUN-OT,{(schedule_day + timedelta(days=2)).weekday()},ORTHO\n",
    )
    equipment_path = _write(tmp_path / "equipment.csv", "item,count\n")
    surgeon_path = _write(
        tmp_path / "surgeons.csv",
        "surgeon_id,name,specialty\nRUN-S1,Surgeon One,ORTHO\nRUN-S2,Surgeon Two,ORTHO\n",
    )
    anaesthetist_path = _write(
        tmp_path / "anaesthetists.csv", "anaesthetist_id,name\nRUN-A1,Anaesthetist\n"
    )
    _write(tmp_path / "requests.csv", "request_id\n")
    _write(
        tmp_path / "events.csv",
        "timestamp,type,case_id,surgeon_id,payload\n"
        f"{schedule_day.isoformat()}T08:00:00,EMERGENCY_ADD,RUN-EM,,\n",
    )
    _write(
        tmp_path / "b_smoke_stub.py",
        "from datetime import datetime, time\n"
        "from ot_engine.models import Case\n"
        "def load_cases(command, resources):\n"
        "    return [Case('RUN-EL', 'RUN-S1', duration_min=30, specialty='ORTHO'), "
        "Case('RUN-EM', 'RUN-S2', duration_min=90, specialty='ORTHO')]\n"
        "def schedule_day(day, cases, resources):\n"
        "    elective = next(case for case in cases if case.case_id == 'RUN-EL')\n"
        "    elective.theatre_id = 'RUN-OT'\n"
        "    elective.start = datetime.combine(day, time(9, 1))\n"
        "    return [elective]\n"
        "def schedule_report(schedule): return 'stub schedule'\n"
        "def utilisation_report(schedule): return 'stub utilisation'\n",
    )
    command_file = _write(
        tmp_path / "commands.csv",
        "\n".join((
            f"theatres,{theatre_path.name}",
            f"blocks,{block_path.name}",
            f"equipment,{equipment_path.name}",
            f"surgeons,{surgeon_path.name}",
            f"anaesthetists,{anaesthetist_path.name}",
            "cases,cases.csv",
            "requests,requests.csv",
            "events,events.csv",
            "output,output",
            f"run_date,{run_date.isoformat()}",
            "b_module,b_smoke_stub",
        )) + "\n",
    )
    _write(tmp_path / "cases.csv", "case_id\n")
    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join(
        (str(ROOT), str(tmp_path), environment.get("PYTHONPATH", ""))
    )

    completed = subprocess.run(
        [sys.executable, str(ROOT / "main.py"), str(command_file)],
        cwd=ROOT, env=environment, capture_output=True, text=True, check=False,
    )

    assert completed.returncode == 0, completed.stderr
    report = tmp_path / "output" / "bump_report.csv"
    assert report.exists()
    rows = report.read_text(encoding="utf-8").splitlines()
    assert len(rows) == 2
    assert "RUN-EM,RUN-EL" in rows[1]
    assert "BUMP REPORT" in completed.stdout
    assert (tmp_path / "output" / "event_log.txt").exists()

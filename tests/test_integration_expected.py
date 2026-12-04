import os
import subprocess
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).parents[1]
OFFICIAL = ROOT / "sample_data" / "official"
EXPECTED = ROOT / "expected"


def test_official_day_outputs_match_expected_files(tmp_path):
    command_files = [OFFICIAL / "commands_day1.csv", OFFICIAL / "commands_day2.csv"]
    official_inputs = sorted(OFFICIAL.glob("*.csv")) if OFFICIAL.exists() else []
    expected_files = sorted(path for path in EXPECTED.glob("*") if path.is_file()) \
        if EXPECTED.exists() else []
    missing = []
    if not OFFICIAL.is_dir():
        missing.append("sample_data/official/")
    if not EXPECTED.is_dir():
        missing.append("expected/")
    if not official_inputs:
        missing.append("official input files")
    if any(not path.is_file() for path in command_files):
        missing.append("commands_day1.csv and/or commands_day2.csv")
    if len(expected_files) < 2:
        missing.append("two Day 1/Day 2 expected output files")
    if missing:
        pytest.skip(
            "official sample data not present: " + ", ".join(missing)
        )

    environment = os.environ.copy()
    environment["PYTHONPATH"] = os.pathsep.join(
        (str(ROOT), environment.get("PYTHONPATH", ""))
    )
    expected_pair = expected_files[:2]
    for day_index, (command_file, expected_file) in enumerate(
        zip(command_files, expected_pair), start=1
    ):
        output_dir = tmp_path / f"day{day_index}"
        run = subprocess.run(
            [sys.executable, str(ROOT / "main.py"), str(command_file),
             "--output-folder", str(output_dir)],
            cwd=ROOT, env=environment, capture_output=True, text=True, check=False,
        )
        assert run.returncode == 0, (
            f"Day {day_index} main.py failed.\n"
            f"Official inputs: {[path.name for path in official_inputs]}\n"
            f"Expected files: {[path.name for path in expected_files]}\n"
            f"stdout:\n{run.stdout}\nstderr:\n{run.stderr}"
        )
        actual_file = output_dir / "run_output.txt"
        diff = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "diff_expected.py"),
             str(actual_file), str(expected_file)],
            cwd=ROOT, capture_output=True, text=True, check=False,
        )
        assert diff.returncode == 0, (
            f"Day {day_index} output differs from {expected_file.name}.\n{diff.stdout}"
        )

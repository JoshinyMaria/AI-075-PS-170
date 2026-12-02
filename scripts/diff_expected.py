"""Compare two UTF-8 text files and print a unified diff on mismatch."""
from __future__ import annotations

import difflib
import sys
from pathlib import Path


def compare_files(actual_path, expected_path):
    actual = Path(actual_path).read_text(encoding="utf-8").splitlines(keepends=True)
    expected = Path(expected_path).read_text(encoding="utf-8").splitlines(keepends=True)
    if actual == expected:
        return 0
    print("".join(difflib.unified_diff(
        expected, actual,
        fromfile=str(expected_path),
        tofile=str(actual_path),
    )), end="")
    return 1


def main(argv=None):
    arguments = list(sys.argv[1:] if argv is None else argv)
    if len(arguments) != 2:
        print("usage: diff_expected.py ACTUAL EXPECTED", file=sys.stderr)
        return 2
    return compare_files(arguments[0], arguments[1])


if __name__ == "__main__":
    raise SystemExit(main())

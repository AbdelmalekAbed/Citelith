"""Fail closed unless all nine P1.1 tests run against real PostgreSQL."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

EXPECTED_DATABASE_TESTS = 9


def database_results_passed(report: Path) -> bool:
    try:
        cases = ElementTree.parse(report).getroot().findall(".//testcase")
    except (OSError, ElementTree.ParseError):
        return False
    return len(cases) == EXPECTED_DATABASE_TESTS and all(
        case.find(outcome) is None for case in cases for outcome in ("skipped", "failure", "error")
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="evidoc-db-tests-") as directory:
        report = Path(directory) / "results.xml"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "backend/tests/test_database.py",
                "-m",
                "integration",
                "--tb=short",
                f"--junitxml={report}",
            ],
            env={**os.environ, "EVIDOC_RUN_DB_TESTS": "1"},
            check=False,
        )
        if result.returncode != 0 or not database_results_passed(report):
            print("FAIL: all nine real PostgreSQL tests must pass; skips are forbidden")
            return 1
    print("PASS: nine real PostgreSQL tests executed; zero skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

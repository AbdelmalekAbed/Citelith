"""Designated CI gate: all integrated tenant cases must execute without skips."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

EXPECTED_TENANT_TESTS = 65


def tenant_results_passed(report: Path) -> bool:
    try:
        cases = ElementTree.parse(report).getroot().findall(".//testcase")
    except (OSError, ElementTree.ParseError):
        return False
    return len(cases) == EXPECTED_TENANT_TESTS and all(
        case.find(outcome) is None for case in cases for outcome in ("skipped", "failure", "error")
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="evidoc-tenant-tests-") as directory:
        report = Path(directory) / "results.xml"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "backend/tests/tenant",
                "-m",
                "tenant_integration",
                "--tb=short",
                f"--junitxml={report}",
            ],
            env={**os.environ, "EVIDOC_RUN_TENANT_TESTS": "1", "EVIDOC_RUN_DB_TESTS": "1"},
            check=False,
        )
        if result.returncode != 0 or not tenant_results_passed(report):
            print("FAIL: all tenant security cases must pass; skipped/missing cases are forbidden")
            return 1
    print(f"PASS: {EXPECTED_TENANT_TESTS} tenant security tests executed; zero skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

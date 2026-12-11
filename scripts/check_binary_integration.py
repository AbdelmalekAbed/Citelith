"""Fail-closed binary gate: exact reviewed cases, not merely a matching total."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

EXPECTED_CASES = frozenset(json.loads(Path(__file__).with_name("binary_cases.json").read_text()))
EXPECTED_BINARY_TESTS = 21


def binary_results_passed(report: Path) -> bool:
    try:
        cases = ElementTree.parse(report).getroot().findall(".//testcase")
    except (OSError, ElementTree.ParseError):
        return False
    identities = {case.get("classname", "") + "." + case.get("name", "") for case in cases}
    return (
        len(cases) == EXPECTED_BINARY_TESTS
        and len(EXPECTED_CASES) == EXPECTED_BINARY_TESTS
        and identities == EXPECTED_CASES
        and all(
            case.find(outcome) is None
            for case in cases
            for outcome in ["skipped", "failure", "error"]
        )
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="evidoc-binary-tests-") as directory:
        report = Path(directory) / "results.xml"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "backend/tests/binary_integration",
                "-m",
                "binary_integration",
                "--tb=short",
                f"--junitxml={report}",
            ],
            env={
                **os.environ,
                "EVIDOC_RUN_BINARY_TESTS": "1",
                "EVIDOC_RUN_DOCUMENT_TESTS": "1",
                "EVIDOC_RUN_TENANT_TESTS": "1",
            },
            check=False,
        )
        if result.returncode != 0 or not binary_results_passed(report):
            print(
                "FAIL: binary gate requires every exact reviewed case; "
                "missing, substituted, skipped or failed cases forbidden"
            )
            return 1
    print(f"PASS: {EXPECTED_BINARY_TESTS} exact real binary cases; zero skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

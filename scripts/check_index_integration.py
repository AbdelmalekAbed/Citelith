"""Fail-closed index gate: exact reviewed cases, not merely a matching total."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

EXPECTED_CASES = frozenset(json.loads(Path(__file__).with_name("index_cases.json").read_text()))
EXPECTED_INDEX_TESTS = 74


def index_results_passed(report: Path) -> bool:
    try:
        root = ElementTree.parse(report).getroot()
        if root.tag != "testsuites" or len(root) != 1 or root[0].tag != "testsuite":
            return False
        suite = root[0]
        cases = suite.findall("testcase")
        if any(
            child.tag not in {"testcase", "properties", "system-out", "system-err"}
            for child in suite
        ):
            return False
        for key, expected in (
            ("tests", EXPECTED_INDEX_TESTS),
            ("failures", 0),
            ("errors", 0),
            ("skipped", 0),
        ):
            if key in suite.attrib and suite.get(key) != str(expected):
                return False
    except (OSError, ElementTree.ParseError):
        return False
    identities = {case.get("classname", "") + "." + case.get("name", "") for case in cases}
    return (
        len(cases) == EXPECTED_INDEX_TESTS
        and len(EXPECTED_CASES) == EXPECTED_INDEX_TESTS
        and identities == EXPECTED_CASES
        and all(
            child.tag in {"properties", "system-out", "system-err"}
            for case in cases
            for child in case
        )
        and all(
            case.find(outcome) is None
            for case in cases
            for outcome in ["skipped", "failure", "error"]
        )
    )


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="evidoc-index-tests-") as directory:
        report = Path(directory) / "results.xml"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "backend/tests/indexing",
                "-m",
                "index_integration",
                "--tb=short",
                f"--junitxml={report}",
            ],
            env={
                **os.environ,
                "EVIDOC_RUN_INDEX_TESTS": "1",
                "EVIDOC_RUN_DOCUMENT_TESTS": "1",
                "EVIDOC_RUN_TENANT_TESTS": "1",
            },
            check=False,
        )
        if result.returncode != 0 or not index_results_passed(report):
            print(
                "FAIL: index gate requires every exact reviewed case; "
                "missing, substituted, skipped or failed cases forbidden"
            )
            return 1
    print(f"PASS: {EXPECTED_INDEX_TESTS} exact real index cases; zero skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

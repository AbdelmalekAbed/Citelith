"""Fail closed on exact queue or real-model case identities and every nonpass."""

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree


def passed(report: Path, expected: set[str]) -> bool:
    try:
        root = ElementTree.parse(report).getroot()
        if root.tag != "testsuites" or len(root) != 1 or root[0].tag != "testsuite":
            return False
        suite = root[0]
        if any(
            suite.get(key) != str(value)
            for key, value in {
                "tests": len(expected),
                "errors": 0,
                "failures": 0,
                "skipped": 0,
            }.items()
        ):
            return False
        cases = suite.findall("testcase")
        return (
            len(cases) == len(expected)
            and {f"{case.get('classname')}.{case.get('name')}" for case in cases} == expected
            and all(
                node.tag in {"system-out", "system-err", "properties"}
                for case in cases
                for node in case
            )
            and all(
                node.tag in {"testcase", "system-out", "system-err", "properties"} for node in suite
            )
        )
    except (OSError, ElementTree.ParseError):
        return False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gate", choices=["queue", "model", "retrieval", "retrieval-model"])
    args = parser.parse_args()
    manifest = json.loads(Path(__file__).with_name("embedding_cases.json").read_text())
    cases = manifest[args.gate]
    expected = set(cases)
    if not expected or len(expected) != len(cases):
        return 1
    marker = {
        "queue": "embedding_integration",
        "model": "embedding_model",
        "retrieval": "retrieval_integration",
        "retrieval-model": "retrieval_model",
    }[args.gate]
    with tempfile.TemporaryDirectory(prefix=f"evidoc-embedding-{args.gate}-") as directory:
        report = Path(directory) / "results.xml"
        outcome = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "backend/tests/embedding",
                "-m",
                marker,
                "--tb=short",
                f"--junitxml={report}",
            ],
            env={
                **os.environ,
                "EVIDOC_RUN_EMBEDDING_TESTS": "1",
                "EVIDOC_RUN_DOCUMENT_TESTS": "1",
                "EVIDOC_RUN_TENANT_TESTS": "1",
                "EVIDOC_RUN_REAL_MODEL": "1" if args.gate in {"model", "retrieval-model"} else "0",
            },
            check=False,
        )
        if outcome.returncode or not passed(report, expected):
            print("FAIL: required exact worker gate has incomplete or nonpassing evidence")
            return 1
    print(f"PASS: {len(expected)} exact {args.gate} cases; zero skipped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

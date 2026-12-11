"""Synthetic report tests exercise the gate parser, not PostgreSQL/filesystem isolation."""

import runpy
from collections.abc import Callable
from pathlib import Path
from typing import cast
from xml.etree import ElementTree

import pytest

namespace = runpy.run_path("scripts/check_document_integration.py")
EXPECTED_DOCUMENT_TESTS = cast(int, namespace["EXPECTED_DOCUMENT_TESTS"])
ESSENTIAL_CASES = cast(set[str], namespace["ESSENTIAL_CASES"])
document_results_passed = cast(Callable[[Path], bool], namespace["document_results_passed"])


@pytest.mark.parametrize(
    "outcome", ["pass", "skip", "failure", "error", "missing", "malformed", "essential_missing"]
)
def test_document_gate_rejects_incomplete_or_unsuccessful_runs(
    tmp_path: Path, outcome: str
) -> None:
    report = tmp_path / "results.xml"
    root = ElementTree.Element("testsuites")
    suite = ElementTree.SubElement(root, "testsuite")
    count = EXPECTED_DOCUMENT_TESTS - (1 if outcome == "missing" else 0)
    required = sorted(ESSENTIAL_CASES)
    for i in range(count):
        case = ElementTree.SubElement(
            suite, "testcase", name=required[i] if i < len(required) else f"case{i}"
        )
        if i == 0 and outcome in {"skip", "failure", "error"}:
            ElementTree.SubElement(case, "skipped" if outcome == "skip" else outcome)
    if outcome == "essential_missing":
        suite[0].set("name", "replacement_does_not_prove_the_missing_security_case")
    ElementTree.ElementTree(root).write(report)
    if outcome == "malformed":
        report.write_text("<invalid")
    assert document_results_passed(report) is (outcome == "pass")

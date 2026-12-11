"""Synthetic XML tests for the gate only; no PostgreSQL/filesystem evidence."""

import runpy
from collections.abc import Callable
from pathlib import Path
from typing import cast
from xml.etree import ElementTree as ET

import pytest

namespace = runpy.run_path("scripts/check_index_integration.py")
validate = cast(Callable[[Path], bool], namespace["index_results_passed"])
expected = sorted(cast(frozenset[str], namespace["EXPECTED_CASES"]))


@pytest.mark.parametrize(
    "outcome",
    ["pass", "missing", "duplicate", "substituted", "skipped", "failure", "error", "malformed"],
)
def test_exact_index_gate_fails_closed(tmp_path: Path, outcome: str) -> None:
    report = tmp_path / "report.xml"
    root = ET.Element("testsuites")
    suite = ET.SubElement(root, "testsuite")
    assert not validate(report)
    for identity in expected[:-1] if outcome == "missing" else expected:
        classname, _, name = identity.rpartition(".")
        case = ET.SubElement(suite, "testcase", classname=classname, name=name)
        if len(suite) == 1:
            if outcome == "substituted":
                case.set("name", "equal_count_does_not_prove_missing_case")
            if outcome in ["skipped", "failure", "error"]:
                ET.SubElement(case, outcome)
    ET.ElementTree(root).write(report)
    if outcome == "duplicate":
        suite[-1].attrib = suite[0].attrib.copy()
        ET.ElementTree(root).write(report)
    if outcome == "malformed":
        root.tag = "unexpected"
        ET.ElementTree(root).write(report)
        assert not validate(report)
        root.tag = "testsuites"
        suite.set("tests", "invalid")
        ET.ElementTree(root).write(report)
        assert not validate(report)
        suite.attrib.clear()
        ET.SubElement(suite[0], "unknown_outcome")
        ET.ElementTree(root).write(report)
        assert not validate(report)
        report.write_text("<broken")
    assert validate(report) is (outcome == "pass")

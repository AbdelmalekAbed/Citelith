"""The CI gate rejects missing, skipped and unsuccessful database cases."""

import runpy
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest

database_results_passed = cast(
    Callable[[Path], bool],
    runpy.run_path("scripts/check_integration.py")["database_results_passed"],
)


@pytest.mark.parametrize(
    ("count", "outcome", "expected"),
    [
        (9, "", True),
        (8, "", False),
        (9, "<skipped/>", False),
        (9, "<error/>", False),
        (9, "<failure/>", False),
    ],
)
def test_database_gate_requires_all_passes(
    tmp_path: Path, count: int, outcome: str, expected: bool
) -> None:
    report = tmp_path / "results.xml"
    report.write_text(
        "<testsuites><testsuite>"
        + "<testcase/>" * (count - 1)
        + f"<testcase>{outcome}</testcase></testsuite></testsuites>"
    )
    assert database_results_passed(report) is expected


def test_database_gate_rejects_missing_and_malformed_report(tmp_path: Path) -> None:
    report = tmp_path / "results.xml"
    assert not database_results_passed(report)
    report.write_text("not XML")
    assert not database_results_passed(report)

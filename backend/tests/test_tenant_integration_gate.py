"""Fail-closed CI report validation unit tests; not PostgreSQL evidence."""

import runpy
from collections.abc import Callable
from pathlib import Path
from typing import cast

import pytest

namespace = runpy.run_path("scripts/check_tenant_integration.py")
validate = cast(Callable[[Path], bool], namespace["tenant_results_passed"])
expected_count = cast(int, namespace["EXPECTED_TENANT_TESTS"])


@pytest.mark.parametrize(
    "delta,outcome,passed",
    [
        (0, "", True),
        (-1, "", False),
        (0, "<skipped/>", False),
        (0, "<failure/>", False),
        (0, "<error/>", False),
    ],
)
def test_tenant_ci_gate_requires_every_case(
    tmp_path: Path, delta: int, outcome: str, passed: bool
) -> None:
    report = tmp_path / "report.xml"
    report.write_text(
        "<testsuites><testsuite>"
        + "<testcase/>" * (expected_count + delta - 1)
        + f"<testcase>{outcome}</testcase></testsuite></testsuites>"
    )
    assert validate(report) is passed


def test_tenant_ci_gate_rejects_missing_or_malformed_report(tmp_path: Path) -> None:
    report = tmp_path / "report.xml"
    assert not validate(report)
    report.write_text("invalid XML")
    assert not validate(report)

"""Saved manual probes cannot supply arbitrary SQL identifiers for cleanup."""

import json
import runpy
from pathlib import Path
from types import FunctionType
from typing import cast

import pytest


@pytest.mark.parametrize(
    ("schema", "marker", "started", "valid"),
    [
        ("evidoc_p11_probe_012345abcdef", "a" * 32, "2026-11-13T12:00:00+00:00", True),
        ("evidoc", "a" * 32, "2026-11-13T12:00:00+00:00", False),
        ("evidoc_p11_probe_012345abcdef;DROP SCHEMA evidoc", "a" * 32, "x", False),
        ("evidoc_p11_probe_012345abcdef", "invalid", "x", False),
        ("evidoc_p11_probe_012345abcdef", "a" * 32, "", False),
    ],
)
def test_saved_probe_restricts_cleanup_identifiers(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    schema: str,
    marker: str,
    started: str,
    valid: bool,
) -> None:
    read_probe = cast(FunctionType, runpy.run_path("scripts/check_recovery.py")["read_probe"])
    path = tmp_path / "probe.json"
    path.write_text(json.dumps({"schema": schema, "marker": marker, "started": started}))
    monkeypatch.setitem(read_probe.__globals__, "STATE", path)
    if valid:
        assert read_probe() == (schema, marker, started)
    else:
        with pytest.raises(SystemExit, match="invalid persistence probe state"):
            read_probe()

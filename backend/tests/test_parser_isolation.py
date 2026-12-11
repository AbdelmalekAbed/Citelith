import json
import os
import subprocess
from pathlib import Path
from time import monotonic
from typing import Any

import pytest
from evidoc.parsing.limits import ParseFailure
from evidoc.parsing.runner import run_child


def test_kernel_isolation_denies_file_network_and_descendants(tmp_path: Path) -> None:
    unrelated = tmp_path / "other-private-document"
    unrelated.write_bytes(b"fictional unrelated content")
    assert json.loads(run_child("probe-access", os.fsencode(unrelated))) == {
        "denied": [True, True, True],
        "environment_empty": True,
    }
    assert unrelated.read_bytes() == b"fictional unrelated content"


@pytest.mark.parametrize(
    ("mode", "wall", "code"),
    [
        ("probe-spin", 0.35, "parser_deadline"),
        ("probe-spin", 5.0, "parser_failed"),
        ("probe-output", 5.0, "resource_limit"),
        ("probe-exit", 5.0, "parser_failed"),
    ],
)
def test_child_failure_is_bounded(mode: str, wall: float, code: str) -> None:
    start = monotonic()
    with pytest.raises(ParseFailure, match=code):
        run_child(mode, b"", wall=wall)
    assert monotonic() - start < wall + 1


def test_child_memory_limits_and_cancellation(monkeypatch: pytest.MonkeyPatch) -> None:
    assert json.loads(run_child("probe-memory", b"")) == {"limited": True}
    launched: list[int] = []
    popen = subprocess.Popen

    def record(*args: Any, **kwargs: Any) -> subprocess.Popen[bytes]:
        child = popen(*args, **kwargs)
        launched.append(child.pid)
        return child

    monkeypatch.setattr(subprocess, "Popen", record)
    start = monotonic()

    def cancelled() -> None:
        if monotonic() - start > 0.35:
            raise InterruptedError

    with pytest.raises(InterruptedError):
        run_child("probe-spin", b"", cancelled)
    assert len(launched) == 1
    with pytest.raises(ChildProcessError):
        os.waitpid(launched[0], os.WNOHANG)

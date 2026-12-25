"""The active writer requires the reviewed runtime and a matching child."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from evidoc.parsing import contract, samples


def test_installed_writer() -> None:
    assert contract.writer_compatible()


@pytest.mark.parametrize(
    "key", ["implementation", "python", "pypdf", "distribution", "expat", "sha256", "md5"]
)
def test_runtime_drift(monkeypatch: pytest.MonkeyPatch, key: str) -> None:
    facts = contract.runtime_facts()
    facts[key] = "unknown"
    monkeypatch.setattr(contract, "runtime_facts", lambda: facts)
    assert not contract.writer_compatible()


def test_unverified_mapping(monkeypatch: pytest.MonkeyPatch) -> None:
    def missing() -> str:
        raise OSError

    monkeypatch.setattr(contract, "_loaded_expat", missing)
    assert not contract.writer_compatible()


def _report(monkeypatch: pytest.MonkeyPatch, flag: str, answer: str) -> None:
    # Mock one dpkg-query answer. The library, child and samples stay real.
    query = contract._package_query
    monkeypatch.setattr(
        contract, "_package_query", lambda *args: answer if args[0] == flag else query(*args)
    )


@pytest.mark.parametrize("revision", ["0.6", "0.7", "0.10", "0.123"])
def test_security_updates_are_accepted(monkeypatch: pytest.MonkeyPatch, revision: str) -> None:
    _report(monkeypatch, "-W", f"install ok installed 2.7.4-1ubuntu{revision}")
    assert contract.writer_compatible()


@pytest.mark.parametrize(
    "status",
    [
        "install ok installed 2.7.4-1ubuntu0.5",  # Before the CVE-2026-154165 fix.
        "install ok installed 2.7.4-1",
        "install ok installed 2.7.4-1ubuntu0.6+local1",
        "install ok installed 2.7.4-1ubuntu1.6",
        "install ok installed 2.7.5-1ubuntu0.6",
        "install ok half-configured 2.7.4-1ubuntu0.6",
        "",
    ],
)
def test_other_vendor_revisions_are_refused(monkeypatch: pytest.MonkeyPatch, status: str) -> None:
    _report(monkeypatch, "-W", status)
    assert not contract.writer_compatible()


@pytest.mark.parametrize(
    ("flag", "answer"),
    [
        ("-S", "other:amd64: /usr/lib/x86_64-linux-gnu/libexpat.so.1.11.2"),
        ("--control-show", ""),
        ("--control-show", f"{'0' * 32}  usr/lib/x86_64-linux-gnu/libexpat.so.1.11.2"),
    ],
)
def test_package_mismatch_is_refused(
    monkeypatch: pytest.MonkeyPatch, flag: str, answer: str
) -> None:
    _report(monkeypatch, flag, answer)
    assert not contract.writer_compatible()


def test_altered_library_file_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    altered = contract.EXPAT_LIBRARY.read_bytes() + b"\0"
    monkeypatch.setattr(contract, "_loaded_expat", lambda: altered)
    # Even a child reporting the same altered file must not pass.
    monkeypatch.setattr(contract, "_child_matches", lambda facts: True)
    assert not contract.writer_compatible()


def test_library_loaded_from_elsewhere_is_refused(tmp_path: Path) -> None:
    # A real interpreter loading a working but altered copy. Nothing is mocked.
    (tmp_path / "libexpat.so.1").write_bytes(contract.EXPAT_LIBRARY.read_bytes() + b"\0")
    code = (
        "from evidoc.parsing import contract; from pathlib import Path; "
        "print(str(Path('/proc/self/maps').read_text().count('/libexpat.so.1\\n') > 0), "
        "contract.writer_compatible())"
    )
    result = subprocess.run(
        [sys.executable, "-B", "-c", code],
        env={**os.environ, "LD_LIBRARY_PATH": str(tmp_path)},
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    assert result.stdout.split() == ["True", "False"]


@pytest.mark.parametrize("name", ["pdf", "pdf-to-unicode", "docx", "docx-dtd"])
def test_changed_parser_behaviour_is_refused(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    changed = {**samples.EXPECTED, name: {"parts": [["page", 1, "Different"]]}}
    monkeypatch.setattr(contract, "EXPECTED", changed)
    assert not contract.writer_compatible()


@pytest.mark.parametrize("preloaded", [True, False])
def test_samples_detect_the_charmap_regression(preloaded: bool) -> None:
    # Real isolated children. The second one skips the preload that fixed the regression.
    code = (
        "import codecs, sys, types; from evidoc.parsing import child; "
        "lookup = codecs.lookup; "
        "child.codecs = types.SimpleNamespace("
        "lookup=lambda name: None if name in sys.argv[2:] else lookup(name)); "
        "sys.exit(child.main())"
    )
    result = subprocess.run(
        [sys.executable, "-IB", "-c", code, "probe-writer", *([] if preloaded else ["charmap"])],
        cwd="/",
        env={},
        input=b"/dev/null",
        capture_output=True,
        check=True,
        timeout=10,
    )
    observed = json.loads(result.stdout)["samples"]
    changed = {name for name, value in samples.EXPECTED.items() if observed[name] != value}
    assert changed == (set() if preloaded else {"pdf-to-unicode"})


def test_different_child() -> None:
    assert not contract._child_matches({**contract.runtime_facts(), "python": "3.13.9"})


def test_child_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def timeout(facts: dict[str, str]) -> bool:
        raise subprocess.TimeoutExpired("probe", 5)

    monkeypatch.setattr(contract, "_child_matches", timeout)
    assert not contract.writer_compatible()

"""The active writer requires the reviewed runtime and a matching child."""

import subprocess

import pytest
from evidoc.parsing import contract


def test_installed_writer() -> None:
    assert contract.writer_compatible()


@pytest.mark.parametrize(
    "key", ["implementation", "python", "pypdf", "distribution", "expat", "sha256"]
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


def test_vendor_revision(monkeypatch: pytest.MonkeyPatch) -> None:
    query = contract._package_query
    monkeypatch.setattr(
        contract,
        "_package_query",
        lambda *args: query(*args) if args[0] == "-S" else "install ok installed 2.7.4-1ubuntu0.4",
    )
    assert not contract.writer_compatible()


def test_different_child() -> None:
    assert not contract._child_matches({**contract.runtime_facts(), "python": "3.13.9"})


def test_child_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    def timeout(facts: dict[str, str]) -> bool:
        raise subprocess.TimeoutExpired("probe", 5)

    monkeypatch.setattr(contract, "_child_matches", timeout)
    assert not contract.writer_compatible()

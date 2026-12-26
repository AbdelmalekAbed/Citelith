"""Local verified release check. Run from the checkout root with --disposable."""

import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from xml.etree import ElementTree

from auth_test_database import STATE, recorded_database

PYTHON = sys.executable
HELPER = "scripts/auth_test_database.py"
IDENTITY = Path(".cache/p1.2b/browser-identity.json")
STORAGE = Path(".cache/p2.1/browser-storage")
GROUPS = ["DB", "AUTH", "TENANT", "DOCUMENT", "EXTRACTION", "BINARY", "INDEX", "EMBEDDING"]


def run(*args: str, database: str | None = None, **flags: str) -> None:
    env = os.environ.copy()
    if database is not None:
        if recorded_database() != database:
            raise RuntimeError("Fixture changed")
        env.update(
            EVIDOC_DB_NAME=database, EVIDOC_ENVIRONMENT="test", EVIDOC_FOUNDATION_USE_FIXTURE="1"
        )
    env.update(flags)
    print("+", shlex.join(args), flush=True)
    start = time.monotonic()
    process = subprocess.run(args, env=env, check=False)
    print(f"exit {process.returncode} in {time.monotonic() - start:.2f}s", flush=True)
    process.check_returncode()


@contextmanager
def fixture() -> Iterator[str]:
    if any(os.path.lexists(path) for path in (STATE, IDENTITY, STORAGE)):
        raise RuntimeError("Existing fixture state requires separate review")
    run(PYTHON, HELPER, "create")
    database = recorded_database()
    try:
        yield database
    finally:
        if database != recorded_database():
            raise RuntimeError("Refusing cleanup after fixture change")
        run(PYTHON, "scripts/cleanup_document_browser.py", database=database)
        run(PYTHON, HELPER, "drop")
        if any(os.path.lexists(path) for path in (STATE, IDENTITY, STORAGE)):
            raise RuntimeError("Incomplete fixture cleanup")


def backend(report: Path, database: str | None = None) -> None:
    # Settings tests exercise local defaults. Only integration cases get DB overrides.
    flags: dict[str, str] = {}
    marker = "not integration"
    expected = 309
    if database is not None:
        flags = {f"EVIDOC_RUN_{group}_TESTS": "1" for group in GROUPS}
        flags["EVIDOC_RUN_REAL_MODEL"] = "1"
        marker = "integration"
        expected = 445
    run(
        PYTHON,
        "-m",
        "pytest",
        "-q",
        "-m",
        marker,
        "--tb=short",
        f"--junitxml={report}",
        database=database,
        **flags,
    )
    cases = ElementTree.parse(report).findall(".//testcase")
    identities = {(case.attrib["classname"], case.attrib["name"]) for case in cases}
    if (
        len(cases) != expected
        or len(identities) != expected
        or any(
            case.find(tag) is not None for case in cases for tag in ("skipped", "failure", "error")
        )
    ):
        raise RuntimeError(f"Incomplete backend coverage for {marker}")
    if database is not None and (
        sum(name.endswith(".test_profile_compatibility") for name, _ in identities) != 23
        or sum(name.endswith(".test_lexical_coverage") for name, _ in identities) != 17
    ):
        raise RuntimeError("Incomplete profile or lexical coverage")
    print(f"PASS {expected} backend cases ({marker})")


def frontend(report: Path) -> None:
    run("npm", "--prefix", "frontend", "test", "--", "--reporter=json", f"--outputFile={report}")
    results = json.loads(report.read_text())
    identities = {
        (suite["name"], test["fullName"])
        for suite in results["testResults"]
        for test in suite["assertionResults"]
    }
    if (
        len(identities) != 263
        or not results["success"]
        or results["numTotalTests"] != 263
        or results["numPassedTests"] != 263
    ):
        raise RuntimeError("Frontend requires all 263 cases")
    print("PASS 263 frontend cases")
    run("npm", "--prefix", "frontend", "run", "build")


def catalogs(database: str) -> None:
    run(PYTHON, "-m", "alembic", "current", database=database)
    for group in ("index", "embedding"):
        run(PYTHON, f"scripts/check_{group}_database.py", database=database)


def gates(database: str) -> None:
    catalogs(database)
    run(
        PYTHON,
        "-m",
        "evidoc.embeddings.worker",
        "--verify-model",
        "--python",
        ".cache/p2.3b/runtime/bin/python",
        "--model-dir",
        ".cache/p2.3b/models/e5-small",
        database=database,
    )
    for prefix in ("", "auth_", "tenant_", "document_", "extraction_", "binary_", "index_"):
        run(PYTHON, f"scripts/check_{prefix}integration.py", database=database)
    for mode in ("queue", "model", "retrieval", "retrieval-model"):
        run(PYTHON, "scripts/check_embedding_integration.py", mode, database=database)
    catalogs(database)


def browser(database: str) -> None:
    for script in ("prepare_browser_identity", "prepare_workspace_browser"):
        run(PYTHON, f"scripts/{script}.py", database=database)
    run(
        "npm",
        "--prefix",
        "frontend",
        "run",
        "test:browser",
        database=database,
        PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD="1",
    )


def preflight() -> None:
    environment = Path(os.environ.get("UV_PROJECT_ENVIRONMENT", ""))
    if (
        not __debug__
        or not environment.is_absolute()
        or Path(PYTHON).parent.parent != environment
        or Path.cwd() != Path(__file__).resolve().parents[1]
        or any(
            k.upper().startswith(("EVIDOC_", "PGSERVICE", "PGDATABASE", "PYTEST_"))
            for k in os.environ
        )
    ):
        raise RuntimeError("Activate the verified environment in a clean checkout shell")
    os.umask(0o077)
    run(PYTHON, "-IB", "scripts/check_parser_runtime.py")
    run("uv", "lock", "--check", "--offline")
    run("uv", "sync", "--check", "--locked", "--offline")
    run("uv", "pip", "check", "--python", PYTHON)
    run("node", "--version")
    run("google-chrome", "--version")
    run(PYTHON, "-m", "ruff", "check", ".")
    run(PYTHON, "-m", "ruff", "format", "--check", ".")
    run(PYTHON, "-m", "mypy")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--disposable", action="store_true", required=True)
    parser.parse_args()
    preflight()
    with tempfile.TemporaryDirectory() as directory:
        frontend(Path(directory) / "frontend.json")
        backend(Path(directory) / "units.xml")
        with fixture() as database:
            backend(Path(directory) / "integration.xml", database)
    with fixture() as database:
        gates(database)
    with fixture() as database:
        browser(database)
    print("PASS local release checks including cleanup")


if __name__ == "__main__":
    main()

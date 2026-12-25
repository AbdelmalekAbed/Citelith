"""Verify the installed writer, isolation and supported binary provenance."""

import json
import sys
from pathlib import Path

from evidoc.parsing import contract

EXPECTED = {
    "pdf": (
        "2c89da8ee92a795a218c7acaf891046c70b4b9c0fa713b6b466a32ff6fcb0efa",
        "41b83a4b9d03b8a36de1af14e6b6bc35bfb6c5593da9c291e08909a4ee8197c6",
    ),
    "docx": (
        "58a7e52d2275c159bcf65b1a86d6bd346c8008dcab8ab530afcf767365ffbe2b",
        "149f0440146fef610dabd12e9c21e53fe3c52b3781a61f062ab1cb6261531514",
    ),
}


def main() -> None:
    if not contract.writer_compatible():
        raise SystemExit(
            "Cannot verify parser runtime, vendor package or isolated child. "
            "Install the latest Ubuntu updates, then run this check again."
        )
    if (
        contract.PROFILE_VERSION != "1.0.0"
        or {k: v[1] for k, v in EXPECTED.items()} != contract.PROFILE_HASHES
        or {k: v[0] for k, v in EXPECTED.items()} != contract.LEGACY_HASHES
        or {k: set(v) for k, v in EXPECTED.items()} != contract.READ_HASHES
    ):
        raise SystemExit("Unexpected binary profile identities")
    fixture = Path(__file__).resolve().parents[1] / "backend/tests/fixtures/p51/charmap.pdf"
    parsed = contract.parse("pdf", fixture.read_bytes(), lambda: None)
    if parsed.text != "Café" or parsed.locations != [
        {"kind": "page", "page": 1, "start": 0, "end": 4}
    ]:
        raise SystemExit("Unexpected isolated parser result")
    print(
        json.dumps(
            {
                "executable": sys.executable,
                "parent_and_child": contract.runtime_facts(),
                "package": contract.EXPAT_PACKAGE,
                "version": contract._package_query("-W", "-f=${Version}", contract.EXPAT_PACKAGE),
                "isolated_parse": "passed",
                "legacy_read": dict(contract.LEGACY_HASHES),
                "current_read_write": dict(contract.PROFILE_HASHES),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()

"""Remove only generated blobs from the recorded browser-fixture storage; never main storage."""

import json
import os
from pathlib import Path

from evidoc.storage.local import PrivateStorage

ROOT = Path(".cache/p2.1/browser-storage")


def main() -> None:
    state = json.loads(Path(".cache/p1.2a/test-database.json").read_text())
    name = state["database"]
    if not isinstance(name, str) or not name.startswith("evidoc_test_"):
        raise ValueError("Refusing non-fixture storage cleanup")
    if not ROOT.exists():
        print("PASS: no browser fixture storage exists")
        return
    storage = PrivateStorage(ROOT, 2097152, 67108864, name)
    count = 0
    try:
        with storage.locked():
            for area in ("staging", "objects"):
                from uuid import UUID

                for key in storage.names(area):
                    storage.remove(area, UUID(hex=key))
                    count += 1
            for area in ("staging", "objects"):
                os.rmdir(area, dir_fd=storage.root)
            # Exactly these validated private control files, never a recursive directory removal.
            os.unlink(".database", dir_fd=storage.root)
            os.unlink(".lock", dir_fd=storage.root)
    finally:
        storage.close()
    ROOT.rmdir()
    print(f"PASS: {count} generated browser-fixture blobs removed; main storage untouched")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FAIL: guarded fixture storage cleanup; type=" + type(error).__name__)
        raise SystemExit(1) from None

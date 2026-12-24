"""Local source/staged checks; credential values and private identity are never printed."""

import json
import os
import re
import stat
import subprocess
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def git(*args: str) -> bytes:
    return subprocess.check_output(["git", *args], cwd=ROOT)


def main() -> None:
    # A clean clone has no local credentials yet; the pattern checks still apply.
    secret_dir = ROOT / ".secrets"
    secret_files = sorted(secret_dir.iterdir()) if secret_dir.is_dir() else []
    values = [p.read_text().strip() for p in secret_files if p.is_file()]
    browser_state = ROOT / ".cache/p1.2b/browser-identity.json"
    if browser_state.exists():
        fixture: object = json.loads(browser_state.read_text())
        if not isinstance(fixture, dict) or not isinstance(fixture.get("password"), str):
            raise SystemExit("FAIL: invalid private browser credential state")
        values.append(fixture["password"])
        secondary = fixture.get("secondary")
        if secondary is not None:
            if not isinstance(secondary, dict) or not isinstance(secondary.get("password"), str):
                raise SystemExit("FAIL: invalid private secondary browser credential")
            values.append(secondary["password"])
        if (
            browser_state.stat().st_uid != os.getuid()
            or stat.S_IMODE(browser_state.stat().st_mode) & 0o077
        ):
            raise SystemExit("FAIL: browser credential is not owner-private")
    # The copyright holder is public by choice; any other local identity is private.
    holder = re.search(r"^Copyright \(c\) \d{4} (.+)$", (ROOT / "LICENSE").read_text(), re.M)
    public_name = holder[1].strip() if holder else None
    for key in ("user.name", "user.email"):
        result = subprocess.run(
            ["git", "config", "--get", key], cwd=ROOT, capture_output=True, text=True, check=False
        )
        identity = result.stdout.strip()
        if identity and identity != public_name:
            values.append(identity)
    names = set(git("ls-files", "-z").decode().split("\0"))
    names.update(git("ls-files", "--others", "--exclude-standard", "-z").decode().split("\0"))
    names.discard("")
    staged = set(
        git("diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z").decode().split("\0")
    )
    for name in sorted(names):
        path = ROOT / name
        if any(
            part
            in {".storage", ".secrets", ".cache", ".venv", "node_modules", "dist", "__pycache__"}
            for part in path.relative_to(ROOT).parts
        ):
            raise SystemExit("FAIL: private/generated file is tracked")
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            raise SystemExit("FAIL: private environment file is tracked")
        contents = [path.read_bytes()] if path.is_file() else []
        if name in staged:
            contents.append(git("show", ":" + name))
        if path.suffix.lower() == ".docx":
            for raw in tuple(contents):
                expanded = 0
                with ZipFile(BytesIO(raw)) as archive:
                    if len(archive.infolist()) > 128:
                        raise SystemExit("FAIL: oversized source fixture archive")
                    for member in archive.infolist():
                        with archive.open(member) as handle:
                            payload = handle.read(4 * 1024 * 1024 + 1)
                        expanded += len(payload)
                        if len(payload) > 4 * 1024 * 1024 or expanded > 8 * 1024 * 1024:
                            raise SystemExit("FAIL: oversized source fixture expansion")
                        contents.append(payload)
        for content in contents:
            if any(value and value.encode() in content for value in values):
                raise SystemExit("FAIL: sensitive value detected; content withheld")
            if re.search(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----", content):
                raise SystemExit("FAIL: private key detected")
            if re.search(rb"(?:postgres(?:ql)?(?:\+\w+)?|https?)://[^\s/:]+:[^\s/@]+@", content):
                raise SystemExit("FAIL: credential-bearing URL detected")
    for path in [ROOT / ".env", secret_dir, *secret_files]:
        if not path.exists():
            continue
        if path.stat().st_uid != os.getuid() or stat.S_IMODE(path.stat().st_mode) & 0o077:
            raise SystemExit("FAIL: local secret permissions are not private")
    print(
        f"PASS: {len(names)} source candidates; {len(staged - {''})} staged blobs; "
        f"{len(secret_files)} local secrets compared; identity and key/URL scan"
    )


if __name__ == "__main__":
    main()

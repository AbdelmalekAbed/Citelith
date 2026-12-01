"""Explicit local auth configuration; never prints/overwrites a credential."""

import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    os.umask(0o077)
    directory = ROOT / ".secrets"
    directory.mkdir(mode=0o700, exist_ok=True)
    secret = directory / "identity_password"
    if not secret.exists():
        with secret.open("x") as handle:
            handle.write(secrets.token_urlsafe(48) + "\n")
    if len(secret.read_text().strip()) < 32:
        raise SystemExit("Existing identity credential invalid; no value overwritten")
    env = ROOT / ".env"
    if not env.exists():
        raise SystemExit("Run init_local.py first; existing configuration was not overwritten")
    content = env.read_text()
    extra = ""
    for key, value in (
        ("EVIDOC_AUTH_ORIGIN", "http://127.0.0.1:5173"),
        ("EVIDOC_AUTH_ALLOW_HTTP_LOOPBACK", "true"),
    ):
        if not any(line.startswith(key + "=") for line in content.splitlines()):
            extra += key + "=" + value + "\n"
    if extra:
        with env.open("a") as handle:
            handle.write(("\n" if content and not content.endswith("\n") else "") + extra)
    print("PASS: private identity credential/local auth settings initialized; no account created")


if __name__ == "__main__":
    main()

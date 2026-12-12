"""Generate ignored local credentials without displaying or overwriting them."""

import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    os.umask(0o077)
    secret_dir = ROOT / ".secrets"
    secret_dir.mkdir(mode=0o700, exist_ok=True)
    for name in (
        "postgres_password",
        "migrator_password",
        "runtime_password",
        "embedding_query_key",
    ):
        path = secret_dir / name
        if not path.exists():
            with path.open("x") as handle:
                handle.write(secrets.token_hex(32) + "\n")
        if len(path.read_text().strip()) < 32:
            raise SystemExit("Existing credential is invalid; no credential was overwritten")
    env = ROOT / ".env"
    if not env.exists():
        template = (ROOT / ".env.example").read_text()
        template = template.replace(
            "REPLACE_WITH_GENERATED_LOCAL_SECRET",
            (secret_dir / "runtime_password").read_text().strip(),
        )
        with env.open("x") as handle:
            handle.write(template)
    print("Local configuration initialized; credentials were not printed or overwritten.")


if __name__ == "__main__":
    main()

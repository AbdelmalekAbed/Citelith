"""Explicitly fetch and verify only the two pinned public model files."""

import argparse
import hashlib
import os
import tempfile
from pathlib import Path
from urllib.request import urlopen

from evidoc.embeddings.profile import ARTIFACTS, REVISION


def provision(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True, mode=0o700)
    for filename, (size, digest) in ARTIFACTS.items():
        target = root / filename
        if not target.exists():
            temporary = None
            try:
                with tempfile.NamedTemporaryFile(dir=root, delete=False) as out:
                    temporary = Path(out.name)
                    uri = (
                        f"https://huggingface.co/intfloat/multilingual-e5-small/resolve/{REVISION}"
                    )
                    with urlopen(f"{uri}/onnx/{filename}", timeout=30) as source:
                        remaining = size + 1
                        while remaining:
                            block = source.read(min(remaining, 1024 * 1024))
                            if not block:
                                break
                            out.write(block)
                            remaining -= len(block)
                verify(temporary, size, digest)
                os.link(temporary, target)
            finally:
                if temporary is not None:
                    temporary.unlink()
        verify(target, size, digest)
    print("PASS: both pinned public artifacts verified")


def verify(path: Path, length: int, digest: str) -> None:
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as handle:
        if os.fstat(handle.fileno()).st_size != length or (
            hashlib.file_digest(handle, "sha256").hexdigest() != digest
        ):
            raise ValueError("Artifact checksum mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    try:
        provision(parser.parse_args().directory)
    except Exception as error:
        print("FAIL: explicit artifact provisioning; type=" + type(error).__name__)
        raise SystemExit(1) from None

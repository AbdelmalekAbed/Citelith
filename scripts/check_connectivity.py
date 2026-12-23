"""Exercise real HTTP readiness directly and through Vite's same-origin proxy."""

import json
import time
import urllib.error
import urllib.request


def wait_ready(url: str) -> None:
    for _ in range(20):
        try:
            with urllib.request.urlopen(url, timeout=4) as response:
                if json.load(response) == {"status": "ready"}:
                    return
        except (OSError, ValueError):
            pass
        time.sleep(1)
    raise SystemExit("FAIL: live service readiness/proxy connectivity unavailable")


wait_ready("http://127.0.0.1:8000/api/v1/health/ready")
wait_ready("http://127.0.0.1:5173/api/v1/health/ready")
with urllib.request.urlopen("http://127.0.0.1:5173/", timeout=4) as page:
    assert "<title>Citelith</title>" in page.read().decode()
print("PASS: real backend readiness, frontend shell and Vite API proxy")

"""Small local diagnostics, never a production throughput or resource guarantee."""

import json
import resource
from pathlib import Path
from statistics import median, quantiles
from time import perf_counter
from uuid import UUID

import anyio
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from httpx2 import ASGITransport, AsyncClient

from evidoc_auth_spike.app import Profile, create_app
from evidoc_auth_spike.config import load_fixture
from evidoc_auth_spike.models import User
from evidoc_auth_spike.security import PASSWORD_HELPER, Resources, fresh_token


def summary(values: list[float]) -> dict[str, float | int]:
    return {
        "n": len(values),
        "minimum_ms": round(min(values) * 1000, 3),
        "median_ms": round(median(values) * 1000, 3),
        "estimated_p95_ms": round(quantiles(values, n=100, method="inclusive")[94] * 1000, 3),
        "maximum_ms": round(max(values) * 1000, 3),
    }


def passwords() -> dict[str, object]:
    baseline = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    password = fresh_token()
    stored = PASSWORD_HELPER.hash(password)  # one native warmup
    hash_times: list[float] = []
    verify_times: list[float] = []
    for _ in range(7):
        start = perf_counter()
        stored = PASSWORD_HELPER.hash(password)
        hash_times.append(perf_counter() - start)
        start = perf_counter()
        valid = PASSWORD_HELPER.verify_and_update(password, stored)[0]
        verify_times.append(perf_counter() - start)
        assert valid
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {
        "algorithm": "Argon2id, m=65536 KiB, t=3, p=1; one warmup; seven samples each",
        "hash": summary(hash_times),
        "verify": summary(verify_times),
        "baseline_process_peak_mib": round(baseline / 1024, 3),
        "password_phase_peak_mib": round(peak / 1024, 3),
        "observed_peak_increase_mib": round((peak - baseline) / 1024, 3),
    }


async def logins() -> dict[str, object]:
    resources = Resources(load_fixture())
    app = create_app(resources)
    password = fresh_token()
    stored = await anyio.to_thread.run_sync(PASSWORD_HELPER.hash, password)
    samples: list[float] = []
    lag: list[float] = []
    worker_counts: list[int] = []
    done = anyio.Event()
    uid: UUID | None = None

    async def one() -> None:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url=Profile().origin
        ) as client:
            csrf = (await client.get("/spike/auth/csrf")).json()["csrf_token"]
            start = perf_counter()
            result = await client.post(
                "/spike/auth/login",
                data={
                    "username": "measure@example.com",
                    "password": password,
                },
                headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
            )
            elapsed = perf_counter() - start
            assert result.status_code == 204
            assert (await client.get("/spike/auth/me")).status_code == 200
            samples.append(elapsed)

    async def monitor() -> None:
        while not done.is_set():
            expected = perf_counter() + 0.005
            await anyio.sleep(0.005)
            lag.append(max(0.0, perf_counter() - expected))
            worker_counts.append(resources.limiter.borrowed_tokens)

    async with app.router.lifespan_context(app):
        try:
            async with resources.sessions() as db:
                user = await SQLAlchemyUserDatabase[User, UUID](db, User).create(
                    {
                        "email": "measure@example.com",
                        "hashed_password": stored,
                        "is_active": True,
                        "is_verified": True,
                    }
                )
                uid = user.id
            async with anyio.create_task_group() as observing:
                observing.start_soon(monitor)
                async with anyio.create_task_group() as requests:
                    for _ in range(8):
                        requests.start_soon(one)
                done.set()
            assert resources.checked_out() == (0, 0)
        finally:
            if uid is not None:
                async with resources.sessions() as db:
                    adapter = SQLAlchemyUserDatabase[User, UUID](db, User)
                    found = await adapter.get(uid)
                    if found is not None:
                        await adapter.delete(found)
    return {
        "conditions": (
            "8 concurrent ASGI requests, real PostgreSQL, "
            "pools identity=2/business=1, password workers=2"
        ),
        "login_post": summary(samples),
        "loop_lag_5ms_sampler": summary(lag),
        "maximum_password_workers_observed": max(worker_counts),
        "whole_process_peak_mib": round(
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 3
        ),
        "measurement_limit": (
            "small single-machine samples; ASGI in process, no browser/TLS/network latency; "
            "RSS is Linux process high-water mark including imports/pools/native allocations"
        ),
    }


def main() -> None:
    result = {"passwords": passwords(), "concurrent_logins": anyio.run(logins)}
    Path(".cache/p1a2/measurements.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

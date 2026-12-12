"""Explicit local worker CLI with one connection and one reusable inference child."""

import argparse
import base64
import hashlib
import json
import math
import os
import re
import resource
import signal
import stat
import struct
import threading
from contextlib import suppress
from pathlib import Path
from subprocess import SubprocessError
from time import monotonic
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from evidoc.embeddings.inference import Inference, ModelError
from evidoc.embeddings.profile import DIMENSION, IPC_CHUNKS, JOB_SECONDS, MAX_VECTORS, MAX_WINDOWS
from evidoc.embeddings.query_ipc import QueryServer, serving

WorkerConnection = psycopg.Connection[tuple[Any, ...]]


class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="EVIDOC_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )
    db_host: str = "127.0.0.1"
    db_port: int = Field(default=55432, ge=1, le=65535)
    db_name: str = "evidoc"
    environment: str = "local"

    def connect(self) -> WorkerConnection:
        if self.db_host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError("Only local configured databases are supported")
        if self.environment == "test":
            fixture = json.loads(Path(".cache/p1.2a/test-database.json").read_text())
            if not re.fullmatch(r"evidoc_test_[0-9a-f]{12}", self.db_name) or (
                fixture.get("database") != self.db_name
            ):
                raise ValueError("Worker fixture does not match the recorded database")
        elif self.environment != "local" or self.db_name != "evidoc":
            raise ValueError("Only local configured databases are supported")
        path = Path(".secrets/embedding_worker_password")
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)) as f:
            info = os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise ValueError("Worker credential must be private")
            password = f.read(257).strip()
        if not 32 <= len(password) <= 256:
            raise ValueError("Invalid worker credential")
        return psycopg.connect(
            host=self.db_host,
            port=self.db_port,
            dbname=self.db_name,
            user="evidoc_worker",
            password=password,
            autocommit=True,
            connect_timeout=4,
            options="-c statement_timeout=20000 -c lock_timeout=3000",
        )


class StopWork(Exception):
    pass


def checked_vectors(
    source: list[tuple[Any, ...]], response: dict[str, Any]
) -> list[dict[str, object]]:
    rows = response.get("chunks")
    if not isinstance(rows, list) or len(rows) != len(source):
        raise ModelError("model_protocol")
    result: list[dict[str, object]] = []
    for (identifier, _ordinal, origin, end, body), slices in zip(source, rows, strict=True):
        if end - origin != len(body) or not isinstance(slices, list):
            raise ModelError("model_protocol")
        if not 1 <= len(slices) <= MAX_WINDOWS:
            raise ModelError("coverage_limit")
        cursor = 0
        for sequence, item in enumerate(slices, 1):
            if not isinstance(item, list) or len(item) != 3:
                raise ModelError("model_protocol")
            left, right, vector = item
            if (
                type(left) is not int
                or type(right) is not int
                or not left == cursor < right <= len(body)
                or not isinstance(vector, str)
            ):
                raise ModelError("model_protocol")
            try:
                values = struct.unpack(f"<{DIMENSION}f", base64.b64decode(vector, validate=True))
            except (ValueError, struct.error):
                raise ModelError("model_protocol") from None
            if not all(math.isfinite(x) for x in values) or not math.isclose(
                math.sqrt(sum(x * x for x in values)), 1, rel_tol=0, abs_tol=1e-5
            ):
                raise ModelError("model_protocol")
            result.append(
                {
                    "chunk": str(identifier),
                    "ord": sequence,
                    "lo": origin + left,
                    "hi": origin + right,
                    "sha": hashlib.sha256(body[left:right].encode()).hexdigest(),
                    "vec": "[" + ",".join(format(x, ".9g") for x in values) + "]",
                }
            )
            cursor = right
        if cursor != len(body):
            raise ModelError("model_protocol")
    return result


def process(
    c: WorkerConnection,
    model: Inference,
    claim: tuple[UUID, UUID, int],
    stopping: threading.Event,
    *,
    probe: bool = False,
    queries: QueryServer | None = None,
    batch_chunks: int = IPC_CHUNKS,
) -> dict[str, object]:
    jid, token, count = claim
    began = monotonic()
    progress = 0
    output: list[dict[str, object]] = []
    tokenize = inference = sql_seconds = heartbeat = 0.0
    child_peak = 0
    query_observations: list[dict[str, float]] = []

    def check() -> None:
        if stopping.is_set():
            raise StopWork("interrupted")
        if monotonic() - began >= JOB_SECONDS:
            raise StopWork("job_deadline")

    def renew() -> None:
        nonlocal heartbeat
        now = monotonic()
        accepted = c.execute(
            "SELECT evidoc.embedding_heartbeat(%s,%s,%s)", (jid, token, progress)
        ).fetchone()
        heartbeat += monotonic() - now
        if accepted != (True,):
            raise StopWork("authority_lost")

    idle_probe = model.fictional_query(check) if probe else None
    while progress < count:
        check()
        now = monotonic()
        batch = c.execute(
            "SELECT * FROM evidoc.embedding_batch(%s,%s,%s)", (jid, token, progress)
        ).fetchall()[:batch_chunks]
        sql_seconds += monotonic() - now
        if not batch:
            raise StopWork("authority_lost")
        probe_arrival = (
            monotonic()
            if probe and (progress == 0 or progress <= count / 2 < progress + len(batch))
            else None
        )
        response = model.encode([record[4] for record in batch], check)
        if probe_arrival is not None:
            dispatched = monotonic()
            compute = model.fictional_query(check)
            query_observations.append(
                {
                    "wait_seconds": dispatched - probe_arrival,
                    "model_seconds": compute,
                    "total_seconds": monotonic() - probe_arrival,
                }
            )
        output.extend(checked_vectors(batch, response))
        if len(output) > MAX_VECTORS:
            raise StopWork("capacity")
        tokenize += float(response["tokenization_seconds"])
        inference += float(response["inference_seconds"])
        child_peak = max(child_peak, int(response["rss_kib"]))
        if child_peak > 2 * 1024**2:
            model.close()
            raise StopWork("capacity")
        progress += len(batch)
        renew()
        c.execute("SELECT evidoc.embedding_signal('ready')")
        if queries:
            queries.dispatch(model, check)
    check()
    now = monotonic()
    # A disconnected worker cannot issue COMMIT after the server has finished this statement.
    with c.transaction():
        if c.execute(
            "SELECT evidoc.embedding_finish(%s,%s,%s)", (jid, token, Jsonb(output))
        ).fetchone() != (True,):
            raise StopWork("authority_lost")
        check()
    publication = monotonic() - now
    return {
        "state": "succeeded",
        "chunks": progress,
        "representations": len(output),
        "tokenization_seconds": tokenize,
        "inference_seconds": inference,
        "source_reads_seconds": sql_seconds,
        "heartbeat_seconds": heartbeat,
        "publication_seconds": publication,
        "processing_seconds": monotonic() - began,
        "child_peak_rss_kib": child_peak,
        "worker_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "fictional_idle_query_seconds": idle_probe,
        "fictional_interleaved_queries": query_observations,
    }


def serve(
    c: WorkerConnection,
    model: Inference,
    stopping: threading.Event,
    once: bool,
    database: str,
    *,
    probe: bool = False,
    batch_chunks: int = IPC_CHUNKS,
) -> int:
    if c.execute("SELECT pg_try_advisory_lock(881009,3)").fetchone() != (True,):
        print('{"state":"worker_lock_busy"}', flush=True)
        return 2
    with serving(database, enabled=not once) as queries:
        return work_loop(c, model, stopping, once, queries, probe=probe, batch_chunks=batch_chunks)


def work_loop(
    c: WorkerConnection,
    model: Inference,
    stopping: threading.Event,
    once: bool,
    queries: QueryServer | None,
    *,
    probe: bool,
    batch_chunks: int,
) -> int:
    started_at = monotonic()

    def check() -> None:
        if stopping.is_set():
            raise StopWork("interrupted")

    try:
        while not stopping.is_set():
            if monotonic() - started_at >= 3600:
                model.close()
                started_at = monotonic()
            try:
                model.start()
            except (ModelError, OSError, ValueError, SubprocessError):
                c.execute("SELECT evidoc.embedding_signal('unavailable')")
                print('{"state":"model_unavailable"}', flush=True)
                if once:
                    return 3
                stopping.wait(5)
                continue
            c.execute("SELECT evidoc.embedding_signal('ready')")
            row = c.execute("SELECT * FROM evidoc.embedding_claim()").fetchone()
            if row is None:
                if once:
                    return 0
                if queries:
                    queries.wait()
                    if not stopping.is_set():
                        try:
                            queries.dispatch(model, check)
                        except StopWork:
                            return 0
                else:
                    stopping.wait(0.5)
                continue
            jid, token, count = row
            try:
                evidence = process(
                    c,
                    model,
                    (jid, token, count),
                    stopping,
                    probe=probe,
                    queries=queries,
                    batch_chunks=batch_chunks,
                )
            except (StopWork, ModelError, psycopg.Error, OSError, ValueError) as error:
                code = (
                    str(error)
                    if isinstance(error, (StopWork, ModelError))
                    else "capacity"
                    if isinstance(error, psycopg.Error) and error.sqlstate == "54000"
                    else "worker_failed"
                )
                c.execute("SELECT evidoc.embedding_fail(%s,%s,%s)", (jid, token, code))
                print(json.dumps({"state": "attempt_ended", "reason": code}), flush=True)
                if once:
                    return 4
            else:
                print(json.dumps(evidence, allow_nan=False), flush=True)
                if once:
                    return 0
        return 0
    finally:
        with suppress(psycopg.Error):
            c.execute("SELECT evidoc.embedding_signal('stopped')")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--python", type=Path, required=True, help="Pinned inference interpreter")
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--threads", type=int, choices=(4, 8, 12), default=8)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--verify-model", action="store_true")
    parser.add_argument("--probe-fictional-query", action="store_true")
    parser.add_argument(
        "--benchmark-batch-chunks", type=int, choices=(4, IPC_CHUNKS), default=IPC_CHUNKS
    )
    args = parser.parse_args()
    stopping = threading.Event()

    def stop(_signum: int, _frame: object) -> None:
        stopping.set()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    model = Inference(args.python, args.model_dir, args.threads)
    try:
        if args.verify_model:
            result = model.encode(["Fictional access policy.", "Règlement fictif."], lambda: None)
            vectors = checked_vectors(
                [
                    (UUID(int=1), 1, 0, 24, "Fictional access policy."),
                    (UUID(int=2), 2, 0, 17, "Règlement fictif."),
                ],
                result,
            )
            print(
                json.dumps({"state": "verified", "vectors": len(vectors), "dimension": DIMENSION})
            )
            return 0
        settings = WorkerSettings()
        if (
            args.probe_fictional_query or args.benchmark_batch_chunks != IPC_CHUNKS
        ) and settings.environment != "test":
            raise ValueError("Fictional probes require an isolated test database")
        while not stopping.is_set():
            try:
                with settings.connect() as c:
                    return serve(
                        c,
                        model,
                        stopping,
                        args.once,
                        settings.db_name,
                        probe=args.probe_fictional_query,
                        batch_chunks=args.benchmark_batch_chunks,
                    )
            except psycopg.OperationalError:
                print('{"state":"database_unavailable"}', flush=True)
                if args.once:
                    return 5
                stopping.wait(2)
        return 0
    except Exception as error:
        print(json.dumps({"state": "worker_unavailable", "error_type": type(error).__name__}))
        return 1
    finally:
        model.close()


if __name__ == "__main__":
    raise SystemExit(main())

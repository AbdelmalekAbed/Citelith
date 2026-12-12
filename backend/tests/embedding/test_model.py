import asyncio
import hashlib
import json
import os
import signal
import subprocess
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Any, cast

import pytest
from documents.support import headers, store
from evidoc.documents.recovery import reconcile
from evidoc.workspaces.context import tenant_transaction
from httpx2 import AsyncClient
from sqlalchemy import event, text
from tenant.conftest import TenantFixture

from .support import indexed, worker_command, worker_env

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.embedding_model]


@pytest.fixture(autouse=True)
def pinned_model() -> None:
    if os.getenv("EVIDOC_RUN_REAL_MODEL") != "1":
        pytest.skip("Separate mandatory real-model gate")
    for path in (
        Path(os.getenv("EVIDOC_MODEL_PYTHON", ".cache/p2.3b/runtime/bin/python")),
        Path(os.getenv("EVIDOC_MODEL_DIR", ".cache/p2.3b/models/e5-small")) / "tokenizer.json",
        Path(os.getenv("EVIDOC_MODEL_DIR", ".cache/p2.3b/models/e5-small"))
        / "model_qint8_avx512_vnni.onnx",
    ):
        assert path.is_file(), "Pinned artifact or environment is unavailable"


@asynccontextmanager
async def worker(fixture: TenantFixture, *args: str) -> AsyncIterator[subprocess.Popen[bytes]]:
    child = subprocess.Popen(
        worker_command() + list(args),
        env=worker_env(fixture),
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    try:
        yield child
    finally:
        if child.poll() is None:
            child.terminate()
        try:
            await asyncio.to_thread(child.communicate, timeout=8)
        except subprocess.TimeoutExpired:
            child.kill()
            await asyncio.to_thread(child.communicate)


async def until_status(
    api: AsyncClient, url: str, state: str, *, attempts: int = 300
) -> dict[str, Any]:
    for _ in range(attempts):
        response = await api.get(url)
        assert response.status_code == 200
        data = response.json()
        if data["status"] == state:
            return cast(dict[str, Any], data)
        if data["status"] in {"failed", "cancelled"} and data["status"] != state:
            pytest.fail(f"Unexpected terminal state {data['status']} / {data['error_code']}")
        await asyncio.sleep(0.05)
    pytest.fail(f"Worker never reached {state}")


async def test_actual_pinned_process_publishes_exact_unicode_ranges_and_purge(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    body = ("🪪漢𐍈aé\u0301" * 160) + "FIN"
    doc, url = await indexed(api, embedding, body.encode())
    other, other_url = await indexed(api, embedding, b"Fictional maintenance policy.")
    async with worker(embedding) as p:
        for target in (url, other_url):
            assert (await api.post(target, headers=await headers(api))).status_code == 202
            await until_status(api, target, "succeeded")
        assert p.poll() is None
        # A second local worker cannot enter the supervisor loop.
        async with worker(embedding, "--once") as duplicate:
            assert await asyncio.to_thread(duplicate.wait, 8) == 2
    with tenant_transaction(embedding.runtime, embedding.actors[0], embedding.spaces[0]) as c:
        rows = c.execute(
            text(
                "SELECT ordinal,start_offset,end_offset,text_sha,extensions.vector_dims(embedding),"
                "extensions.vector_norm(embedding) FROM evidoc.embedding_vectors "
                "WHERE document_id=:d ORDER BY ordinal"
            ),
            {"d": doc["id"]},
        ).all()
    assert len(rows) > 1
    cursor = 0
    for _, begin, end, digest, dimension, norm in rows:
        assert begin == cursor < end
        assert hashlib.sha256(body[begin:end].encode()).hexdigest() == digest
        assert dimension == 384 and abs(norm - 1) < 1e-5
        cursor = end
    assert cursor == len(body)
    assert (
        await api.delete(url.split("/versions/")[0], headers=await headers(api))
    ).status_code == 202
    assert (await api.get(url)).status_code == 404
    with tenant_transaction(embedding.runtime, embedding.actors[0], embedding.spaces[0]) as c:
        assert (
            c.execute(text("SELECT document_id FROM evidoc.embedding_vectors")).scalar_one()
            == other["id"]
            or str(c.execute(text("SELECT document_id FROM evidoc.embedding_vectors")).scalar_one())
            == other["id"]
        )
    with closing(store(embedding)) as storage:

        def cut_cleanup(_c: object, _cur: object, statement: str, *_args: object) -> None:
            if "UPDATE evidoc.document_versions SET status='purged'" in statement:
                raise RuntimeError("interrupt after unlink")

        event.listen(embedding.admin, "before_cursor_execute", cut_cleanup)
        try:
            with pytest.raises(RuntimeError, match="interrupt after unlink"):
                reconcile(embedding.admin, storage)
        finally:
            event.remove(embedding.admin, "before_cursor_execute", cut_cleanup)
        assert (await api.get(url)).status_code == 404
        assert reconcile(embedding.admin, storage).embeddings_purged == 1
        assert reconcile(embedding.admin, storage).embeddings_purged == 0
    with embedding.admin.connect() as c:
        redacted = c.execute(
            text(
                "SELECT embedding,text_sha,start_offset,end_offset,payload_bytes "
                "FROM evidoc.embedding_vectors WHERE document_id=:d"
            ),
            {"d": doc["id"]},
        ).all()
        assert redacted and all(tuple(row) == (None, None, None, None, 0) for row in redacted)
    assert (await api.get(other_url)).json()["status"] == "succeeded"


@pytest.mark.parametrize(
    "phase", ["after_claim", "before_commit", "after_commit", "during_inference"]
)
async def test_actual_worker_process_kill_and_restart(
    embedding: TenantFixture, api: AsyncClient, phase: str
) -> None:
    size = 15500 if phase == "during_inference" else 70
    raw = ("Record A!b?C:d#E;f. " * size).encode()[:size]
    doc, url = await indexed(api, embedding, raw)
    result = await api.post(url, headers=await headers(api))
    assert result.status_code == 202
    job_id = result.json()["id"]
    with embedding.admin.begin() as guard:
        if phase == "after_claim":
            guard.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:d AS text),42))"),
                {"d": doc["id"]},
            )
        elif phase == "before_commit":
            guard.execute(text("LOCK TABLE evidoc.embedding_vectors IN SHARE MODE"))
        async with worker(embedding) as p:
            if phase == "after_commit":
                await until_status(api, url, "succeeded")
            elif phase == "after_claim":
                await until_status(api, url, "running")
            elif phase == "before_commit":
                for _ in range(200):
                    pending = guard.execute(
                        text(
                            "SELECT count(*) FROM pg_stat_activity "
                            "WHERE datname=current_database() "
                            "AND usename='evidoc_worker' AND wait_event_type='Lock' "
                            "AND query LIKE '%embedding_finish%'"
                        )
                    ).scalar_one()
                    guard.execute(text("SELECT pg_stat_clear_snapshot()"))
                    if pending:
                        break
                    await asyncio.sleep(0.04)
                else:
                    pytest.fail("Worker did not reach blocked publication")
            else:
                await until_status(api, url, "running")
                for _ in range(200):
                    status = (await api.get(url)).json()
                    if (
                        status["status"] == "running"
                        and 0 < status["completed_chunks"] < status["total_chunks"]
                    ):
                        break
                    await asyncio.sleep(0.025)
                else:
                    pytest.fail("Worker did not show partial progress during inference")
            p.kill()
            assert await asyncio.to_thread(p.wait, 5) == -signal.SIGKILL
    if phase != "after_commit":
        with embedding.admin.connect() as c:
            assert (
                c.execute(text("SELECT count(*) FROM evidoc.embedding_vectors")).scalar_one() == 0
            )
        # Advance the persisted lease only on the recorded disposable fixture.
        embedding.sql(
            "UPDATE evidoc.embedding_jobs SET lease_until=clock_timestamp() "
            "-interval '1 second' WHERE id=:j",
            {"j": job_id},
        )
    async with worker(embedding, "--once") as restarted:
        assert await asyncio.to_thread(restarted.wait, 20) == 0
    complete = (await api.get(url)).json()
    assert complete["status"] == "succeeded" and complete["id"] == job_id
    assert complete["attempt"] == (1 if phase == "after_commit" else 2)


async def test_model_child_failure_retry_and_lease_reconnect(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    _, url = await indexed(api, embedding, b"Record A!b?C:d#E;f. " * 1350)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    async with worker(embedding) as supervisor:
        running = await until_status(api, url, "running")
        children = (
            Path(f"/proc/{supervisor.pid}/task/{supervisor.pid}/children").read_text().split()
        )
        assert len(children) == 1
        os.kill(int(children[0]), signal.SIGKILL)
        failed = await until_status(api, url, "failed")
        assert failed["error_code"] in {"model_unavailable", "worker_failed"}
        assert (await api.post(url + "/retry", headers=await headers(api))).status_code == 202
        await until_status(api, url, "running")
        embedding.sql(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE usename='evidoc_worker' AND datname=current_database()"
        )
        embedding.sql(
            "UPDATE evidoc.embedding_jobs SET lease_until=clock_timestamp() "
            "-interval '1 second' WHERE id=:j AND status='running'",
            {"j": running["id"]},
        )
        finished = await until_status(api, url, "succeeded", attempts=500)
        assert finished["attempt"] == 3
    assert (await api.post(url + "/cancel", headers=await headers(api))).json()["status"] == (
        "succeeded"
    )


def test_real_worker_model_preflight() -> None:
    result = subprocess.run(
        worker_command() + ["--verify-model"], capture_output=True, check=True, timeout=30
    )
    assert json.loads(result.stdout) == {"state": "verified", "vectors": 2, "dimension": 384}


async def test_hung_inference_child_hits_frame_deadline_without_staging(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    _, url = await indexed(api, embedding, b"Record A!b?C:d#E;f. " * 1950)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    async with worker(embedding) as supervisor:
        await until_status(api, url, "running")
        children = (
            Path(f"/proc/{supervisor.pid}/task/{supervisor.pid}/children").read_text().split()
        )
        assert len(children) == 1
        os.kill(int(children[0]), signal.SIGSTOP)
        failed = await until_status(api, url, "failed", attempts=650)
        assert failed["error_code"] == "model_deadline"
    with embedding.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.embedding_vectors")).scalar_one() == 0


def test_corrupt_and_missing_pinned_model_do_not_start(tmp_path: Path) -> None:
    for tamper in (False, True):
        if tamper:
            (tmp_path / "tokenizer.json").write_bytes(b"invalid")
        command = worker_command()
        command[command.index("--model-dir") + 1] = str(tmp_path)
        result = subprocess.run(
            command + ["--verify-model"], capture_output=True, timeout=25, check=False
        )
        assert result.returncode == 1
        assert json.loads(result.stdout)["state"] == "worker_unavailable"
        assert result.stderr == b""


async def test_blocked_native_batch_leaves_unrelated_upload_and_search_available(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    from documents.support import upload
    from indexing.support import find

    _, url = await indexed(api, embedding, b"Record A!b?C:d#E;f. " * 3000)
    _, other = await indexed(api, embedding, b"Wharf lantern inspection", space=2)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    async with worker(embedding) as supervisor:
        current = await until_status(api, url, "running")
        children = (
            Path(f"/proc/{supervisor.pid}/task/{supervisor.pid}/children").read_text().split()
        )
        assert len(children) == 1
        model_pid = int(children[0])
        os.kill(model_pid, signal.SIGSTOP)
        try:
            for _ in range(100):
                with embedding.admin.connect() as c:
                    state = c.execute(
                        text(
                            "SELECT state,xact_start FROM pg_stat_activity "
                            "WHERE usename='evidoc_worker' AND datname=current_database()"
                        )
                    ).one_or_none()
                if state == ("idle", None):
                    break
                await asyncio.sleep(0.025)
            else:
                pytest.fail("Worker did not release its database transaction")
            posted = await upload(api, embedding, body=b"Unrelated storage write", space=2)
            assert posted.status_code == 201
            assert len((await find(api, embedding, "lantern", space=2)).json()["items"]) == 1
            deleted = await api.delete(url.split("/versions/")[0], headers=await headers(api))
            assert deleted.status_code == 202 and (await api.get(url)).status_code == 404
        finally:
            os.kill(model_pid, signal.SIGCONT)
        for _ in range(100):
            with embedding.admin.connect() as c:
                status = c.execute(
                    text("SELECT status FROM evidoc.embedding_jobs WHERE id=:j"),
                    {"j": current["id"]},
                ).scalar_one()
            if status == "cancelled":
                break
            await asyncio.sleep(0.05)
        else:
            pytest.fail("Deleted source did not fence the active attempt")
    assert (await api.get(other)).json()["status"] == "not_requested"

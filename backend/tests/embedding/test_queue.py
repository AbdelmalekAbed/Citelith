import asyncio
from contextlib import closing
from uuid import UUID, uuid4

import psycopg
import pytest
from documents.support import headers
from httpx2 import AsyncClient
from indexing.support import find
from tenant.conftest import TenantFixture

from .support import connect, indexed

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.embedding_integration]


async def test_durable_enqueue_key_and_lexical_availability_without_worker(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    _, url = await indexed(api, embedding)
    key = uuid4()
    h = await headers(api, key=key)
    first, second = await asyncio.gather(api.post(url, headers=h), api.post(url, headers=h))
    assert first.status_code == 202, first.text
    assert first.json()["status"] == "queued"
    assert second.status_code == 202 and second.json()["id"] == first.json()["id"]
    assert (await api.get(url)).json()["status"] == "queued"
    assert (await find(api, embedding, "inspection")).json()["items"]


async def test_worker_cannot_read_tables_or_use_foreign_capability(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    _, url = await indexed(api, embedding)
    first = await api.post(url, headers=await headers(api))
    assert first.status_code == 202, first.text
    with closing(connect(embedding)) as c:
        assert c.execute("SELECT current_user,session_user").fetchone() == (
            "evidoc_worker",
            "evidoc_worker",
        )
        for query in (
            "SELECT body FROM evidoc.chunks",
            "SELECT * FROM evidoc.embedding_jobs",
            "SELECT embedding FROM evidoc.embedding_vectors",
            "SET ROLE evidoc_owner",
            "SET ROLE evidoc_embedding_fn",
        ):
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                c.execute(query)
        row = c.execute("SELECT * FROM evidoc.embedding_claim()").fetchone()
        assert row and row[0] == UUID(first.json()["id"])
        jid, token, _ = row
        assert (
            c.execute("SELECT * FROM evidoc.embedding_batch(%s,%s,0)", (jid, uuid4())).fetchall()
            == []
        )
        assert (
            c.execute("SELECT * FROM evidoc.embedding_batch(%s,%s,0)", (uuid4(), token)).fetchall()
            == []
        )
        batch = c.execute("SELECT * FROM evidoc.embedding_batch(%s,%s,0)", (jid, token)).fetchone()
        assert batch is not None and batch[4] == "Harbor pump inspection policy.\n"


async def test_workspace_queue_cap_and_explicit_cancel_retry(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    paths = []
    for n in range(5):
        _, url = await indexed(api, embedding, f"Fictional inspection record HBR-{n}".encode())
        paths.append(url)
        accepted = await api.post(url, headers=await headers(api))
        assert accepted.status_code == (429 if n == 4 else 202)
    first = paths[0]
    with closing(connect(embedding)) as c:
        claim = c.execute("SELECT * FROM evidoc.embedding_claim()").fetchone()
        assert claim is not None
        jid, token, _ = claim
        assert (await api.post(first + "/cancel", headers=await headers(api))).json()["status"] == (
            "cancelled"
        )
        assert c.execute("SELECT evidoc.embedding_heartbeat(%s,%s,1)", (jid, token)).fetchone() == (
            False,
        )
        assert c.execute(
            "SELECT evidoc.embedding_finish(%s,%s,'[]'::jsonb)", (jid, token)
        ).fetchone() == (False,)
        key = uuid4()
        for _ in range(2):
            retry = await api.post(first + "/retry", headers=await headers(api, key=key))
            assert retry.status_code == 202 and retry.json()["id"] == str(jid)
            assert retry.json()["attempt"] == 1 and retry.json()["completed_chunks"] == 0


async def test_same_intent_cannot_select_another_index(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    _, first = await indexed(api, embedding)
    _, second = await indexed(api, embedding, b"Unrelated fictitious inspection")
    headers_same = await headers(api)
    assert (await api.post(first, headers=headers_same)).status_code == 202
    assert (await api.post(second, headers=headers_same)).status_code == 409
    assert (await api.get(second)).json()["status"] == "not_requested"


async def test_member_status_and_foreign_denial(embedding: TenantFixture, api: AsyncClient) -> None:
    _, url = await indexed(api, embedding, space=2)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    embedding.sql(
        "UPDATE evidoc.memberships SET role='member' WHERE workspace_id=:w AND user_id=:u",
        {"w": embedding.spaces[2], "u": embedding.actors[0].user_id},
    )
    assert (await api.get(url)).json()["status"] == "queued"
    for suffix in ("", "/cancel", "/retry"):
        assert (await api.post(url + suffix, headers=await headers(api))).status_code == 403
    other = url.replace(str(embedding.spaces[2]), str(embedding.spaces[1]), 1)
    assert (await api.get(other)).status_code == 404
    assert (await api.post(other, headers=await headers(api))).status_code == 404


@pytest.mark.parametrize("reason", ["session", "role", "membership", "delete"])
async def test_revocation_or_deletion_fences_leased_source(
    embedding: TenantFixture, api: AsyncClient, reason: str
) -> None:
    doc, url = await indexed(api, embedding, space=2)
    first = await api.post(url, headers=await headers(api))
    assert first.status_code == 202
    with closing(connect(embedding)) as c:
        claim = c.execute("SELECT * FROM evidoc.embedding_claim()").fetchone()
        assert claim is not None
        jid, token, _ = claim
        if reason == "session":
            embedding.sql(
                "UPDATE identity.auth_sessions SET revoked_at=statement_timestamp() WHERE id IN "
                "(SELECT session_id FROM evidoc.embedding_jobs WHERE id=:j)",
                {"j": jid},
            )
        elif reason in {"role", "membership"}:
            change = (
                "role='member'"
                if reason == "role"
                else ("is_active=false,revoked_at=statement_timestamp()")
            )
            embedding.sql(
                "UPDATE evidoc.memberships SET " + change + " WHERE workspace_id=:w AND user_id=:u",
                {"w": embedding.spaces[2], "u": embedding.actors[0].user_id},
            )
        else:
            base = url.split("/versions/")[0]
            assert (await api.delete(base, headers=await headers(api))).status_code == 202
            assert (await api.get(url)).status_code == 404
        assert (
            c.execute("SELECT * FROM evidoc.embedding_batch(%s,%s,0)", (jid, token)).fetchall()
            == []
        )
        assert c.execute(
            "SELECT evidoc.embedding_finish(%s,%s,'[]'::jsonb)", (jid, token)
        ).fetchone() == (False,)
        assert c.execute(
            "SELECT evidoc.embedding_fail(%s,%s,'authority_lost')", (jid, token)
        ).fetchone() == (reason != "delete",)
    assert doc["id"]


async def test_expired_lease_new_token_and_attempt_ceiling(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    _, url = await indexed(api, embedding)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    with closing(connect(embedding)) as c:
        previous = None
        for attempt in range(1, 4):
            claim = c.execute("SELECT * FROM evidoc.embedding_claim()").fetchone()
            assert claim is not None
            jid, token, _ = claim
            assert previous != token
            if previous is not None:
                assert (
                    c.execute(
                        "SELECT * FROM evidoc.embedding_batch(%s,%s,0)", (jid, previous)
                    ).fetchall()
                    == []
                )
                assert c.execute(
                    "SELECT evidoc.embedding_finish(%s,%s,'[]'::jsonb)", (jid, previous)
                ).fetchone() == (False,)
            assert (await api.get(url)).json()["attempt"] == attempt
            embedding.sql(
                "UPDATE evidoc.embedding_jobs SET lease_until=clock_timestamp()-interval '1 second'"
                " WHERE id=:j",
                {"j": jid},
            )
            previous = token
        assert c.execute("SELECT * FROM evidoc.embedding_claim()").fetchone() is None
    status = (await api.get(url)).json()
    assert status["status"] == "failed" and status["error_code"] == "interrupted"
    assert (await api.post(url + "/retry", headers=await headers(api))).status_code == 409


@pytest.mark.parametrize("fault", ["gap", "hash", "zero", "dimension", "partial"])
async def test_bad_publication_rolls_back_without_visible_vectors(
    embedding: TenantFixture, api: AsyncClient, fault: str
) -> None:
    import hashlib

    from evidoc.workspaces.context import tenant_transaction
    from psycopg.types.json import Jsonb
    from sqlalchemy import text

    _, url = await indexed(api, embedding, b"Reference inspection. " * 80)
    queued = await api.post(url, headers=await headers(api))
    assert queued.status_code == 202
    with closing(connect(embedding)) as c:
        claim = c.execute("SELECT * FROM evidoc.embedding_claim()").fetchone()
        assert claim is not None
        jid, token, count = claim
        chunks = c.execute("SELECT * FROM evidoc.embedding_batch(%s,%s,0)", (jid, token)).fetchall()
        assert count == len(chunks) == 2
        payload = [
            {
                "chunk": str(cid),
                "ord": 1,
                "lo": start,
                "hi": end,
                "sha": hashlib.sha256(body.encode()).hexdigest(),
                "vec": str([1] + [0] * 383),
            }
            for cid, _, start, end, body in chunks
        ]
        if fault == "partial":
            payload.pop()
        else:
            payload[-1].update(
                {
                    "gap": {"lo": chunks[-1][2] + 1},
                    "hash": {"sha": "a" * 64},
                    "zero": {"vec": str([0] * 384)},
                    "dimension": {"vec": "[1]"},
                }[fault]
            )
        assert c.execute(
            "SELECT evidoc.embedding_heartbeat(%s,%s,%s)", (jid, token, count)
        ).fetchone() == (True,)
        with pytest.raises((psycopg.errors.CheckViolation, psycopg.errors.DataException)):
            c.execute("SELECT evidoc.embedding_finish(%s,%s,%s)", (jid, token, Jsonb(payload)))
    assert (await api.get(url)).json()["status"] == "running"
    with tenant_transaction(embedding.runtime, embedding.actors[0], embedding.spaces[0]) as c2:
        assert c2.execute(text("SELECT embedding FROM evidoc.embedding_vectors")).fetchall() == []


async def test_global_pending_queue_bound(embedding: TenantFixture, api: AsyncClient) -> None:
    from evidoc.workspaces.service import WorkspaceCreate, create_workspace

    shared_headers = await headers(api)

    def intent() -> dict[str, str]:
        return {**shared_headers, "Idempotency-Key": str(uuid4())}

    for space in range(5):
        workspace, _ = create_workspace(
            embedding.runtime,
            embedding.actors[0],
            WorkspaceCreate(name=f"Fictional {space}"),
            uuid4(),
        )
        base = f"/api/v1/workspaces/{workspace.id}/documents"
        for sequence in range(1 if space == 4 else 4):
            result = await api.post(
                base, content=f"Inspection {space}/{sequence}".encode(), headers=intent()
            )
            assert result.status_code == 201
            doc = result.json()
            prefix = f"{base}/{doc['id']}/versions/{doc['version_id']}"
            for step in ("extraction", "index"):
                result = await api.post(prefix + "/" + step, headers=intent())
                assert result.status_code == 201
            result = await api.post(prefix + "/embeddings", headers=intent())
            assert result.status_code == (429 if space == 4 else 202)

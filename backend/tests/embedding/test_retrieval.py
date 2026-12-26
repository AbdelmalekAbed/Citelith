"""Restricted PostgreSQL retrieval proof with independent unit-vector fixtures."""

import hashlib
from contextlib import closing
from math import isclose
from uuid import UUID, uuid4

import pytest
from documents.support import headers
from evidoc.auth.context import Actor
from evidoc.auth.errors import AuthFailure
from evidoc.documents.service import delete_document
from evidoc.indexing.retrieval import semantic_rows
from evidoc.workspaces.context import WorkspaceFailure, set_context, tenant_transaction
from httpx2 import AsyncClient
from indexing.support import age
from psycopg.types.json import Jsonb
from sqlalchemy import Engine, event, text
from sqlalchemy.exc import DBAPIError
from tenant.conftest import TenantFixture

from .support import connect, indexed

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.retrieval_integration]

AXIS = (1.0, 0.0) + (0.0,) * 382


def publish_fixture(state: TenantFixture, *, foreign: bool = False) -> None:
    with closing(connect(state)) as worker:
        claim = worker.execute("SELECT * FROM evidoc.embedding_claim()").fetchone()
        assert claim is not None
        job, token, count = claim
        rows = worker.execute(
            "SELECT * FROM evidoc.embedding_batch(%s,%s,0)", (job, token)
        ).fetchall()
        assert len(rows) == count
        payload = []
        for chunk, ordinal, start, end, body in rows:
            halves = [(start, end, body, (1.0, 0.0) if foreign else (0.6, 0.8))]
            if not foreign and ordinal == 1:
                pivot = len(body) // 2
                halves = [
                    (start, start + pivot, body[:pivot], (0.0, 1.0)),
                    (start + pivot, end, body[pivot:], (0.6, 0.8)),
                ]
            for sequence, (lo, hi, value, pair) in enumerate(halves, 1):
                payload.append(
                    {
                        "chunk": str(chunk),
                        "ord": sequence,
                        "lo": lo,
                        "hi": hi,
                        "sha": hashlib.sha256(value.encode()).hexdigest(),
                        "vec": str([*pair, *([0] * 382)]),
                    }
                )
        assert worker.execute(
            "SELECT evidoc.embedding_heartbeat(%s,%s,%s)", (job, token, count)
        ).fetchone() == (True,)
        assert worker.execute(
            "SELECT evidoc.embedding_finish(%s,%s,%s)", (job, token, Jsonb(payload))
        ).fetchone() == (True,)


async def test_exact_distance_and_chunk_ties_precede_foreign_ranking(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    original = b"Local fictional service record. " * 42
    local, url = await indexed(api, embedding, original)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    publish_fixture(embedding)
    _, foreign = await indexed(api, embedding, b"Foreign exact cosine candidate.", space=2)
    assert (await api.post(foreign, headers=await headers(api))).status_code == 202
    publish_fixture(embedding, foreign=True)
    workspace = embedding.spaces[0]
    # Tenant actor 1 is an active Member of workspace 0 and no member of workspace 2.
    with tenant_transaction(embedding.runtime, embedding.actors[1], workspace) as c:
        rows = semantic_rows(c, workspace, AXIS, 2)
        assert [str(row["document_id"]) for row in rows] == [local["id"], local["id"]]
        assert [row["ordinal"] for row in rows] == [1, 2]
        assert [row["match_start"] for row in rows] == [175, 352]
        assert [row["match_ordinal"] for row in rows] == [2, 1]
        assert all(isclose(row["distance"], 0.4, abs_tol=1e-7) for row in rows)
    with (
        pytest.raises(WorkspaceFailure),
        tenant_transaction(embedding.runtime, embedding.actors[1], embedding.spaces[2]),
    ):
        pytest.fail("Foreign workspace passed authorization")


@pytest.mark.parametrize("context", ["missing", "malformed", "revoked", "archived", "generation"])
async def test_raw_vector_and_job_visibility_fail_closed(
    embedding: TenantFixture, api: AsyncClient, context: str
) -> None:
    _, url = await indexed(api, embedding, space=2)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    publish_fixture(embedding)
    workspace = embedding.spaces[2]
    actor = embedding.actors[0]
    if context == "revoked":
        embedding.sql(
            "UPDATE evidoc.memberships SET is_active=false,revoked_at=now() WHERE workspace_id=:w "
            "AND user_id=:u",
            {"w": workspace, "u": actor.user_id},
        )
    elif context == "archived":
        embedding.sql(
            "UPDATE evidoc.workspaces SET status='archived',archived_at=now() WHERE id=:w",
            {"w": workspace},
        )
    elif context == "generation":
        # Fault-inject stale lineage only in the disposable fixture. The normal
        # production transition rejects advancing an active document in place.
        with embedding.admin.begin() as c:
            assert (
                c.execute(text("SELECT current_database()")).scalar_one().startswith("evidoc_test_")
            )
            c.execute(text("ALTER TABLE evidoc.documents DISABLE TRIGGER document_transition"))
            c.execute(
                text("UPDATE evidoc.documents SET generation=generation+1 WHERE workspace_id=:w"),
                {"w": workspace},
            )
            c.execute(text("ALTER TABLE evidoc.documents ENABLE TRIGGER document_transition"))
    with embedding.runtime.begin() as c:
        if context != "missing":
            set_context(c, actor, "workspace", workspace)
        if context == "malformed":
            c.execute(text("SELECT set_config('app.workspace_id','invalid',true)"))
        assert c.execute(text("SELECT count(*) FROM evidoc.embedding_vectors")).scalar_one() == 0
        assert c.execute(text("SELECT count(id) FROM evidoc.embedding_jobs")).scalar_one() == 0


async def test_partial_publication_and_incompatible_profile_are_not_searchable(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    _, url = await indexed(api, embedding)
    queued = await api.post(url, headers=await headers(api))
    assert queued.status_code == 202
    with pytest.raises(DBAPIError), embedding.admin.begin() as c:
        c.execute(text("UPDATE evidoc.embedding_jobs SET profile='wrong-model'"))
    with tenant_transaction(embedding.runtime, embedding.actors[0], embedding.spaces[0]) as c:
        assert not semantic_rows(c, embedding.spaces[0], AXIS, 5)
    search = f"/api/v1/workspaces/{embedding.spaces[0]}/search"
    response = await api.post(
        search,
        json={"query": "pier", "mode": "hybrid"},
        headers=await headers(api, mime="application/json"),
    )
    assert response.status_code == 200
    result = response.json()
    assert result["executed_mode"] is None and result["state"] == "no_semantic_index"
    assert result["coverage"]["lexical_documents"] == 1
    assert result["coverage"]["semantic_documents"] == 0


async def test_reindexing_replaces_the_job_and_vectors_of_an_earlier_index(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    doc, url = await indexed(api, embedding)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    publish_fixture(embedding)
    old = age(embedding, doc)

    def found() -> list[str]:
        with tenant_transaction(embedding.runtime, embedding.actors[0], embedding.spaces[0]) as c:
            rows = semantic_rows(c, embedding.spaces[0], AXIS, 5)
            return [str(row["document_id"]) for row in rows]

    def stored() -> tuple[int, int, int]:
        with embedding.admin.connect() as c:
            row = c.execute(
                text(
                    "SELECT (SELECT count(*) FROM evidoc.index_runs),"
                    "(SELECT count(*) FROM evidoc.embedding_jobs),"
                    "(SELECT count(*) FROM evidoc.embedding_vectors)"
                )
            ).one()
            return row[0], row[1], row[2]

    # The earlier vectors remain stored, but neither search nor a new job uses them.
    assert found() == [] and stored() == (1, 1, 2)
    assert (await api.post(url, headers=await headers(api))).status_code == 409
    index = url.removesuffix("embeddings") + "index"
    created = await api.post(index, headers=await headers(api))
    assert created.status_code == 201 and created.json()["id"] != old
    assert found() == [] and stored() == (1, 0, 0)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    publish_fixture(embedding)
    assert found() == [doc["id"]] and stored() == (1, 1, 2)


async def test_replacing_an_index_fences_the_job_a_worker_is_processing(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    doc, url = await indexed(api, embedding)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    index = url.removesuffix("embeddings") + "index"
    with closing(connect(embedding)) as c:
        claim = c.execute("SELECT * FROM evidoc.embedding_claim()").fetchone()
        assert claim is not None
        jid, token, _ = claim
        age(embedding, doc)
        assert (await api.post(index, headers=await headers(api))).status_code == 201
        # The worker learns that its job is gone. It can neither read nor publish for it.
        for statement in (
            "SELECT evidoc.embedding_heartbeat(%s,%s,0)",
            "SELECT evidoc.embedding_finish(%s,%s,'[]'::jsonb)",
            "SELECT evidoc.embedding_fail(%s,%s,'authority_lost')",
        ):
            assert c.execute(statement, (jid, token)).fetchone() == (False,)
        assert not c.execute(
            "SELECT * FROM evidoc.embedding_batch(%s,%s,0)", (jid, token)
        ).fetchall()
    assert (await api.get(url)).json()["status"] == "not_requested"
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    publish_fixture(embedding)
    assert (await api.get(url)).json()["status"] == "succeeded"


@pytest.mark.parametrize("change", ["delete", "session", "membership"])
async def test_ranked_semantic_source_requires_fresh_final_authority(
    embedding: TenantFixture, api: AsyncClient, change: str
) -> None:
    from evidoc.indexing.search import deliver
    from evidoc.persistence.database import create_database_engine

    doc, url = await indexed(api, embedding, space=2)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    publish_fixture(embedding)
    engine = create_database_engine(embedding.settings, pool_size=2)
    wid, actor = embedding.spaces[2], embedding.actors[0]

    def run(actor: Actor) -> None:
        with tenant_transaction(engine, actor, wid) as c:
            rows = semantic_rows(c, wid, AXIS, 1)
            assert len(rows) == 1
            if change == "delete":
                delete_document(embedding.runtime, actor, wid, UUID(str(doc["id"])), uuid4())
            elif change == "session":
                embedding.sql(
                    "UPDATE identity.auth_sessions SET revoked_at=now() WHERE id=:id",
                    {"id": actor.session_id},
                )
            else:
                embedding.sql(
                    "UPDATE evidoc.memberships SET is_active=false,revoked_at=now() "
                    "WHERE workspace_id=:w AND user_id=:u",
                    {"w": wid, "u": actor.user_id},
                )
            assert deliver(c, wid, rows) == []

    try:
        if change == "delete":
            run(actor)
        else:
            with pytest.raises((AuthFailure, WorkspaceFailure)):
                run(actor)
    finally:
        engine.dispose()


async def test_hybrid_channel_failure_is_distinct_from_empty(
    embedding: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from evidoc.embeddings.query_ipc import QueryVector

    _, url = await indexed(api, embedding)
    assert (await api.post(url, headers=await headers(api))).status_code == 202
    publish_fixture(embedding)
    # Isolate the PostgreSQL failure path with the same independent unit vector.
    monkeypatch.setattr(
        "evidoc.indexing.retrieval.get_vector", lambda *args: QueryVector(AXIS, 0, 0, 0)
    )

    def delay(
        _c: object, _cur: object, statement: str, parameters: object, *_args: object
    ) -> tuple[str, object]:
        if "eligible_jobs AS MATERIALIZED" in statement:
            statement = statement.replace(
                "FROM evidoc.embedding_vectors v",
                "FROM evidoc.embedding_vectors v CROSS JOIN (SELECT pg_sleep(2)) delay",
            )
        return statement, parameters

    event.listen(Engine, "before_cursor_execute", delay, retval=True)
    try:
        response = await api.post(
            f"/api/v1/workspaces/{embedding.spaces[0]}/search",
            json={"query": "pump", "mode": "hybrid"},
            headers=await headers(api, mime="application/json"),
        )
        assert response.status_code == 503 and response.json()["code"] == "query_deadline"
        assert "items" not in response.json()
    finally:
        event.remove(Engine, "before_cursor_execute", delay)

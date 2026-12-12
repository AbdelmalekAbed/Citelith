from uuid import UUID, uuid4

import pytest
from documents.support import headers
from evidoc.workspaces.context import set_context, tenant_transaction
from httpx2 import AsyncClient
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError
from tenant.conftest import TenantFixture

from .support import extracted, find, path

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.index_integration]


async def test_foreign_candidates_cannot_change_authorized_top_k_or_counts(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    local = await extracted(api, indexing, b"Authorized pump policy inspection.\n")
    assert (await api.post(path(indexing, local), headers=await headers(api))).status_code == 201
    before = (await find(api, indexing, "pump", limit=1)).json()
    foreign = await extracted(api, indexing, ("pump " * 2500).encode(), space=2)
    assert (
        await api.post(path(indexing, foreign, 2), headers=await headers(api))
    ).status_code == 201
    assert (await find(api, indexing, "pump", limit=1)).json() == before
    with tenant_transaction(indexing.runtime, indexing.actors[0], indexing.spaces[0]) as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.chunks")).scalar_one() == 1
        assert (
            c.execute(
                text("SELECT body FROM evidoc.chunks WHERE document_id=:d"), {"d": foreign["id"]}
            ).all()
            == []
        )


@pytest.mark.parametrize(
    "context",
    [
        "missing",
        "empty",
        "malformed",
        "wrong_workspace",
        "wrong_actor",
        "wrong_session",
        "discovery",
    ],
)
async def test_new_tables_fail_closed_for_untrusted_context(
    indexing: TenantFixture, api: AsyncClient, context: str
) -> None:
    doc = await extracted(api, indexing)
    assert (await api.post(path(indexing, doc), headers=await headers(api))).status_code == 201
    with indexing.runtime.begin() as c:
        if context != "missing":
            set_context(c, indexing.actors[0], "workspace", indexing.spaces[0])
            changes = {
                "empty": ("app.workspace_id", ""),
                "malformed": ("app.workspace_id", "not-a-uuid"),
                "wrong_workspace": ("app.workspace_id", str(indexing.spaces[1])),
                "wrong_actor": ("app.actor_id", str(uuid4())),
                "wrong_session": ("app.session_id", str(uuid4())),
                "discovery": ("app.access_mode", "discovery"),
            }
            k, v = changes[context]
            c.execute(text("SELECT set_config(:k,:v,true)"), {"k": k, "v": v})
        assert c.execute(text("SELECT body,terms FROM evidoc.chunks")).all() == []
        assert c.execute(text("SELECT id FROM evidoc.index_runs")).all() == []


@pytest.mark.parametrize(
    "command",
    [
        "DELETE FROM evidoc.chunks",
        "TRUNCATE evidoc.chunks",
        "DELETE FROM evidoc.index_runs",
        "TRUNCATE evidoc.index_runs",
        "ALTER TABLE evidoc.chunks ADD COLUMN bad integer",
        "SET ROLE evidoc_owner",
        "SET ROLE evidoc_cleanup_fn",
    ],
)
async def test_runtime_denies_privileged_commands(
    indexing: TenantFixture, api: AsyncClient, command: str
) -> None:
    with pytest.raises(DBAPIError), indexing.runtime.begin() as c:
        c.execute(text(command))


async def test_actual_new_relation_ownership_helpers_and_no_cleanup_payload_read(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    doc = await extracted(api, indexing)
    assert (await api.post(path(indexing, doc), headers=await headers(api))).status_code == 201
    with indexing.runtime.connect() as c:
        for table in ["index_runs", "chunks"]:
            assert c.execute(
                text(
                    "SELECT relrowsecurity,relforcerowsecurity,pg_get_userbyid(relowner) "
                    "FROM pg_class WHERE oid=CAST(:t AS regclass)"
                ),
                {"t": "evidoc." + table},
            ).one() == (True, True, "evidoc_owner")
        for function, security, owner in [
            ("index_source_live", False, "evidoc_owner"),
            ("index_complete", False, "evidoc_owner"),
            ("index_transition", False, "evidoc_owner"),
            ("index_capacity", True, "evidoc_cleanup_fn"),
        ]:
            assert c.execute(
                text(
                    "SELECT p.prosecdef,pg_get_userbyid(p.proowner),p.proconfig, "
                    "NOT EXISTS(SELECT 1 FROM aclexplode(COALESCE(p.proacl, "
                    "acldefault('f',p.proowner))) a WHERE a.grantee=0) "
                    "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                    "WHERE n.nspname='evidoc' AND p.proname=:name"
                ),
                {"name": function},
            ).one() == (security, owner, ["search_path=pg_catalog, pg_temp"], True)
        assert not c.execute(
            text("SELECT has_function_privilege(current_user,'evidoc.index_capacity()','EXECUTE')")
        ).scalar_one()
        indexes = (
            c.execute(
                text(
                    "SELECT indexdef FROM pg_indexes WHERE schemaname='evidoc' "
                    "AND tablename='chunks'"
                )
            )
            .scalars()
            .all()
        )
        assert any("USING gin (terms)" in definition for definition in indexes)
    for column in ["body", "terms", "sha256", "start_offset", "end_offset"]:
        with pytest.raises(DBAPIError), indexing.admin.begin() as c:
            c.execute(text("SET LOCAL ROLE evidoc_cleanup_fn"))
            c.execute(text("SELECT " + column + " FROM evidoc.chunks"))
    with indexing.admin.begin() as c:
        c.execute(text("SET LOCAL ROLE evidoc_owner"))
        assert c.execute(text("SELECT id FROM evidoc.chunks")).all() == []


async def test_published_chunks_and_run_cannot_be_rewritten(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    doc = await extracted(api, indexing)
    assert (await api.post(path(indexing, doc), headers=await headers(api))).status_code == 201
    with pytest.raises(DBAPIError), indexing.admin.begin() as c:
        c.execute(text("UPDATE evidoc.chunks SET body='tampered'"))
    with pytest.raises(DBAPIError), indexing.admin.begin() as c:
        c.execute(
            text("UPDATE evidoc.index_runs SET status='running',attempt_token=gen_random_uuid()")
        )
    with (
        pytest.raises(DBAPIError),
        tenant_transaction(indexing.runtime, indexing.actors[0], indexing.spaces[0]) as c,
    ):
        c.execute(text("UPDATE evidoc.chunks SET body='tampered'"))


@pytest.mark.parametrize(
    "payload",
    [
        {"query": ""},
        {"query": "x" * 257},
        {"query": "x " * 33},
        {"query": "bad\nquery"},
        {"query": "pump", "limit": 11},
        {"query": "pump", "limit": 0},
        {"query": "pump", "actor_id": str(uuid4())},
        {"query": ["pump"]},
    ],
)
async def test_query_body_limits_and_extra_fields(
    indexing: TenantFixture, api: AsyncClient, payload: dict[str, object]
) -> None:
    url = f"/api/v1/workspaces/{indexing.spaces[0]}/search"
    assert (
        await api.post(url, json=payload, headers=await headers(api, mime="application/json"))
    ).status_code == 422


@pytest.mark.parametrize(
    "query", ["  ", "the and or", "unknownword", "'; SELECT body FROM evidoc.chunks --"]
)
async def test_empty_stopwords_no_match_and_sql_text_return_no_fabricated_results(
    indexing: TenantFixture, api: AsyncClient, query: str
) -> None:
    doc = await extracted(api, indexing)
    assert (await api.post(path(indexing, doc), headers=await headers(api))).status_code == 201
    result = await find(api, indexing, query)
    assert result.status_code == 200 and result.json()["items"] == []


async def test_stable_tie_ranking_and_pool_context_reset(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    doc = await extracted(api, indexing, ("repeat " * 450).encode())
    assert (await api.post(path(indexing, doc), headers=await headers(api))).status_code == 201
    first = (await find(api, indexing, "repeat", limit=10)).json()
    second = (await find(api, indexing, "repeat", limit=10)).json()
    assert first == second and len(first["items"]) >= 3
    tied = [i for i in first["items"] if i["score"] == first["items"][0]["score"]]
    assert [i["ordinal"] for i in tied] == sorted(i["ordinal"] for i in tied)
    with indexing.runtime.begin() as c:
        assert c.execute(text("SELECT body FROM evidoc.chunks")).all() == []
        assert not c.execute(text("SELECT current_setting('app.workspace_id',true)")).scalar_one()


@pytest.mark.parametrize("change", ["delete", "session", "membership"])
async def test_search_final_eligibility_denies_rows_changed_after_ranking(
    indexing: TenantFixture, api: AsyncClient, change: str
) -> None:
    from evidoc.documents.service import delete_document

    doc = await extracted(api, indexing, space=2)
    assert (await api.post(path(indexing, doc, 2), headers=await headers(api))).status_code == 201
    fired = False

    def alter(
        _c: object, _cur: object, statement: str, _params: object, _context: object, _many: bool
    ) -> None:
        nonlocal fired
        if not fired and "ts_rank_cd(ch.terms" in statement:
            fired = True
            if change == "delete":
                delete_document(
                    indexing.runtime,
                    indexing.actors[0],
                    indexing.spaces[2],
                    UUID(str(doc["id"])),
                    uuid4(),
                )
            elif change == "session":
                indexing.sql(
                    "UPDATE identity.auth_sessions SET revoked_at=statement_timestamp() "
                    "WHERE user_id=:u",
                    {"u": indexing.actors[0].user_id},
                )
            else:
                indexing.sql(
                    "UPDATE evidoc.memberships SET is_active=false,"
                    "revoked_at=statement_timestamp() "
                    "WHERE workspace_id=:w AND user_id=:u",
                    {"w": indexing.spaces[2], "u": indexing.actors[0].user_id},
                )

    # The source-deletion hook needs another connection while the search holds one.
    from evidoc.persistence.database import create_database_engine

    engine = create_database_engine(indexing.settings, pool_size=2)
    from evidoc.indexing.search import search

    event.listen(engine, "after_cursor_execute", alter)
    try:
        if change == "delete":
            result = search(engine, indexing.actors[0], indexing.spaces[2], "pump")
            assert result["items"] == []
        else:
            from evidoc.auth.errors import AuthFailure
            from evidoc.workspaces.context import WorkspaceFailure

            with pytest.raises((AuthFailure, WorkspaceFailure)):
                search(engine, indexing.actors[0], indexing.spaces[2], "pump")
        assert fired
    finally:
        event.remove(engine, "after_cursor_execute", alter)
        engine.dispose()


async def test_real_query_deadline_cancels_postgresql_and_pool_can_be_reused(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    from evidoc.indexing.chunking import IndexFailure
    from evidoc.indexing.search import search

    doc = await extracted(api, indexing)
    assert (await api.post(path(indexing, doc), headers=await headers(api))).status_code == 201

    def slow(
        _c: object, _cur: object, statement: str, parameters: object, _ctx: object, _many: bool
    ) -> tuple[str, object]:
        if "ts_rank_cd(ch.terms" in statement:
            statement = statement.replace(
                "CROSS JOIN query", "CROSS JOIN query CROSS JOIN (SELECT pg_sleep(2)) delayed"
            )
        return statement, parameters

    event.listen(indexing.runtime, "before_cursor_execute", slow, retval=True)
    try:
        with pytest.raises(IndexFailure) as stopped:
            search(indexing.runtime, indexing.actors[0], indexing.spaces[0], "pump")
        assert stopped.value.status == 503 and stopped.value.code == "query_deadline"
    finally:
        event.remove(indexing.runtime, "before_cursor_execute", slow)
    assert len((await find(api, indexing, "pump")).json()["items"]) == 1
    with indexing.runtime.connect() as c:
        assert c.execute(text("SHOW statement_timeout")).scalar_one() == "3s"
        assert c.execute(text("SELECT body FROM evidoc.chunks")).all() == []


async def test_search_and_index_csrf_origin_body_and_query_url_guards(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    doc = await extracted(api, indexing)
    h = await headers(api, mime="application/json")
    search_url = f"/api/v1/workspaces/{indexing.spaces[0]}/search"
    assert (
        await api.post(search_url, json={"query": "pump"}, headers={**h, "X-CSRF-Token": "invalid"})
    ).status_code == 403
    assert (
        await api.post(
            search_url, json={"query": "pump"}, headers={**h, "Origin": "https://foreign.invalid"}
        )
    ).status_code == 403
    assert (
        await api.post(search_url + "?query=private", json={"query": "pump"}, headers=h)
    ).status_code == 400
    assert (await api.post(search_url, content=b"x" * 4097, headers=h)).status_code == 413
    assert (await api.post(search_url, content=b"not JSON", headers=h)).status_code == 422
    assert (await api.post(path(indexing, doc), content=b"body", headers=h)).status_code == 413
    api.cookies.clear()
    assert (await api.post(search_url, json={"query": "pump"}, headers=h)).status_code == 401


async def test_broad_search_ranks_a_near_limit_source_within_sql_deadline(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    source = ("Record: airfield service instructions. " * 26000)[:962500]
    local = await extracted(api, indexing, source.encode())
    assert (await api.post(path(indexing, local), headers=await headers(api))).status_code == 201
    foreign = await extracted(api, indexing, b"record " * 140, space=2)
    assert (
        await api.post(path(indexing, foreign, 2), headers=await headers(api))
    ).status_code == 201

    response = await find(api, indexing, "record", limit=10)
    assert response.status_code == 200
    hits = response.json()["items"]
    assert len(hits) == 10 and len({item["chunk_id"] for item in hits}) == 10
    for hit in hits:
        assert hit["document_id"] == local["id"]
        assert hit["text"] == source[hit["start"] : hit["end"]]
    assert [(item["score"], -item["ordinal"]) for item in hits] == sorted(
        [(item["score"], -item["ordinal"]) for item in hits], reverse=True
    )

    from evidoc.documents.service import delete_document

    delete_document(
        indexing.runtime, indexing.actors[0], indexing.spaces[0], UUID(str(local["id"])), uuid4()
    )
    response = await find(api, indexing, "record", limit=10)
    assert response.status_code == 200 and response.json()["items"] == []

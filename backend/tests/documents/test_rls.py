from uuid import UUID, uuid4

import pytest
from evidoc.auth.context import Actor
from evidoc.documents.service import finish_upload
from evidoc.workspaces.context import set_context, tenant_transaction
from httpx2 import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from tenant.conftest import TenantFixture

from .support import headers, route, store, upload

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.document_integration]
TABLES = ("documents", "document_versions", "document_operations")


async def test_actual_role_catalog_force_rls_function_ownership_and_no_public_acls(
    documents: TenantFixture, api: AsyncClient
) -> None:
    assert (await upload(api, documents)).status_code == 201
    with documents.runtime.connect() as c:
        assert c.execute(text("SELECT current_user,session_user")).one() == (
            "evidoc_runtime",
            "evidoc_runtime",
        )
        for table in TABLES:
            r = c.execute(
                text(
                    "SELECT relrowsecurity,relforcerowsecurity,pg_get_userbyid(relowne"
                    "r) FROM pg_class WHERE oid=CAST(:t AS regclass)"
                ),
                {"t": "evidoc." + table},
            ).one()
            assert r == (True, True, "evidoc_owner")
            assert c.execute(text("SELECT count(*) FROM evidoc." + table)).scalar_one() == 0
        flags = c.execute(
            text(
                "SELECT rolcanlogin,rolsuper,rolbypassrls,rolcreatedb,rolcreaterol"
                "e,rolreplication,rolinherit FROM pg_roles WHERE rolname='evidoc_c"
                "leanup_fn'"
            )
        ).one()
        assert not any(flags)
        for role in ("evidoc_owner", "evidoc_migrator", "evidoc_cleanup_fn", "evidoc_policy_fn"):
            assert (
                c.execute(
                    text("SELECT pg_has_role(current_user,:r,'MEMBER')"), {"r": role}
                ).scalar_one()
                is False
            )
        for fn, owner in (
            ("logical_delete_document", "evidoc_cleanup_fn"),
            ("document_write_ok", "evidoc_policy_fn"),
        ):
            row = c.execute(
                text(
                    "SELECT pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,NOT EX"
                    "ISTS(SELECT 1 FROM aclexplode(COALESCE(p.proacl,acldefault('f',p."
                    "proowner))) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE') F"
                    "ROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n"
                    ".nspname='evidoc' AND p.proname=:fn"
                ),
                {"fn": fn},
            ).one()
            assert row == (owner, True, ["search_path=pg_catalog, pg_temp"], True)
        assert (
            c.execute(
                text("SELECT has_schema_privilege('evidoc_cleanup_fn','evidoc','CREATE')")
            ).scalar_one()
            is False
        )


@pytest.mark.parametrize(
    "context",
    ["absent", "empty", "malformed", "foreign", "unknown", "actor_session_mismatch", "discovery"],
)
async def test_missing_invalid_or_unscoped_context_returns_no_document_rows(
    documents: TenantFixture, api: AsyncClient, context: str
) -> None:
    assert (await upload(api, documents)).status_code == 201
    with documents.runtime.begin() as c:
        if context != "absent":
            actor = documents.actors[0]
            wid = documents.spaces[0]
            if context == "foreign":
                wid = documents.spaces[1]
            if context == "unknown":
                wid = uuid4()
            if context == "actor_session_mismatch":
                actor = Actor(actor.user_id, documents.actors[1].session_id)
            set_context(c, actor, "discovery" if context == "discovery" else "workspace", wid)
            if context in ("empty", "malformed"):
                c.execute(
                    text("SELECT set_config('app.workspace_id',:v,true)"),
                    {"v": "" if context == "empty" else "bad UUID"},
                )
        for table in TABLES:
            assert c.execute(text("SELECT count(*) FROM evidoc." + table)).scalar_one() == 0
        assert (
            c.execute(
                text("SELECT evidoc.logical_delete_document(:w,:d)"),
                {"w": documents.spaces[0], "d": uuid4()},
            ).scalar_one()
            is None
        )


async def test_cross_workspace_insert_with_check_and_composite_fk_fail(
    documents: TenantFixture, api: AsyncClient
) -> None:
    own = (await upload(api, documents)).json()
    other = (await upload(api, documents, space=2, body=b"Other")).json()
    with (
        pytest.raises(DBAPIError) as rejected,
        tenant_transaction(documents.runtime, documents.actors[0], documents.spaces[0]) as c,
    ):
        c.execute(
            text("INSERT INTO evidoc.documents(id,workspace_id,uploaded_by) VALUES (:d,:w,:u)"),
            {"d": uuid4(), "w": documents.spaces[2], "u": documents.actors[0].user_id},
        )
    assert getattr(rejected.value.orig, "sqlstate", None) == "42501"
    with (
        pytest.raises(DBAPIError) as wrong_fk,
        tenant_transaction(documents.runtime, documents.actors[0], documents.spaces[0]) as c,
    ):
        c.execute(
            text(
                "INSERT INTO evidoc.document_operations(workspace_id,actor_id,kind"
                ",key,document_id) VALUES (:w,:u,'upload',:k,:d)"
            ),
            {
                "w": documents.spaces[0],
                "u": documents.actors[0].user_id,
                "k": uuid4(),
                "d": UUID(other["id"]),
            },
        )
    assert getattr(wrong_fk.value.orig, "sqlstate", None) == "23503"
    # A current-version FK additionally includes its logical document, not merely its workspace.
    with documents.runtime.begin() as c:
        set_context(c, documents.actors[0], "workspace", documents.spaces[0])
        assert (
            c.execute(
                text("SELECT id FROM evidoc.document_versions WHERE id=:v"),
                {"v": other["version_id"]},
            ).first()
            is None
        )
        assert (
            c.execute(text("SELECT id FROM evidoc.documents WHERE id=:d"), {"d": own["id"]}).first()
            is not None
        )


@pytest.mark.parametrize(
    "command",
    [
        "DELETE FROM evidoc.documents",
        "TRUNCATE evidoc.document_versions",
        "SET ROLE evidoc_cleanup_fn",
        "SELECT * FROM identity.users",
        "ALTER TABLE evidoc.documents DISABLE ROW LEVEL SECURITY",
    ],
)
async def test_runtime_prohibited_direct_access_and_escalation(
    documents: TenantFixture, command: str
) -> None:
    with pytest.raises(DBAPIError) as denied, documents.runtime.begin() as c:
        set_context(c, documents.actors[0], "workspace", documents.spaces[0])
        c.execute(text(command))
    assert getattr(denied.value.orig, "sqlstate", None) == "42501"


async def test_identity_role_cannot_read_any_document_table(documents: TenantFixture) -> None:
    for table in TABLES:
        with pytest.raises(DBAPIError) as denied, documents.identity.begin() as c:
            c.execute(text("SELECT * FROM evidoc." + table))
        assert getattr(denied.value.orig, "sqlstate", None) == "42501"


async def test_deleted_provenance_hidden_from_raw_runtime_and_immutable_columns_not_granted(
    documents: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, documents)).json()
    with (
        pytest.raises(DBAPIError),
        tenant_transaction(documents.runtime, documents.actors[0], documents.spaces[0]) as c,
    ):
        c.execute(
            text("UPDATE evidoc.document_versions SET original_filename='changed.txt' WHERE id=:v"),
            {"v": doc["version_id"]},
        )
    assert (
        await api.delete(route(documents) + "/" + doc["id"], headers=await headers(api))
    ).status_code == 202
    with tenant_transaction(documents.runtime, documents.actors[0], documents.spaces[0]) as c:
        for table in ("documents", "document_versions"):
            assert c.execute(text("SELECT count(*) FROM evidoc." + table)).scalar_one() == 0
        assert (
            c.execute(
                text("SELECT evidoc.logical_delete_document(:w,:d)"),
                {"w": documents.spaces[0], "d": UUID(doc["id"])},
            ).scalar_one()
            is None
        )


async def test_cleanup_role_cannot_see_filenames_users_or_purge_live_version(
    documents: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, documents)).json()
    for query in (
        "SELECT original_filename FROM evidoc.document_versions",
        "SELECT uploaded_by FROM evidoc.documents",
        "SELECT * FROM identity.users",
    ):
        with pytest.raises(DBAPIError), documents.admin.begin() as c:
            c.execute(text("SET LOCAL ROLE evidoc_cleanup_fn"))
            c.execute(text(query))
    with pytest.raises(DBAPIError), documents.admin.begin() as c:
        c.execute(text("SET LOCAL ROLE evidoc_cleanup_fn"))
        c.execute(
            text(
                "UPDATE evidoc.document_versions SET status='purged',storage_key=N"
                "ULL,original_filename=NULL,content_type=NULL,byte_size=NULL,sha25"
                "6=NULL WHERE id=:v"
            ),
            {"v": doc["version_id"]},
        )
    with documents.admin.begin() as c:
        c.execute(text("SET LOCAL ROLE evidoc_owner"))
        assert c.execute(text("SELECT count(*) FROM evidoc.documents")).scalar_one() == 0


async def test_pool_reuse_after_success_failure_and_committed_context_is_empty(
    documents: TenantFixture, api: AsyncClient
) -> None:
    assert (await upload(api, documents)).status_code == 201
    with documents.runtime.begin() as c:
        set_context(c, documents.actors[0], "workspace", documents.spaces[0])
        assert c.execute(text("SELECT count(*) FROM evidoc.documents")).scalar_one() == 1
        c.execute(
            text("SELECT set_config('app.workspace_id',:w,false)"), {"w": str(documents.spaces[0])}
        )
    with documents.runtime.begin() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.documents")).scalar_one() == 0
    with (
        pytest.raises(RuntimeError),
        tenant_transaction(documents.runtime, documents.actors[0], documents.spaces[0]),
    ):
        raise RuntimeError("rollback")
    with documents.runtime.begin() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.document_versions")).scalar_one() == 0


async def test_concurrent_upload_reservation_rejects_overlap_and_explicit_retry_deduplicates(
    documents: TenantFixture, api: AsyncClient
) -> None:
    key = uuid4()
    storage = store(documents)
    try:
        with storage.locked(), storage.staging() as staged:
            staged.write(b"Concurrent")
            received = staged.finish()
            assert (await upload(api, documents, body=b"Concurrent", key=key)).status_code == 429
            result, created = finish_upload(
                documents.runtime,
                storage,
                documents.actors[0],
                documents.spaces[0],
                key,
                received,
                "source.txt",
                "text/plain",
            )
            assert created
        repeated = await upload(api, documents, body=b"Concurrent", key=key)
        assert repeated.status_code == 200 and repeated.json()["id"] == str(result.id)
    finally:
        storage.close()


async def test_immutable_version_trigger_still_denies_accidental_column_grant(
    documents: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, documents)).json()
    documents.sql("GRANT UPDATE(original_filename) ON evidoc.document_versions TO evidoc_runtime")
    try:
        with (
            pytest.raises(DBAPIError) as denied,
            tenant_transaction(documents.runtime, documents.actors[0], documents.spaces[0]) as c,
        ):
            c.execute(
                text(
                    "UPDATE evidoc.document_versions SET original_filename='tampered.txt' "
                    "WHERE id=:v"
                ),
                {"v": doc["version_id"]},
            )
        assert getattr(denied.value.orig, "sqlstate", None) == "23514"
    finally:
        documents.sql(
            "REVOKE UPDATE(original_filename) ON evidoc.document_versions FROM evidoc_runtime"
        )


async def test_lifecycle_trigger_prevents_privileged_fixture_resurrection(
    documents: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, documents)).json()
    assert (
        await api.delete(route(documents) + "/" + doc["id"], headers=await headers(api))
    ).status_code == 202
    # A privileged fixture attempt proves immutable tombstones independently of visibility/grants.
    with pytest.raises(DBAPIError) as denied, documents.admin.begin() as c:
        c.execute(
            text("UPDATE evidoc.documents SET status='active',deleted_at=NULL WHERE id=:d"),
            {"d": doc["id"]},
        )
    assert getattr(denied.value.orig, "sqlstate", None) == "23514"

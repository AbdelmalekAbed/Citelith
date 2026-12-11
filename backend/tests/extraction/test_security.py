from uuid import uuid4

import pytest
from documents.support import blob, headers, root, upload
from evidoc.workspaces.context import set_context, tenant_transaction
from httpx2 import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from tenant.conftest import TenantFixture

from .test_pipeline import path

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.extraction_integration]


@pytest.mark.parametrize("selector", ["workspace", "document", "version", "status", "preview"])
async def test_foreign_source_identifiers_never_disclose_content(
    extraction: TenantFixture, api: AsyncClient, selector: str
) -> None:
    own = (await upload(api, extraction, body=b"Own")).json()
    other = (await upload(api, extraction, body=b"FOREIGN PRIVATE", space=2)).json()
    assert (
        await api.post(path(extraction, other, 2), headers=await headers(api))
    ).status_code == 201
    url = path(extraction, other, 2)
    if selector == "workspace":
        url = url.replace(str(extraction.spaces[2]), str(extraction.spaces[1]))
    else:
        url = url.replace(str(extraction.spaces[2]), str(extraction.spaces[0]))
    if selector == "document":
        url = url.replace(str(other["id"]), str(own["id"]))
    if selector == "version":
        url = path(extraction, own).replace(str(own["version_id"]), str(other["version_id"]))
    response = (
        await api.get(url + ("/preview" if selector == "preview" else ""))
        if selector in ["status", "preview"]
        else await api.post(url, headers=await headers(api))
    )
    assert (
        response.status_code == 404
        and "FOREIGN" not in response.text
        and str(root(extraction)) not in response.text
    )


@pytest.mark.parametrize(
    "context",
    ["absent", "empty", "malformed", "foreign", "unknown", "session_mismatch", "discovery"],
)
async def test_missing_malformed_or_foreign_context_hides_runs_and_text(
    extraction: TenantFixture, api: AsyncClient, context: str
) -> None:
    doc = (await upload(api, extraction)).json()
    assert (await api.post(path(extraction, doc), headers=await headers(api))).status_code == 201
    with extraction.runtime.begin() as c:
        if context != "absent":
            set_context(
                c,
                extraction.actors[0],
                "discovery" if context == "discovery" else "workspace",
                extraction.spaces[1] if context == "foreign" else extraction.spaces[0],
            )
            name, value = "app.workspace_id", str(uuid4())
            if context == "empty":
                value = ""
            if context == "malformed":
                value = "malformed secret input"
            if context == "session_mismatch":
                name, value = "app.session_id", str(extraction.actors[1].session_id)
            if context in ["empty", "malformed", "unknown", "session_mismatch"]:
                c.execute(text("SELECT set_config(:n,:v,true)"), {"n": name, "v": value})
        assert c.execute(text("SELECT id FROM evidoc.ingestion_runs")).all() == []
        assert c.execute(text("SELECT canonical_text FROM evidoc.source_spans")).all() == []


@pytest.mark.parametrize(
    "command",
    [
        "DELETE FROM evidoc.source_spans",
        "TRUNCATE evidoc.ingestion_runs",
        "SET ROLE evidoc_cleanup_fn",
        "ALTER TABLE evidoc.source_spans DISABLE ROW LEVEL SECURITY",
        "UPDATE evidoc.source_spans SET canonical_text='changed'",
        "SELECT * FROM identity.users",
    ],
)
async def test_restricted_runtime_prohibited_processing_privileges(
    extraction: TenantFixture, command: str
) -> None:
    with (
        pytest.raises(DBAPIError) as denied,
        tenant_transaction(extraction.runtime, extraction.actors[0], extraction.spaces[0]) as c,
    ):
        c.execute(text(command))
    assert getattr(denied.value.orig, "sqlstate", None) == "42501"


async def test_forced_rls_helper_acls_and_cleanup_identity_has_no_text_select(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, extraction)).json()
    assert (await api.post(path(extraction, doc), headers=await headers(api))).status_code == 201
    with extraction.runtime.connect() as c:
        assert c.execute(text("SELECT current_user,session_user")).one() == (
            "evidoc_runtime",
            "evidoc_runtime",
        )
        for table in ["ingestion_runs", "source_spans"]:
            assert c.execute(
                text(
                    "SELECT relrowsecurity,relforcerowsecurity,pg_get_userbyid(relowner) "
                    "FROM pg_class WHERE oid=CAST(:t AS regclass)"
                ),
                {"t": "evidoc." + table},
            ).one() == (True, True, "evidoc_owner")
        functions = c.execute(
            text(
                "SELECT pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,NOT "
                "EXISTS(SELECT 1 FROM aclexplode(COALESCE(p.proacl,acldefault('f',"
                "p.proowner))) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE') "
                "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE "
                "n.nspname='evidoc' AND p.proname IN ('extraction_capacity',"
                "'extraction_source_fault')"
            )
        ).all()
        assert len(functions) == 2 and all(
            tuple(r) == ("evidoc_cleanup_fn", True, ["search_path=pg_catalog, pg_temp"], True)
            for r in functions
        )
        assert (
            c.execute(
                text(
                    "SELECT has_function_privilege('evidoc_runtime',"
                    "'evidoc.extraction_capacity()','EXECUTE')"
                )
            ).scalar_one()
            is False
        )
    for role in ["evidoc_cleanup_fn", "evidoc_identity"]:
        with pytest.raises(DBAPIError), extraction.admin.begin() as c:
            c.execute(text("SET LOCAL ROLE " + role))
            c.execute(text("SELECT canonical_text FROM evidoc.source_spans"))
    with extraction.admin.begin() as c:
        c.execute(text("SET LOCAL ROLE evidoc_owner"))
        assert c.execute(text("SELECT count(*) FROM evidoc.source_spans")).scalar_one() == 0
    pending = (await upload(api, extraction, body=b"Pending active source")).json()
    with extraction.admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO evidoc.ingestion_runs(id,workspace_id,document_id,version_id,"
                "source_generation,initiated_by,last_attempt_by,attempt_token,"
                "input_sha,started_at) "
                "VALUES (:r,:w,:d,:v,1,:u,:u,:t,:sha,statement_timestamp()-interval '2 minutes')"
            ),
            {
                "r": uuid4(),
                "w": extraction.spaces[0],
                "d": pending["id"],
                "v": pending["version_id"],
                "u": extraction.actors[0].user_id,
                "t": uuid4(),
                "sha": pending["sha256"],
            },
        )
    with pytest.raises(DBAPIError) as denied, extraction.admin.begin() as c:
        c.execute(text("SET LOCAL ROLE evidoc_cleanup_fn"))
        c.execute(
            text(
                "UPDATE evidoc.ingestion_runs SET status='purged',input_sha=NULL,"
                "attempt_token=NULL WHERE version_id=:v"
            ),
            {"v": pending["version_id"]},
        )
    assert getattr(denied.value.orig, "sqlstate", None) == "23514"


async def test_published_payload_and_provenance_immutable_even_if_column_grants_widen(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, extraction)).json()
    assert (await api.post(path(extraction, doc), headers=await headers(api))).status_code == 201
    extraction.sql("GRANT UPDATE(canonical_text) ON evidoc.source_spans TO evidoc_runtime")
    try:
        with tenant_transaction(
            extraction.runtime, extraction.actors[0], extraction.spaces[0]
        ) as c:
            assert (
                c.execute(text("UPDATE evidoc.source_spans SET canonical_text='changed'")).rowcount
                == 0
            )
        with pytest.raises(DBAPIError) as denied, extraction.admin.begin() as c:
            c.execute(text("UPDATE evidoc.source_spans SET canonical_text='changed'"))
        assert getattr(denied.value.orig, "sqlstate", None) == "23514"
    finally:
        extraction.sql("REVOKE UPDATE(canonical_text) ON evidoc.source_spans FROM evidoc_runtime")
    with tenant_transaction(extraction.runtime, extraction.actors[0], extraction.spaces[0]) as c:
        assert (
            c.execute(
                text(
                    "UPDATE evidoc.ingestion_runs SET status='running',attempt=attempt+1,"
                    "attempt_token=gen_random_uuid()"
                )
            ).rowcount
            == 0
        )
    with pytest.raises(DBAPIError), extraction.admin.begin() as c:
        c.execute(
            text(
                "UPDATE evidoc.ingestion_runs SET status='running',attempt=attempt+1,"
                "attempt_token=gen_random_uuid()"
            )
        )


@pytest.mark.parametrize("fault", ["missing", "checksum", "checked_buffer_changed"])
async def test_invalid_original_denies_old_extraction_and_never_substitutes_bytes(
    extraction: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    from evidoc.extraction import service

    doc = (await upload(api, extraction, body=b"Canonical source")).json()
    url = path(extraction, doc)
    assert (await api.post(url, headers=await headers(api))).status_code == 201
    file = root(extraction) / "objects" / blob(extraction, doc["id"]).hex
    if fault == "missing":
        file.unlink()
    elif fault == "checksum":
        file.write_bytes(b"X" * doc["byte_size"])
    else:
        from evidoc.documents.service import open_original

        real = open_original

        def changed(*args: object) -> object:
            result = real(*args)  # type: ignore[arg-type]
            file.write_bytes(b"X" * doc["byte_size"])
            return result

        monkeypatch.setattr(service, "open_original", changed)
    response = await api.post(url, headers=await headers(api))
    assert response.status_code == 503 and "Canonical source" not in response.text
    assert (await api.get(url)).status_code == 404
    with tenant_transaction(extraction.runtime, extraction.actors[0], extraction.spaces[0]) as c:
        assert c.execute(text("SELECT canonical_text FROM evidoc.source_spans")).all() == []


async def test_tenant_pool_reset_after_committed_context_and_failure(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, extraction)).json()
    assert (await api.post(path(extraction, doc), headers=await headers(api))).status_code == 201
    with extraction.runtime.begin() as c:
        set_context(c, extraction.actors[0], "workspace", extraction.spaces[0])
        assert c.execute(text("SELECT count(*) FROM evidoc.source_spans")).scalar_one() == 1
        c.execute(
            text("SELECT set_config('app.workspace_id',:w,false)"), {"w": str(extraction.spaces[0])}
        )
    with extraction.runtime.begin() as c:
        assert c.execute(text("SELECT canonical_text FROM evidoc.source_spans")).all() == []
    with (
        pytest.raises(RuntimeError),
        tenant_transaction(extraction.runtime, extraction.actors[0], extraction.spaces[0]),
    ):
        raise RuntimeError("rollback")
    with extraction.runtime.begin() as c:
        assert c.execute(text("SELECT id FROM evidoc.ingestion_runs")).all() == []


async def test_csrf_body_and_extra_selector_input_rejected(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, extraction)).json()
    url = path(extraction, doc)
    h = await headers(api)
    assert (await api.post(url, headers={**h, "X-CSRF-Token": "invalid"})).status_code == 403
    assert (
        await api.post(url, headers={**h, "Origin": "https://foreign.invalid"})
    ).status_code == 403
    assert (await api.post(url, content=b"unexpected", headers=h)).status_code == 422
    assert (await api.get(url + "?actor_id=private")).status_code == 400
    assert (await api.get(url + "/preview?storage_key=private")).status_code == 400
    api.cookies.clear()
    assert (await api.get(url)).status_code == 401

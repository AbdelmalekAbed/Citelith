from collections.abc import Callable
from contextlib import closing
from io import BytesIO
from uuid import UUID, uuid4

import pytest
from binary_samples import docx, pdf
from documents.support import headers, route, store, upload
from evidoc.documents.recovery import reconcile
from evidoc.documents.service import delete_document
from evidoc.parsing.contract import DOCX, PDF, Format, parse
from evidoc.workspaces.context import tenant_transaction
from extraction.test_pipeline import path
from httpx2 import AsyncClient, Response
from pypdf import PdfReader, PdfWriter
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError
from tenant.conftest import TenantFixture

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.binary_integration]


async def send(
    api: AsyncClient, fixture: TenantFixture, fmt: Format, raw: bytes, *, space: int = 0
) -> Response:
    return await api.post(
        route(fixture, space),
        content=raw,
        headers={
            **await headers(api),
            "Upload-Filename": "fiction." + fmt,
            "Content-Type": PDF if fmt == "pdf" else DOCX,
        },
    )


@pytest.mark.parametrize("fmt", ["pdf", "docx"])
async def test_original_roundtrip_profile_preview_replay_and_tenant_denial(
    binary: TenantFixture, api: AsyncClient, fmt: Format
) -> None:
    original = pdf("One page", "Second page") if fmt == "pdf" else docx()
    stored = await send(api, binary, fmt, original)
    assert stored.status_code == 201, stored.text
    doc = stored.json()
    url = path(binary, doc)
    source = await api.get(url.removesuffix("extraction") + "source")
    assert source.content == original
    assert source.headers["content-type"] == doc["content_type"]
    assert source.headers["content-disposition"].startswith("attachment;")
    assert "sandbox" in source.headers["content-security-policy"]
    assert (await api.get(url)).json()["extractor_name"] == "evidoc-" + fmt
    h = await headers(api)
    first = await api.post(url, headers=h)
    assert first.status_code == 201, first.text
    assert first.json()["line_count"] is None
    assert first.json()["input_sha"] == doc["sha256"]
    assert (await api.post(url, headers=h)).json() == first.json()
    preview = (await api.get(url + "/preview?limit=4")).json()
    assert preview["next_offset"] == 4
    assert preview["locations"][0]["text"] == ("One " if fmt == "pdf" else "Repè")
    assert preview["locations"][0]["kind"] == ("page" if fmt == "pdf" else "heading")
    assert "lines" not in preview
    assert "original_line_byte_start" not in preview["locations"][0]
    assert (await api.get(path(binary, doc, 1) + "/preview")).status_code == 404
    assert (await api.get(url.replace(doc["version_id"], str(uuid4())))).status_code == 404
    with binary.admin.connect() as connection:
        assert (
            connection.execute(text("SELECT count(*) FROM evidoc.source_spans")).scalar_one() == 1
        )
        assert connection.execute(
            text("SELECT byte_starts IS NULL AND byte_ends IS NULL FROM evidoc.source_spans")
        ).scalar_one()


async def test_pdf_with_blank_start_is_extracted_and_keeps_its_original_bytes(
    binary: TenantFixture, api: AsyncClient
) -> None:
    damaged = b"\n\n\n\n" + pdf("One page", "Second page")[:-4]
    stored = await send(api, binary, "pdf", damaged)
    assert stored.status_code == 201, stored.text
    url = path(binary, stored.json())
    assert (await api.get(url.removesuffix("extraction") + "source")).content == damaged
    extracted = await api.post(url, headers=await headers(api))
    assert extracted.status_code == 201, extracted.text
    assert extracted.json()["input_sha"] == stored.json()["sha256"]
    preview = (await api.get(url + "/preview")).json()
    assert [item["text"] for item in preview["locations"]] == ["One page\n", "Second page"]


def encrypted() -> bytes:
    writer = PdfWriter(clone_from=PdfReader(BytesIO(pdf("Fictional"))))
    writer.encrypt("fictional-fixture", algorithm="RC4-128")
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


@pytest.mark.parametrize("scenario", ["mismatch", "malformed", "encrypted", "archive", "dtd"])
async def test_rejected_upload_does_not_publish_rows_or_files(
    binary: TenantFixture, api: AsyncClient, scenario: str
) -> None:
    fmt: Format = "pdf" if scenario in {"mismatch", "malformed", "encrypted"} else "docx"
    sources: dict[str, Callable[[], bytes]] = {
        "mismatch": lambda: b"plain text",
        "malformed": lambda: b"%PDF-1.4\nbad\n%%EOF",
        "encrypted": encrypted,
        "archive": lambda: docx(extra={"../outside.xml": b"<x/>"}),
        "dtd": lambda: docx(dtd="<!DOCTYPE fiction>"),
    }
    raw = sources[scenario]()
    rejected = await send(api, binary, fmt, raw)
    assert rejected.status_code == 422
    expected_code = "encrypted_binary" if scenario == "encrypted" else "malformed_binary"
    assert rejected.json()["code"] == expected_code
    with binary.admin.connect() as connection:
        for table in ("documents", "document_versions", "ingestion_runs", "source_spans"):
            assert (
                connection.execute(text("SELECT count(*) FROM evidoc." + table)).scalar_one() == 0
            )
    with closing(store(binary)) as storage:
        assert storage.names("objects") == storage.names("staging") == []


@pytest.mark.parametrize("fmt", ["pdf", "docx"])
async def test_retained_unsupported_original_has_safe_failure_and_no_partial_content(
    binary: TenantFixture, api: AsyncClient, fmt: Format
) -> None:
    raw = (
        pdf("A valid page", "")
        if fmt == "pdf"
        else docx("<w:p><w:ins><w:r><w:t>revision</w:t></w:r></w:ins></w:p>")
    )
    stored = await send(api, binary, fmt, raw)
    assert stored.status_code == 201
    url = path(binary, stored.json())
    assert (await api.post(url, headers=await headers(api))).status_code == 422
    status = (await api.get(url)).json()
    assert status["error_code"] == (
        "pdf_text_coverage" if fmt == "pdf" else "unsupported_structure"
    )
    assert status["status"] == "failed"
    assert (await api.get(url + "/preview")).status_code == 404
    with binary.admin.connect() as connection:
        assert (
            connection.execute(text("SELECT count(*) FROM evidoc.source_spans")).scalar_one() == 0
        )


async def test_member_reads_binary_locators_but_cannot_extract(
    binary: TenantFixture, api: AsyncClient
) -> None:
    stored = await send(api, binary, "docx", docx(), space=2)
    assert stored.status_code == 201
    url = path(binary, stored.json(), 2)
    assert (await api.post(url, headers=await headers(api))).status_code == 201
    binary.sql(
        "UPDATE evidoc.memberships SET role='member' WHERE workspace_id=:w AND user_id=:u",
        {"w": binary.spaces[2], "u": binary.actors[0].user_id},
    )
    assert (await api.get(url + "/preview")).status_code == 200
    assert (await api.post(url, headers=await headers(api))).status_code == 403


@pytest.mark.parametrize("change", ["delete", "membership", "session", "role"])
async def test_real_parser_result_cannot_publish_after_source_or_authority_change(
    binary: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    from evidoc.extraction import service

    doc = (await send(api, binary, "pdf", pdf("Before change"), space=2)).json()
    real_parse = parse

    def change_after_parse(*args: object) -> object:
        parsed = real_parse(*args)  # type: ignore[arg-type]
        user = binary.actors[0].user_id
        workspace = binary.spaces[2]
        if change == "delete":
            delete_document(binary.runtime, binary.actors[0], workspace, UUID(doc["id"]), uuid4())
        elif change == "session":
            binary.sql(
                "UPDATE identity.auth_sessions SET revoked_at=statement_timestamp() "
                "WHERE user_id=:u",
                {"u": user},
            )
        else:
            update = (
                "is_active=false,revoked_at=statement_timestamp()"
                if change == "membership"
                else "role='member'"
            )
            binary.sql(
                "UPDATE evidoc.memberships SET " + update + " WHERE workspace_id=:w AND user_id=:u",
                {"w": workspace, "u": user},
            )
        return parsed

    monkeypatch.setattr(service, "parse", change_after_parse)
    rejected = await api.post(path(binary, doc, 2), headers=await headers(api))
    assert (
        rejected.status_code
        == {"delete": 404, "membership": 404, "session": 401, "role": 403}[change]
    )
    with binary.admin.connect() as connection:
        assert (
            connection.execute(text("SELECT count(*) FROM evidoc.source_spans")).scalar_one() == 0
        )


async def test_deletion_denies_raw_binary_locators_and_purge_preserves_other_document(
    binary: TenantFixture, api: AsyncClient
) -> None:
    target = (await send(api, binary, "docx", docx())).json()
    other = (await send(api, binary, "pdf", pdf("Retained"))).json()
    for doc in (target, other):
        assert (await api.post(path(binary, doc), headers=await headers(api))).status_code == 201
    with pytest.raises(DBAPIError), binary.admin.begin() as connection:
        connection.execute(text("SET LOCAL ROLE evidoc_cleanup_fn"))
        connection.execute(text("SELECT format_locators FROM evidoc.source_spans"))
    assert (
        await api.delete(route(binary) + "/" + target["id"], headers=await headers(api))
    ).status_code == 202
    url = path(binary, target)
    assert (await api.get(url)).status_code == 404
    assert (await api.get(url + "/preview")).status_code == 404
    with tenant_transaction(binary.runtime, binary.actors[0], binary.spaces[0]) as connection:
        assert (
            connection.execute(
                text(
                    "SELECT format_locators,canonical_text FROM evidoc.source_spans "
                    "WHERE document_id=:d"
                ),
                {"d": target["id"]},
            ).all()
            == []
        )

    def fail_after_unlink(
        _connection: object,
        _cursor: object,
        statement: str,
        _params: object,
        _context: object,
        _many: bool,
    ) -> None:
        if "UPDATE evidoc.document_versions SET status='purged'" in statement:
            raise RuntimeError("controlled purge interruption")

    with closing(store(binary)) as storage:
        event.listen(binary.admin, "after_cursor_execute", fail_after_unlink)
        try:
            with pytest.raises(RuntimeError, match="controlled purge interruption"):
                reconcile(binary.admin, storage)
            # Unlink happened. The SQL transaction rolled back and RLS still denies it.
            assert len(storage.names("objects")) == 1
            assert (await api.get(url + "/preview")).status_code == 404
        finally:
            event.remove(binary.admin, "after_cursor_execute", fail_after_unlink)
        assert reconcile(binary.admin, storage).extractions_purged == 1
        assert reconcile(binary.admin, storage).extractions_purged == 0
        assert len(storage.names("objects")) == 1
    with binary.admin.connect() as connection:
        assert connection.execute(
            text(
                "SELECT status,format_locators,canonical_text FROM evidoc.source_spans "
                "WHERE document_id=:d"
            ),
            {"d": target["id"]},
        ).one() == ("purged", None, None)
    assert (await api.get(path(binary, other) + "/preview")).status_code == 200


@pytest.mark.parametrize("mode", ["probe-spin", "probe-exit", "probe-output"])
async def test_real_child_failure_does_not_publish(
    binary: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    from evidoc.parsing import contract
    from evidoc.parsing.runner import run_child

    doc = (await send(api, binary, "pdf", pdf("Fictional"))).json()

    def fault(*args: object) -> bytes:
        return run_child(mode, b"", wall=0.35 if mode == "probe-spin" else 5)

    monkeypatch.setattr(contract, "run_child", fault)
    result = await api.post(path(binary, doc), headers=await headers(api))
    assert result.status_code == (422 if mode == "probe-output" else 503)
    assert result.json()["code"] == "extraction_unavailable"
    assert (await api.get(path(binary, doc))).json()["status"] == "failed"
    assert (await api.get(path(binary, doc) + "/preview")).status_code == 404


async def test_text_provenance_retains_original_byte_ranges(
    binary: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, binary, body=b"\xef\xbb\xbf\xc3\xa9\r\nB\rC\n")).json()
    result = await api.post(path(binary, doc), headers=await headers(api))
    assert result.status_code == 201
    assert result.json()["extractor_name"] == "evidoc-text" and result.json()["line_count"] == 4
    preview = (await api.get(path(binary, doc) + "/preview")).json()
    assert "locations" not in preview
    assert preview["lines"][1]["original_line_byte_start"] == 7
    assert preview["lines"][1]["original_line_byte_end"] == 9


async def test_cancellation_kills_real_child_and_releases_source_lock(
    binary: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import anyio
    from evidoc.parsing import contract
    from evidoc.parsing.runner import run_child

    doc = (await send(api, binary, "pdf", pdf("Cancellation"))).json()
    url = path(binary, doc)
    h = await headers(api)
    real = run_child

    def spin(mode: str, raw: bytes, cancelled: Callable[[], None]) -> bytes:
        return run_child("probe-spin", b"", cancelled)

    monkeypatch.setattr(contract, "run_child", spin)
    with anyio.move_on_after(0.5) as scope:
        await api.post(url, headers=h)
    assert scope.cancel_called
    state = (await api.get(url)).json()
    assert state["status"] == "failed" and state["error_code"] == "cancelled"
    assert (await api.get(url + "/preview")).status_code == 404
    monkeypatch.setattr(contract, "run_child", real)
    retry = await api.post(url, headers=await headers(api, key=UUID(h["Idempotency-Key"])))
    assert retry.status_code == 201 and retry.json()["id"] == state["id"]
    assert retry.json()["attempt"] == 2


async def test_untrusted_invalid_binary_ipc_cannot_publish_a_span(
    binary: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from evidoc.parsing import contract

    doc = (await send(api, binary, "pdf", pdf("Fictional"))).json()
    monkeypatch.setattr(contract, "run_child", lambda *a: b'{"parts":[["page",2,"Wrong"]]}')
    url = path(binary, doc)
    assert (await api.post(url, headers=await headers(api))).status_code == 503
    assert (await api.get(url)).json()["error_code"] == "parser_failed"
    assert (await api.get(url + "/preview")).status_code == 404

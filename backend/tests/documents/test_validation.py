import os
from collections.abc import AsyncIterator
from pathlib import Path
from uuid import uuid4

import pytest
from evidoc.documents.errors import DocumentFailure
from evidoc.storage.local import PrivateStorage
from httpx2 import AsyncClient
from starlette.requests import ClientDisconnect
from tenant.conftest import TenantFixture

from .support import headers, root, route, store, upload

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.document_integration]


@pytest.mark.parametrize(
    "name,mime,body,status",
    [
        ("../escape.txt", "text/plain", b"text", 422),
        ("..%2Fescape.txt", "text/plain", b"text", 422),
        ("C%3A%5Cescape.txt", "text/plain", b"text", 422),
        ("source%0D%0AHeader.txt", "text/plain", b"text", 422),
        (".hidden.txt", "text/plain", b"text", 422),
        ("%FF.txt", "text/plain", b"text", 422),
        ("space%20.txt", "text/plain", b"text", 201),
        ("source.pdf", "text/plain", b"text", 415),
        ("source.txt", "application/pdf", b"text", 415),
        ("source.txt", "text/markdown", b"text", 415),
        ("source.md", "text/html", b"<script>x</script>", 415),
        ("source.txt", "text/plain;charset=iso-8859-1", b"text", 415),
        ("source.txt", "text/plain", b"\xffbinary", 422),
        ("source.md", "text/markdown", b"\xc3", 422),
        ("source.txt", "text/plain", b"a\x00b", 422),
        ("source.txt", "text/plain", b"%PDF-1.7 pretend", 415),
        ("source.md", "text/markdown", b"PK\x03\x04binary", 422),
        ("source.txt", "text/plain", b"", 422),
        ("Fran%C3%A7ais.md", "text/markdown", b"# Safe bytes\n<script>x</script>", 201),
    ],
)
async def test_untrusted_names_mime_signatures_and_strict_text(
    documents: TenantFixture, api: AsyncClient, name: str, mime: str, body: bytes, status: int
) -> None:
    result = await upload(api, documents, name=name, mime=mime, body=body)
    assert result.status_code == status, result.text
    if status != 201:
        assert name not in result.text and "storage" not in result.text
    if root(documents).exists():
        assert list((root(documents) / "staging").iterdir()) == []


async def test_chunked_oversize_without_content_length_and_multibyte_boundaries(
    documents: TenantFixture, api: AsyncClient
) -> None:
    async def chunks() -> AsyncIterator[bytes]:
        yield b"a" * (2 * 1024 * 1024)
        yield b"b"

    result = await api.post(route(documents), content=chunks(), headers=await headers(api))
    assert result.status_code == 413
    assert list((root(documents) / "staging").iterdir()) == []

    async def unicode_chunks() -> AsyncIterator[bytes]:
        yield b"Fran\xc3"
        yield b"\xa7"

    assert (
        await api.post(route(documents), content=unicode_chunks(), headers=await headers(api))
    ).status_code == 201


async def test_declared_size_does_not_bypass_stream_limit(
    documents: TenantFixture, api: AsyncClient
) -> None:
    good = await headers(api)
    body = b"x" * (2 * 1024 * 1024 + 1)
    result = await api.post(route(documents), content=body, headers={**good, "Content-Length": "1"})
    assert result.status_code == 413
    assert list((root(documents) / "staging").iterdir()) == []


async def test_actual_partial_disconnect_cleans_stage_and_creates_no_metadata(
    documents: TenantFixture, api: AsyncClient
) -> None:
    async def broken() -> AsyncIterator[bytes]:
        yield b"partial original"
        raise ClientDisconnect()

    result = await api.post(route(documents), content=broken(), headers=await headers(api))
    assert result.status_code == 503
    assert list((root(documents) / "staging").iterdir()) == []
    assert (await api.get(route(documents))).json()["items"] == []


@pytest.mark.parametrize("attack", ["root", "directory", "file", "hardlink", "permissions"])
async def test_symlink_substitution_and_nonprivate_files_fail_closed(
    documents: TenantFixture, api: AsyncClient, tmp_path: Path, attack: str
) -> None:
    outside = tmp_path / "unrelated.txt"
    outside.write_bytes(b"Unrelated data")
    os.chmod(outside, 0o600)
    if attack == "root":
        root(documents).symlink_to(tmp_path, target_is_directory=True)
    else:
        storage = store(documents)
        storage.close()
        objects = root(documents) / "objects"
        if attack == "directory":
            objects.rmdir()
            objects.symlink_to(tmp_path, target_is_directory=True)
        elif attack == "file":
            (objects / uuid4().hex).symlink_to(outside)
        elif attack == "hardlink":
            os.link(outside, objects / uuid4().hex)
        else:
            os.chmod(objects, 0o755)
    result = await upload(api, documents)
    assert result.status_code == 503
    assert outside.read_bytes() == b"Unrelated data"
    assert str(outside) not in result.text


async def test_storage_budget_and_exclusive_temporary_reservation(
    documents: TenantFixture, api: AsyncClient
) -> None:
    storage = store(documents)
    try:
        with storage.locked(), storage.staging() as staged:
            staged.write(b"one active partial")
            assert (await upload(api, documents)).status_code == 429
        storage.budget = storage.limit - 1
        with storage.locked(), pytest.raises(DocumentFailure) as rejected, storage.staging():
            pass
        assert rejected.value.status == 429
        assert storage.names("staging") == []
    finally:
        storage.close()


async def test_storage_root_is_bound_to_one_database(
    documents: TenantFixture, api: AsyncClient
) -> None:
    assert (await upload(api, documents)).status_code == 201
    with pytest.raises(DocumentFailure):
        PrivateStorage(root(documents), 100, 10000, "evidoc")
    assert (await api.get(route(documents))).status_code == 200


async def test_partial_staging_write_failure_cleans_bytes_and_never_commits_metadata(
    documents: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from evidoc.storage.local import TextUpload

    actual = TextUpload.write

    def broken(self: TextUpload, chunk: bytes) -> None:
        actual(self, chunk)
        self.file.flush()
        raise OSError("injected disk write failure")

    monkeypatch.setattr(TextUpload, "write", broken)
    response = await upload(api, documents)
    assert response.status_code == 503 and "disk write" not in response.text
    assert list((root(documents) / "staging").iterdir()) == []
    assert list((root(documents) / "objects").iterdir()) == []
    assert (await api.get(route(documents))).json()["items"] == []

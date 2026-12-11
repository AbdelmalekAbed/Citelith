"""Bounded text-body upload and authenticated attachment routes; no static byte paths."""

import hashlib
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated, BinaryIO
from urllib.parse import quote, urlsplit
from uuid import UUID

import anyio
from fastapi import APIRouter, Depends, Header, Query, Request, Response
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import ClientDisconnect
from starlette.responses import StreamingResponse
from starlette.types import Receive, Scope, Send

from evidoc.api.workspaces import mutation_actor
from evidoc.auth.context import Actor
from evidoc.auth.dependencies import current_actor, resources
from evidoc.auth.errors import AuthFailure
from evidoc.core.config import Settings
from evidoc.documents.errors import DocumentFailure
from evidoc.documents.service import (
    Deletion,
    Document,
    DocumentPage,
    authorize_write,
    delete_document,
    finish_upload,
    get_document,
    list_documents,
    open_original,
    stream_original,
    upload_name,
)
from evidoc.parsing.contract import Format, format_for, validate_original
from evidoc.parsing.limits import ParseFailure
from evidoc.storage.local import PrivateStorage, StoredBytes, TextUpload


class OriginalResponse(StreamingResponse):
    """Own the descriptor even when ASGI send fails before the iterator starts."""

    def __init__(
        self,
        handle: BinaryIO,
        content: Iterator[bytes],
        *,
        headers: dict[str, str] | None = None,
        media_type: str = "text/plain; charset=utf-8",
    ) -> None:
        self.original = handle
        super().__init__(content, media_type=media_type, headers=headers)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self.original.close()


def document_guard(request: Request) -> None:
    if request.url.hostname != urlsplit(resources(request).policy.origin).hostname:
        raise AuthFailure(400)
    if request.url.query and (
        request.method != "GET" or not request.url.path.endswith("/documents")
    ):
        raise AuthFailure(400)
    if set(request.query_params) - {"limit", "after"}:
        raise AuthFailure(400)


@contextmanager
def storage_for(settings: Settings) -> Iterator[PrivateStorage]:
    storage = PrivateStorage(
        settings.document_storage_root,
        settings.document_max_bytes,
        settings.document_storage_budget,
        settings.db_name,
    )
    try:
        yield storage
    finally:
        storage.close()


router = APIRouter(
    prefix="/workspaces/{workspace_id}/documents",
    tags=["documents"],
    dependencies=[Depends(document_guard)],
)


def validate_staged(fmt: Format, staged: TextUpload, received: StoredBytes) -> None:
    staged.file.seek(0)
    raw = staged.file.read(received.size + 1)
    if len(raw) != received.size or hashlib.sha256(raw).hexdigest() != received.sha256:
        raise DocumentFailure(503)
    try:
        validate_original(fmt, raw, anyio.from_thread.check_cancelled)
    except ParseFailure as error:
        status = 503 if error.code.startswith("parser_") else 422
        raise DocumentFailure(status, code=error.code) from None


@router.post("", response_model=Document, status_code=201)
async def upload(
    request: Request,
    response: Response,
    workspace_id: UUID,
    actor: Annotated[Actor, Depends(mutation_actor)],
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
    filename: Annotated[str, Header(alias="Upload-Filename", max_length=1440)],
) -> Document:
    auth = resources(request)
    settings: Settings = request.app.state.settings
    await anyio.to_thread.run_sync(authorize_write, auth.business, actor, workspace_id)
    name, content_type = upload_name(filename, request.headers.get("content-type", ""))
    fmt = format_for(content_type)
    try:
        declared = int(request.headers.get("content-length", "0"))
    except ValueError:
        raise DocumentFailure(400) from None
    if not 0 <= declared <= settings.document_max_bytes:
        raise DocumentFailure(413)
    try:
        with (
            storage_for(settings) as storage,
            storage.locked(),
            storage.staging(binary=fmt is not None) as staged,
        ):
            with anyio.fail_after(30):
                async for chunk in request.stream():
                    await anyio.to_thread.run_sync(staged.write, chunk)
                received = await anyio.to_thread.run_sync(staged.finish)
                if fmt is not None:
                    await anyio.to_thread.run_sync(validate_staged, fmt, staged, received)
                result, created = await anyio.to_thread.run_sync(
                    finish_upload,
                    auth.business,
                    storage,
                    actor,
                    workspace_id,
                    key,
                    received,
                    name,
                    content_type,
                )
        response.status_code = 201 if created else 200
        return result
    except (OSError, SQLAlchemyError, ClientDisconnect, TimeoutError):
        raise DocumentFailure(503) from None


@router.get("", response_model=DocumentPage)
def listing(
    request: Request,
    workspace_id: UUID,
    actor: Annotated[Actor, Depends(current_actor)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    after: Annotated[UUID | None, Query()] = None,
) -> DocumentPage:
    return list_documents(resources(request).business, actor, workspace_id, limit, after)


@router.get("/{document_id}", response_model=Document)
def detail(
    request: Request,
    workspace_id: UUID,
    document_id: UUID,
    actor: Annotated[Actor, Depends(current_actor)],
) -> Document:
    return get_document(resources(request).business, actor, workspace_id, document_id)


@router.delete("/{document_id}", response_model=Deletion, status_code=202)
def deletion(
    request: Request,
    workspace_id: UUID,
    document_id: UUID,
    actor: Annotated[Actor, Depends(mutation_actor)],
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> Deletion:
    return delete_document(resources(request).business, actor, workspace_id, document_id, key)


@router.get("/{document_id}/versions/{version_id}/source")
def original(
    request: Request,
    workspace_id: UUID,
    document_id: UUID,
    version_id: UUID,
    actor: Annotated[Actor, Depends(current_actor)],
) -> StreamingResponse:
    if request.headers.get("range") is not None:
        # No partial-content shortcut: every new request still authenticates and authorizes.
        get_document(resources(request).business, actor, workspace_id, document_id)
        raise DocumentFailure(416)
    engine = resources(request).business
    try:
        with storage_for(request.app.state.settings) as storage:
            doc, handle = open_original(
                engine, storage, actor, workspace_id, document_id, version_id
            )
    except OSError:
        raise DocumentFailure(503) from None
    return OriginalResponse(
        handle,
        stream_original(engine, actor, workspace_id, doc, handle),
        media_type=doc.content_type
        if format_for(doc.content_type)
        else "text/plain; charset=utf-8",
        headers={
            "Content-Length": str(doc.byte_size),
            "Content-Disposition": "attachment; filename=\"document.txt\"; filename*=UTF-8''"
            + quote(doc.original_filename, safe=""),
            "Content-Security-Policy": "sandbox; default-src 'none'",
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Accept-Ranges": "none",
        },
    )

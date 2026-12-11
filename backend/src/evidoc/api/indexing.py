"""Explicit index publication and confidential-query workspace search."""

import json
from functools import partial
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

import anyio
from fastapi import APIRouter, Depends, Header, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from evidoc.api.documents import storage_for
from evidoc.api.workspaces import mutation_actor
from evidoc.auth.context import Actor
from evidoc.auth.dependencies import current_actor, resources
from evidoc.auth.errors import AuthFailure
from evidoc.indexing.chunking import IndexFailure
from evidoc.indexing.search import search
from evidoc.indexing.service import publish, status


def guard(request: Request) -> None:
    if request.url.hostname != urlsplit(resources(request).policy.origin).hostname:
        raise AuthFailure(400)
    if request.query_params:
        raise IndexFailure(400)


router = APIRouter(
    prefix="/workspaces/{workspace_id}", tags=["indexing"], dependencies=[Depends(guard)]
)


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    query: str = Field(min_length=1, max_length=256)
    limit: int = Field(default=5, ge=1, le=10)


async def body_bytes(request: Request, maximum: int) -> bytes:
    received = bytearray()
    with anyio.fail_after(3):
        async for part in request.stream():
            received.extend(part)
            if len(received) > maximum:
                raise IndexFailure(413)
    return bytes(received)


@router.get("/documents/{document_id}/versions/{version_id}/index")
def index_status(
    request: Request,
    workspace_id: UUID,
    document_id: UUID,
    version_id: UUID,
    actor: Annotated[Actor, Depends(current_actor)],
) -> dict[str, object]:
    return status(resources(request).business, actor, workspace_id, document_id, version_id)


@router.post("/documents/{document_id}/versions/{version_id}/index", status_code=201)
async def index_document(
    request: Request,
    response: Response,
    workspace_id: UUID,
    document_id: UUID,
    version_id: UUID,
    actor: Annotated[Actor, Depends(mutation_actor)],
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> dict[str, object]:
    try:
        if await body_bytes(request, 0):
            raise IndexFailure(422)
        with storage_for(request.app.state.settings) as storage, anyio.fail_after(10):
            result, created = await anyio.to_thread.run_sync(
                partial(
                    publish,
                    resources(request).business,
                    storage,
                    actor,
                    workspace_id,
                    document_id,
                    version_id,
                    key,
                    cancelled=anyio.from_thread.check_cancelled,
                )
            )
        response.status_code = 201 if created else 200
        return result
    except TimeoutError:
        raise IndexFailure(503, "deadline") from None


@router.post("/search")
async def search_workspace(
    request: Request,
    workspace_id: UUID,
    actor: Annotated[Actor, Depends(mutation_actor)],
) -> dict[str, object]:
    if request.headers.get("content-type", "").lower() != "application/json":
        raise IndexFailure(415)
    try:
        data = SearchRequest.model_validate(json.loads(await body_bytes(request, 4096)))
    except (ValidationError, ValueError, UnicodeError, RecursionError):
        raise IndexFailure(422, "invalid_query") from None
    except TimeoutError:
        raise IndexFailure(503, "query_deadline") from None
    return await anyio.to_thread.run_sync(
        partial(
            search,
            resources(request).business,
            actor,
            workspace_id,
            data.query,
            data.limit,
        )
    )

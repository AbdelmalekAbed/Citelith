"""Explicit version-scoped extraction; no background task or automatic upload processing."""

from functools import partial
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

import anyio
from fastapi import APIRouter, Depends, Header, Query, Request, Response

from evidoc.api.documents import storage_for
from evidoc.api.workspaces import mutation_actor
from evidoc.auth.context import Actor
from evidoc.auth.dependencies import current_actor, resources
from evidoc.auth.errors import AuthFailure
from evidoc.extraction.canonical import ExtractionFailure
from evidoc.extraction.service import Extraction, extract, preview, status


def guard(request: Request) -> None:
    if request.url.hostname != urlsplit(resources(request).policy.origin).hostname:
        raise AuthFailure(400)
    allowed = {"offset", "limit"} if request.url.path.endswith("/preview") else set()
    if set(request.query_params) - allowed:
        raise AuthFailure(400)


router = APIRouter(
    prefix="/workspaces/{workspace_id}/documents/{document_id}/versions/{version_id}/extraction",
    tags=["extraction"],
    dependencies=[Depends(guard)],
)


@router.post("", response_model=Extraction, status_code=201)
async def extraction(
    request: Request,
    response: Response,
    workspace_id: UUID,
    document_id: UUID,
    version_id: UUID,
    actor: Annotated[Actor, Depends(mutation_actor)],
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> Extraction:
    async for part in request.stream():
        if part:
            raise ExtractionFailure(422)
    auth = resources(request)
    try:
        with storage_for(request.app.state.settings) as storage, anyio.fail_after(10):
            result, created = await anyio.to_thread.run_sync(
                partial(
                    extract,
                    auth.business,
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
        raise ExtractionFailure(503, "deadline") from None


@router.get("", response_model=Extraction)
def extraction_status(
    request: Request,
    workspace_id: UUID,
    document_id: UUID,
    version_id: UUID,
    actor: Annotated[Actor, Depends(current_actor)],
) -> Extraction:
    return status(resources(request).business, actor, workspace_id, document_id, version_id)


@router.get("/preview")
def source_preview(
    request: Request,
    workspace_id: UUID,
    document_id: UUID,
    version_id: UUID,
    actor: Annotated[Actor, Depends(current_actor)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=4096)] = 1024,
    x_evidoc_chunk: Annotated[UUID | None, Header()] = None,
) -> dict[str, object]:
    with storage_for(request.app.state.settings) as storage:
        return preview(
            resources(request).business,
            storage,
            actor,
            workspace_id,
            document_id,
            version_id,
            offset,
            limit,
            x_evidoc_chunk,
        )

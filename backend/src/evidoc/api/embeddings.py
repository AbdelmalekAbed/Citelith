"""Explicit embedding requests and visible durable state."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request

from evidoc.api.indexing import body_bytes, guard
from evidoc.api.workspaces import mutation_actor
from evidoc.auth.context import Actor
from evidoc.auth.dependencies import current_actor, resources
from evidoc.embeddings.service import operate
from evidoc.indexing.chunking import IndexFailure

router = APIRouter(
    prefix="/workspaces/{workspace_id}/documents/{document_id}/versions/{version_id}/embeddings",
    tags=["embeddings"],
    dependencies=[Depends(guard)],
)


async def empty(request: Request) -> None:
    try:
        await body_bytes(request, 0)
    except TimeoutError:
        raise IndexFailure(503, "deadline") from None


@router.get("")
def status(
    request: Request,
    workspace_id: UUID,
    document_id: UUID,
    version_id: UUID,
    actor: Annotated[Actor, Depends(current_actor)],
) -> dict[str, object]:
    return operate(resources(request).business, actor, workspace_id, document_id, version_id)


@router.post("", status_code=202, dependencies=[Depends(empty)])
def enqueue(
    request: Request,
    workspace_id: UUID,
    document_id: UUID,
    version_id: UUID,
    actor: Annotated[Actor, Depends(mutation_actor)],
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> dict[str, object]:
    return operate(
        resources(request).business, actor, workspace_id, document_id, version_id, "enqueue", key
    )


@router.post("/retry", status_code=202, dependencies=[Depends(empty)])
def retry(
    request: Request,
    workspace_id: UUID,
    document_id: UUID,
    version_id: UUID,
    actor: Annotated[Actor, Depends(mutation_actor)],
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> dict[str, object]:
    return operate(
        resources(request).business, actor, workspace_id, document_id, version_id, "retry", key
    )


@router.post("/cancel", dependencies=[Depends(empty)])
def cancel(
    request: Request,
    workspace_id: UUID,
    document_id: UUID,
    version_id: UUID,
    actor: Annotated[Actor, Depends(mutation_actor)],
) -> dict[str, object]:
    return operate(
        resources(request).business, actor, workspace_id, document_id, version_id, "cancel"
    )

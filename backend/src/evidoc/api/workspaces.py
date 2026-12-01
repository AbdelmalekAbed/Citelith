"""Only create/discover/detail workspace routes; identity is always server-derived."""

from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from evidoc.auth.context import Actor
from evidoc.auth.csrf import csrf_matches, source_allowed
from evidoc.auth.dependencies import auth_request_guard, current_actor, resources
from evidoc.auth.errors import AuthFailure
from evidoc.auth.strategy import HashedSessionStrategy
from evidoc.workspaces.service import (
    PageQuery,
    Workspace,
    WorkspaceCreate,
    WorkspacePage,
    create_workspace,
    get_workspace,
    list_workspaces,
)


def workspace_guard(request: Request) -> None:
    if request.method == "POST":
        auth_request_guard(request)
    elif request.url.hostname != urlsplit(resources(request).policy.origin).hostname or (
        request.url.query and request.url.path != "/api/v1/workspaces"
    ):
        raise AuthFailure(400)


async def mutation_actor(
    request: Request, actor: Annotated[Actor, Depends(current_actor)]
) -> Actor:
    auth = resources(request)
    source_allowed(request, auth.policy)
    async with auth.sessions() as db:
        row = await HashedSessionStrategy(db).lookup(
            request.cookies.get(auth.policy.session_cookie)
        )
        if row is None or not csrf_matches(request.headers.get("x-csrf-token"), row.csrf_hash):
            raise AuthFailure(403)
    return actor


router = APIRouter(
    prefix="/workspaces", tags=["workspaces"], dependencies=[Depends(workspace_guard)]
)


@router.post("", response_model=Workspace, status_code=201)
def create(
    request: Request,
    response: Response,
    payload: WorkspaceCreate,
    actor: Annotated[Actor, Depends(mutation_actor)],
    key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> Workspace:
    result, created = create_workspace(resources(request).business, actor, payload, key)
    response.status_code = 201 if created else 200
    return result


@router.get("", response_model=WorkspacePage)
def listing(
    request: Request,
    actor: Annotated[Actor, Depends(current_actor)],
    page: Annotated[PageQuery, Query()],
) -> WorkspacePage:
    return list_workspaces(resources(request).business, actor, page)


@router.get("/{workspace_id}", response_model=Workspace)
def detail(
    request: Request, workspace_id: UUID, actor: Annotated[Actor, Depends(current_actor)]
) -> Workspace:
    return get_workspace(resources(request).business, actor, workspace_id)

"""Minimal real authentication API; no account/tenant administration endpoints."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from evidoc.auth.context import Actor, authenticated_transaction
from evidoc.auth.csrf import source_allowed
from evidoc.auth.dependencies import auth_request_guard, current_actor, resources

router = APIRouter(
    prefix="/auth", tags=["authentication"], dependencies=[Depends(auth_request_guard)]
)


class CsrfToken(BaseModel):
    csrf_token: str


class CurrentIdentity(BaseModel):
    id: UUID


@router.get("/csrf", response_model=CsrfToken)
async def csrf(request: Request) -> Response:
    auth = resources(request)
    source_allowed(request, auth.policy, required=False)
    token, handle = await auth.bootstrap(
        request.cookies.get(auth.policy.session_cookie),
        request.cookies.get(auth.policy.preauth_cookie),
    )
    response = JSONResponse({"csrf_token": token})
    if handle is not None:
        response.set_cookie(
            auth.policy.preauth_cookie,
            handle,
            max_age=600,
            path="/",
            secure=auth.policy.secure,
            httponly=True,
            samesite="lax",
        )
    return response


@router.post("/login", status_code=204)
async def login(
    request: Request,
    username: Annotated[str, Form(max_length=254)],
    password: Annotated[str, Form(min_length=1, max_length=1024)],
) -> Response:
    auth = resources(request)
    source_allowed(request, auth.policy)
    return await auth.login(
        username,
        password,
        request.cookies.get(auth.policy.preauth_cookie),
        request.headers.get("x-csrf-token"),
    )


@router.get("/me", response_model=CurrentIdentity)
def me(request: Request, actor: Annotated[Actor, Depends(current_actor)]) -> CurrentIdentity:
    with authenticated_transaction(resources(request).business, actor):
        identity = CurrentIdentity(id=actor.user_id)
    return identity


@router.post("/logout", status_code=204)
async def logout(request: Request) -> Response:
    auth = resources(request)
    source_allowed(request, auth.policy)
    return await auth.logout(
        request.cookies.get(auth.policy.session_cookie), request.headers.get("x-csrf-token")
    )

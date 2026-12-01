import anyio
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from evidoc.auth.dependencies import resources
from evidoc.auth.service import AuthResources
from evidoc.persistence.database import database_ready

router = APIRouter(prefix="/health", tags=["health"])


class Health(BaseModel):
    status: str


@router.get("/live", response_model=Health)
def live() -> Health:
    return Health(status="alive")


@router.get("/ready", response_model=Health, responses={503: {"description": "Not ready"}})
async def ready(request: Request) -> Health | JSONResponse:
    if await anyio.to_thread.run_sync(
        database_ready, request.app.state.database
    ) and await identity_ready(resources(request)):
        return Health(status="ready")
    return JSONResponse(status_code=503, content={"status": "not_ready"})


async def identity_ready(auth: AuthResources) -> bool:
    return await auth.ready()

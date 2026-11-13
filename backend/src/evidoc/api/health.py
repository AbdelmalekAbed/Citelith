from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from evidoc.persistence.database import database_ready

router = APIRouter(prefix="/health", tags=["health"])


class Health(BaseModel):
    status: str


@router.get("/live", response_model=Health)
def live() -> Health:
    return Health(status="alive")


@router.get("/ready", response_model=Health, responses={503: {"description": "Not ready"}})
def ready(request: Request) -> Health | JSONResponse:
    if database_ready(request.app.state.database):
        return Health(status="ready")
    return JSONResponse(status_code=503, content={"status": "not_ready"})

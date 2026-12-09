from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict

from app.envelope import success_body

router = APIRouter()


class HealthOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str


@router.get("/health")
def health(request: Request) -> JSONResponse:
    data = HealthOut(status="ok").model_dump()
    return JSONResponse(success_body(data, request.state.request_id))

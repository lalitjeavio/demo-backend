import math
import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from app.calculations import service
from app.calculations.schemas import CalculationCreate, CalculationOut, ListQuery, Pagination
from app.db import get_session
from app.envelope import success_body

router = APIRouter()

HTTP_CREATED = 201
HTTP_NO_CONTENT = 204


def _out(row: object) -> dict:
    return CalculationOut.model_validate(row).model_dump(mode="json", by_alias=True)


@router.post("/calculations")
def create_calculation(
    payload: CalculationCreate, request: Request, session: Annotated[Session, Depends(get_session)]
) -> JSONResponse:
    row = service.create_calculation(session, payload.expression)
    return JSONResponse(success_body(_out(row), request.state.request_id), status_code=HTTP_CREATED)


@router.get("/calculations")
def list_calculations(
    request: Request,
    query: Annotated[ListQuery, Query()],
    session: Annotated[Session, Depends(get_session)],
) -> JSONResponse:
    rows, total = service.list_calculations(session, query.page, query.page_size)
    pagination = Pagination(
        page=query.page,
        pageSize=query.page_size,
        totalItems=total,
        totalPages=math.ceil(total / query.page_size),
    )
    return JSONResponse(
        success_body([_out(row) for row in rows], request.state.request_id, pagination.model_dump())
    )


@router.delete("/calculations/{calculation_id}")
def delete_calculation(
    calculation_id: uuid.UUID, session: Annotated[Session, Depends(get_session)]
) -> Response:
    service.delete_calculation(session, calculation_id)
    return Response(status_code=HTTP_NO_CONTENT)


@router.delete("/calculations")
def clear_calculations(session: Annotated[Session, Depends(get_session)]) -> Response:
    service.clear_calculations(session)
    return Response(status_code=HTTP_NO_CONTENT)

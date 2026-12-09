import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from app.calculations.expression import format_decimal

MAX_EXPRESSION_LENGTH = 200
EXPRESSION_PATTERN = r"^[0-9.+\-*/%]+$"
DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100
MAX_PAGE = 1_000_000


class CalculationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    expression: str = Field(
        min_length=1, max_length=MAX_EXPRESSION_LENGTH, pattern=EXPRESSION_PATTERN
    )


class CalculationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, extra="forbid")

    id: uuid.UUID
    expression: str
    result: str
    created_at: datetime = Field(serialization_alias="createdAt")

    @field_validator("result", mode="before")
    @classmethod
    def _format_result(cls, value: Any) -> Any:
        return format_decimal(value) if isinstance(value, Decimal) else value

    @field_serializer("created_at")
    def _serialize_created_at(self, value: datetime) -> str:
        return value.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class Pagination(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: int
    pageSize: int
    totalItems: int
    totalPages: int


class ListQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    page: int = Field(default=1, ge=1, le=MAX_PAGE)
    page_size: int = Field(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE, alias="pageSize")

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, Index, Numeric, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

RESULT_PRECISION = 30
RESULT_SCALE = 10


class Calculation(Base):
    __tablename__ = "calculations"
    __table_args__ = (
        Index(
            "idx_calculations_created_at",
            text("created_at DESC"),
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    expression: Mapped[str] = mapped_column(Text)
    result: Mapped[Decimal] = mapped_column(Numeric(RESULT_PRECISION, RESULT_SCALE))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

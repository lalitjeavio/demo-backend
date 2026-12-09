import uuid
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.calculations.models import Calculation

COLUMNS = (
    Calculation.id,
    Calculation.expression,
    Calculation.result,
    Calculation.created_at,
)


def insert_calculation(session: Session, expression: str, result: Decimal) -> Calculation:
    row = Calculation(expression=expression, result=result)
    session.add(row)
    session.flush()
    session.refresh(row)
    return row


def list_active(session: Session, page: int, page_size: int) -> tuple[list[Calculation], int]:
    total = session.execute(
        select(func.count()).select_from(Calculation).where(Calculation.deleted_at.is_(None))
    ).scalar_one()
    rows = session.execute(
        select(*COLUMNS)
        .where(Calculation.deleted_at.is_(None))
        .order_by(Calculation.created_at.desc(), Calculation.id.desc())
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    return list(rows), total


def soft_delete(session: Session, calculation_id: uuid.UUID) -> bool:
    result = session.execute(
        update(Calculation)
        .where(Calculation.id == calculation_id, Calculation.deleted_at.is_(None))
        .values(deleted_at=func.now(), updated_at=func.now())
    )
    return result.rowcount > 0


def soft_delete_all(session: Session) -> int:
    result = session.execute(
        update(Calculation)
        .where(Calculation.deleted_at.is_(None))
        .values(deleted_at=func.now(), updated_at=func.now())
    )
    return result.rowcount

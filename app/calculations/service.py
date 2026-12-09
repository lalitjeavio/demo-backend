import logging
import uuid

from sqlalchemy.orm import Session

from app.calculations import repository
from app.calculations.expression import evaluate_expression
from app.calculations.models import Calculation
from app.errors import NotFoundError

logger = logging.getLogger("app.calculations")


def create_calculation(session: Session, expression: str) -> Calculation:
    result = evaluate_expression(expression)
    row = repository.insert_calculation(session, expression, result)
    session.commit()
    logger.info("calculation created", extra={"calculation_id": str(row.id)})
    return row


def list_calculations(session: Session, page: int, page_size: int) -> tuple[list[Calculation], int]:
    return repository.list_active(session, page, page_size)


def delete_calculation(session: Session, calculation_id: uuid.UUID) -> None:
    if not repository.soft_delete(session, calculation_id):
        raise NotFoundError()
    session.commit()
    logger.info("calculation deleted", extra={"calculation_id": str(calculation_id)})


def clear_calculations(session: Session) -> None:
    repository.soft_delete_all(session)
    session.commit()
    logger.info("history cleared")

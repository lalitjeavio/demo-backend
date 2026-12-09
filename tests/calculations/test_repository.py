import uuid
from datetime import UTC, datetime, timedelta

import sqlalchemy as sa

from app.calculations import repository
from app.db import create_session_factory


def read_row(engine, row_id):
    with engine.connect() as connection:
        return connection.execute(
            sa.text("SELECT deleted_at, updated_at FROM calculations WHERE id = :id"),
            {"id": row_id},
        ).one()


def test_soft_delete_sets_deleted_at_and_updated_at(db_engine, seed_calculation):
    old = datetime.now(UTC) - timedelta(days=1)
    row_id = seed_calculation("1+1", "2", created_at=old, updated_at=old)
    with create_session_factory(db_engine)() as session:
        assert repository.soft_delete(session, row_id) is True
        session.commit()
    deleted_at, updated_at = read_row(db_engine, row_id)
    assert deleted_at is not None
    assert updated_at > old


def test_soft_delete_returns_false_for_missing_or_deleted_row(db_engine, seed_calculation):
    deleted = seed_calculation("1+1", "2", deleted_at=datetime.now(UTC))
    with create_session_factory(db_engine)() as session:
        assert repository.soft_delete(session, uuid.uuid4()) is False
        assert repository.soft_delete(session, deleted) is False


def test_list_active_never_returns_deleted_rows_and_count_ignores_them(db_engine, seed_calculation):
    seed_calculation("1+1", "2")
    seed_calculation("2+2", "4", deleted_at=datetime.now(UTC))
    with create_session_factory(db_engine)() as session:
        rows, total = repository.list_active(session, 1, 20)
    assert [row.expression for row in rows] == ["1+1"] and total == 1

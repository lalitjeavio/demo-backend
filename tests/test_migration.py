import os
import subprocess
import sys
from pathlib import Path

import sqlalchemy as sa

from alembic import command
from tests.conftest import reset_schema


def test_upgrade_downgrade_upgrade_on_empty_database(db_engine, alembic_config):
    reset_schema(db_engine)
    try:
        command.upgrade(alembic_config, "head")
        assert "calculations" in sa.inspect(db_engine).get_table_names()
        command.downgrade(alembic_config, "base")
        assert "calculations" not in sa.inspect(db_engine).get_table_names()
        command.upgrade(alembic_config, "head")
        assert "calculations" in sa.inspect(db_engine).get_table_names()
    finally:
        reset_schema(db_engine)
        command.upgrade(alembic_config, "head")


def test_table_has_required_columns_and_partial_index(db_engine):
    columns = {c["name"]: c for c in sa.inspect(db_engine).get_columns("calculations")}
    assert set(columns) == {"id", "expression", "result", "created_at", "updated_at", "deleted_at"}
    assert columns["deleted_at"]["nullable"] is True
    assert columns["result"]["nullable"] is False
    with db_engine.connect() as connection:
        definition = connection.execute(
            sa.text(
                "SELECT indexdef FROM pg_indexes WHERE indexname = 'idx_calculations_created_at'"
            )
        ).scalar_one()
    assert "created_at DESC" in definition and "deleted_at IS NULL" in definition


def test_alembic_cli_works_from_repo_root(database_url, db_engine):
    script = Path(sys.executable).parent / "alembic"
    result = subprocess.run(
        [str(script), "current"],
        capture_output=True,
        text=True,
        env={**os.environ, "DATABASE_URL": database_url},
        check=False,
    )
    assert result.returncode == 0, result.stderr

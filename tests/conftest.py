import uuid
from datetime import UTC, datetime
from decimal import Decimal

import pytest
import sqlalchemy as sa
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_settings import BaseSettings, SettingsConfigDict

from alembic import command
from app.config import Settings
from app.main import create_app


class TestSettings(BaseSettings):
    __test__ = False
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    test_database_url: str


def reset_schema(engine: sa.Engine) -> None:
    with engine.begin() as connection:
        connection.execute(sa.text("DROP SCHEMA public CASCADE"))
        connection.execute(sa.text("CREATE SCHEMA public"))


def make_alembic_config(url: str) -> Config:
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    return config


@pytest.fixture(scope="session")
def database_url() -> str:
    return TestSettings().test_database_url


@pytest.fixture
def alembic_config(database_url) -> Config:
    return make_alembic_config(database_url)


@pytest.fixture(scope="session")
def db_engine(database_url):
    engine = sa.create_engine(database_url)
    reset_schema(engine)
    command.upgrade(make_alembic_config(database_url), "head")
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables(request):
    if "db_engine" in request.fixturenames:
        engine = request.getfixturevalue("db_engine")
        with engine.begin() as connection:
            connection.execute(sa.text("TRUNCATE calculations"))


@pytest.fixture
def seed_calculation(db_engine):
    def _seed(
        expression: str,
        result: str,
        created_at: datetime | None = None,
        deleted_at: datetime | None = None,
        updated_at: datetime | None = None,
    ) -> uuid.UUID:
        row_id = uuid.uuid4()
        created = created_at or datetime.now(UTC)
        with db_engine.begin() as connection:
            connection.execute(
                sa.text(
                    "INSERT INTO calculations "
                    "(id, expression, result, created_at, updated_at, deleted_at) "
                    "VALUES (:id, :expression, :result, :created_at, :updated_at, :deleted_at)"
                ),
                {
                    "id": row_id,
                    "expression": expression,
                    "result": Decimal(result),
                    "created_at": created,
                    "updated_at": updated_at or created,
                    "deleted_at": deleted_at,
                },
            )
        return row_id

    return _seed


@pytest.fixture
def count_rows(db_engine):
    def _count(include_deleted: bool = False) -> int:
        query = "SELECT count(*) FROM calculations"
        if not include_deleted:
            query += " WHERE deleted_at IS NULL"
        with db_engine.connect() as connection:
            return connection.execute(sa.text(query)).scalar_one()

    return _count


@pytest.fixture
def make_client(database_url, db_engine):
    def _make(**overrides) -> TestClient:
        values = {
            "database_url": database_url,
            "cors_allowed_origins": "http://localhost:5173",
            "rate_limit_per_minute": 1000,
        }
        values.update(overrides)
        settings = Settings(_env_file=None, **values)
        return TestClient(create_app(settings), raise_server_exceptions=False)

    return _make

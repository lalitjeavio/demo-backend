import pytest
from pydantic import ValidationError

from app.config import Settings

URL = "postgresql+psycopg://u:p@localhost/db"


def test_database_url_is_required(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_defaults():
    settings = Settings(_env_file=None, database_url=URL)
    assert settings.rate_limit_per_minute == 120
    assert settings.cors_origins == []
    assert settings.trusted_proxy_addresses == frozenset()
    assert settings.log_level == "INFO"


def test_comma_separated_lists_are_split_and_stripped():
    settings = Settings(
        _env_file=None,
        database_url=URL,
        cors_allowed_origins="http://a.test, http://b.test,",
        trusted_proxies="10.0.0.1 ,10.0.0.2",
    )
    assert settings.cors_origins == ["http://a.test", "http://b.test"]
    assert settings.trusted_proxy_addresses == frozenset({"10.0.0.1", "10.0.0.2"})


def test_rate_limit_must_be_positive():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url=URL, rate_limit_per_minute=0)

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_RATE_LIMIT_PER_MINUTE = 120


def _split(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    cors_allowed_origins: str = ""
    rate_limit_per_minute: int = Field(default=DEFAULT_RATE_LIMIT_PER_MINUTE, ge=1)
    trusted_proxies: str = ""
    log_level: str = "INFO"

    @property
    def cors_origins(self) -> list[str]:
        return _split(self.cors_allowed_origins)

    @property
    def trusted_proxy_addresses(self) -> frozenset[str]:
        return frozenset(_split(self.trusted_proxies))

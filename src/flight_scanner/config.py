from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="", case_sensitive=False)

    amadeus_client_id: str = Field(..., validation_alias="AMADEUS_CLIENT_ID")
    amadeus_client_secret: str = Field(..., validation_alias="AMADEUS_CLIENT_SECRET")
    base_url: str = Field("https://test.api.amadeus.com", validation_alias="AMADEUS_BASE_URL")
    request_timeout_s: float = 20.0
    poll_timeout_s: float = 20.0
    poll_base_delay_s: float = 1.0
    poll_max_delay_s: float = 4.0
    cache_db_path: str = Field("./cache.sqlite3", validation_alias="CACHE_DB_PATH")
    cache_ttl_seconds: int = 60 * 60 * 24 * 7


settings = Settings()

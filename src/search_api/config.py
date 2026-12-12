"""Settings from the environment (`SEARCH_API_` prefix, optional `.env`)."""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_DATABASE_URL = "postgresql://search:search@localhost:55432/search"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SEARCH_API_", env_file=".env", extra="ignore")

    # SecretStr: the URL carries the password, so it never shows up in a repr or log line.
    database_url: SecretStr = SecretStr(LOCAL_DATABASE_URL)
    database_timeout_s: float = 5.0
    # true → in-memory repositories and Fake adapters: no database, no network.
    use_fakes: bool = False
    # Database test lane: real Postgres with deterministic vectors.
    use_fake_embeddings: bool = False

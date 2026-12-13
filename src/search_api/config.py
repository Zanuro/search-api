"""Settings from the environment (`SEARCH_API_` prefix, optional `.env`)."""

import os
from typing import Annotated, Literal

from pydantic import Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

LOCAL_DATABASE_URL = "postgresql://search:search@localhost:55432/search"
# 12-CPU laptop: a 5k-word upload got no faster past 6 to 8 ONNX threads and slower at 12 (D-071).
MAX_DEFAULT_EMBEDDING_THREADS = 8


def default_embedding_threads(cpus: int | None = None) -> int:
    """The CPU count, capped. It cannot see a container's or a function's CPU quota (D-071)."""
    return min(cpus or os.cpu_count() or 1, MAX_DEFAULT_EMBEDDING_THREADS)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SEARCH_API_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    # SecretStr: the URL carries the password, so it never shows up in a repr or log line.
    database_url: SecretStr = SecretStr(LOCAL_DATABASE_URL)
    database_timeout_s: float = 5.0
    # true → in-memory repositories and Fake adapters: no database, no network.
    use_fakes: bool = False
    # Database test lane: real Postgres with deterministic vectors.
    use_fake_embeddings: bool = False
    api_keys: Annotated[tuple[SecretStr, ...], NoDecode] = ()
    # Per-key budgets in fixed windows, only when keys are configured (D-069).
    reads_per_minute: int = Field(default=60, gt=0)
    writes_per_minute: int = Field(default=30, gt=0)
    # Uploads beyond this many stored documents get a 409 (D-070), with or without keys.
    max_documents: int = Field(default=500, gt=0)
    # ONNX threads per embedding call. ONNX Runtime starts them all when the model loads.
    embedding_threads: int = Field(default_factory=default_embedding_threads, gt=0, le=64)
    query_cache_size: int = Field(default=128, ge=0, le=1024)
    local_qwen: bool = False
    cron_secret: SecretStr = SecretStr("")
    ollama_host: Literal["127.0.0.1", "host.docker.internal"] = "127.0.0.1"
    groq_api_key: SecretStr = SecretStr("")
    summary_model: str = Field(default="openai/gpt-oss-20b", pattern=r"^\S+$")
    summary_timeout_s: float = Field(default=5.0, gt=0, allow_inf_nan=False)
    summary_max_input_chars: int = Field(default=12_000, gt=0)

    @property
    def generation_timeout_s(self) -> float:
        if self.local_qwen and "summary_timeout_s" not in self.model_fields_set:
            return 30.0  # Allow a cold Ollama model load.
        return self.summary_timeout_s

    @field_validator("api_keys", mode="before")
    @classmethod
    def _split_keys(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(key.strip(" \t") for key in value.split(",")) if value.strip(" \t") else ()
        return value

    @field_validator("api_keys")
    @classmethod
    def _validate_keys(cls, keys: tuple[SecretStr, ...]) -> tuple[SecretStr, ...]:
        for key in keys:
            token = key.get_secret_value()
            if not token or not token.isascii() or not token.isprintable() or " " in token:
                raise ValueError("SEARCH_API_API_KEYS must contain nonempty ASCII tokens")
        return keys

    @field_validator("groq_api_key")
    @classmethod
    def _bearer_token(cls, value: SecretStr) -> SecretStr:
        token = value.get_secret_value().strip()
        if not token.isascii() or not token.isprintable() or " " in token:
            raise ValueError("SEARCH_API_GROQ_API_KEY must be an ASCII token")
        return SecretStr(token)


def load_settings() -> Settings:
    """Startup diagnostic shared by the API and its migration step."""
    try:
        return Settings()
    except ValidationError as exc:
        fields = ", ".join(f"SEARCH_API_{str(error['loc'][0]).upper()}" for error in exc.errors())
        raise SystemExit(f"Invalid configuration. Check {fields}.") from None

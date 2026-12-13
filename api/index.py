"""Production entry point. Local Uvicorn and Compose keep their optional auth."""

import os
from pathlib import Path

from psycopg import ProgrammingError
from psycopg.conninfo import conninfo_to_dict
from pydantic import SecretStr

from search_api.config import LOCAL_DATABASE_URL, load_settings
from search_api.factory import build_app

# A function gets 1 vCPU (2 on Performance), which the CPU count does not show (D-071).
VERCEL_EMBEDDING_THREADS = 2

settings = load_settings().model_copy(
    update={"cron_secret": SecretStr(os.getenv("CRON_SECRET", ""))}
)
if settings.local_qwen:
    raise SystemExit("Deployment requires SEARCH_API_LOCAL_QWEN=false.")
if "embedding_threads" not in settings.model_fields_set:
    settings = settings.model_copy(update={"embedding_threads": VERCEL_EMBEDDING_THREADS})
if not settings.api_keys:
    raise SystemExit("Deployment requires SEARCH_API_API_KEYS.")

database = settings.database_url.get_secret_value()
try:
    if database == LOCAL_DATABASE_URL or not conninfo_to_dict(database).get("host"):
        raise SystemExit("Deployment requires SEARCH_API_DATABASE_URL.")
except ProgrammingError:
    raise SystemExit("Invalid SEARCH_API_DATABASE_URL.") from None

model_dir = Path(__file__).resolve().parents[1] / "model"
if not (model_dir / "model_optimized.onnx").is_file():
    raise SystemExit("Deployment missing bundled model.")

app = build_app(settings, model_dir=model_dir)

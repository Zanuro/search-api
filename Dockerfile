# Two images from one file:
#   runtime — the API (compose `api`): prod deps only, migrates on start, then serves on :8000.
#   test    — the green gate (`make docker-test`): `make check && make test` in a clean container.
FROM python:3.12-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.12.3 /uv /uvx /bin/

ENV UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_LINK_MODE=copy \
    UV_NO_SYNC=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app


FROM base AS runtime

# Dependencies first (cached layer), project second.
COPY pyproject.toml uv.lock ./
RUN UV_COMPILE_BYTECODE=1 uv sync --locked --no-dev --no-install-project

# Prime the model cache during the build. The non-root worker only reads it.
ENV FASTEMBED_CACHE_PATH=/opt/fastembed
RUN python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5')" \
    && chmod -R a+rX /opt/fastembed
ENV HF_HUB_OFFLINE=1

# Project metadata needs the README only at install time.
COPY README.md ./
COPY src ./src
COPY migrations ./migrations
RUN uv sync --locked --no-dev \
    && useradd --system --no-create-home app
USER app

EXPOSE 8000
CMD ["sh", "-c", "python -m search_api.db.migrations && exec uvicorn search_api.factory:create_app_from_env --factory --no-access-log --host 0.0.0.0 --port 8000"]


FROM base AS test

RUN apt-get update \
    && apt-get install -y --no-install-recommends make \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml uv.lock ./
RUN UV_COMPILE_BYTECODE=1 uv sync --locked --no-install-project

COPY . .
RUN uv sync --locked

CMD ["sh", "-c", "make check && make test"]

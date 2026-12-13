#!/usr/bin/env bash
# A private, temporary PostgreSQL instance. Never use the application's database settings.
set -euo pipefail
cd "$(dirname "$0")/.."
unset DOCKER_HOST DOCKER_CONTEXT
[[ "$(docker context inspect --format '{{.Endpoints.docker.Host}}')" == unix://* ]] || exit 1
db=$(docker run --rm -d -e POSTGRES_USER=search -e POSTGRES_PASSWORD=search \
  -e POSTGRES_DB=search_scale --tmpfs /var/lib/postgresql/data:rw,size=1500m \
  -p 127.0.0.1::5432 pgvector/pgvector:pg17)
trap 'docker rm -f "$db" >/dev/null' EXIT
for attempt in {1..30}; do
    if docker exec "$db" pg_isready -h 127.0.0.1 -U search -d search_scale >/dev/null; then break; fi
    if [[ $attempt == 30 ]]; then
        echo 'benchmark database failed to start' >&2
        exit 1
    fi
    sleep 1
done
binding=$(docker port "$db" 5432/tcp)
[[ "$binding" == 127.0.0.1:* ]]
module=evals.scale
if [[ ${1:-} == imports ]]; then module=evals.imports; fi
uv run --locked python -m "$module" "${binding##*:}"

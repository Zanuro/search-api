#!/usr/bin/env bash
# Isolate demo creates and teardown from existing databases, credentials and Compose projects.
set -euo pipefail
cd "$(dirname "$0")/.."
env -i HOME="$HOME" PATH="$PATH" bash -euo pipefail -s -- "$@" <<'DEMO'
if [[ $(docker context inspect --format '{{.Endpoints.docker.Host}}') != unix://* ]]; then
    echo 'demo: select a local Docker socket' >&2
    exit 1
fi
project="demo-$(openssl rand -hex 12)"
SEARCH_API_API_KEYS="$(openssl rand -hex 32)"
if [[ ${1:-} == record-local ]]; then SEARCH_API_API_KEYS=''; fi
export SEARCH_API_API_KEYS
demo_stack() {
    docker compose --env-file /dev/null -p "$project" -f compose.yaml -f tests/e2e/compose.yaml "$@"
}
clean_demo() {
    demo_stack --profile seed down --volumes
    if docker image inspect "$project:demo" >/dev/null 2>&1; then
        docker image rm "$project:demo" >/dev/null
    fi
}
trap clean_demo EXIT
demo_stack up -d --wait --build db api </dev/null
demo_stack --profile seed run --rm -T seed </dev/null | tail -1
binding=$(demo_stack port api 8000)
[[ "$binding" == 127.0.0.1:* ]]
export DEMO_LOCAL_PORT="${binding##*:}" DEMO_LOCAL_KEY="$SEARCH_API_API_KEYS"
if [[ ${1:-} == browser || ${1:-} == record || ${1:-} == record-local ]]; then
    uv run --no-project --with playwright==1.66.0 python -m playwright install chromium --only-shell </dev/null
    entry=scripts/playground.py
    if [[ $1 != browser ]]; then entry=scripts/record_demos.py; fi
    uv run --no-project --with playwright==1.66.0 python "$entry" "${@:2}" </dev/null
    exit 0
fi
uv run --locked pytest tests/e2e -q -m live --tb=short --log-disable=httpx
demo_stack exec -T db psql -U search -d search -Atc \
    "select count(*) from documents d join clients c on c.id=d.client_id
     where c.email='ash@example.org' and d.title='Orchid receipt'
       and length(d.summary)>0 and exists
       (select from document_chunks where document_id=d.id)" </dev/null | grep -qx 1
echo 'Verified the stored document, owner, summary and index.'
DEMO

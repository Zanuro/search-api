#!/usr/bin/env bash
# No inherited Compose overrides, live settings, local .env, or remote Docker host.
set -euo pipefail
cd "$(dirname "$0")/.."
env -i HOME="$HOME" PATH="$PATH" bash -euo pipefail <<'DRILL'
if [[ $(docker context inspect --format '{{.Endpoints.docker.Host}}') != unix://* ]]; then
    echo 'recovery: select a local Docker socket' >&2
    exit 1
fi

project="recovery-$(openssl rand -hex 12)"
OLD_KEY_GENERATION="$(openssl rand -hex 32)"
BAD_KEY_GENERATION="$(openssl rand -hex 32)"
NEW_KEY_GENERATION="$(openssl rand -hex 32)"
export OLD_KEY_GENERATION BAD_KEY_GENERATION NEW_KEY_GENERATION
stack() {
    docker compose --env-file /dev/null -p "$project" -f tests/recovery.yaml "$@"
}
trap 'stack down --volumes --rmi local' EXIT
stack build r1 drill </dev/null
stack run --rm -T drill
DRILL

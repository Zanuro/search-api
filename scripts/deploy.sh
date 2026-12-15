#!/usr/bin/env bash
set -euo pipefail

changes=$(git status --porcelain --untracked-files=normal)
if [[ -n "$changes" ]]; then
    echo "deploy: commit changes first (requires a clean tree)" >&2
    exit 1
fi

: "${SEARCH_API_DATABASE_URL:?deploy: export the direct Neon URL}"
: "${VERCEL_ORG_ID:?deploy: select the Vercel team}"
: "${VERCEL_PROJECT_ID:?deploy: select the existing Vercel project}"
: "${SEARCH_API_LIVE_KEY:?deploy: export the smoke test key}"
: "${SEARCH_API_LIVE_URL:?deploy: export the production origin}"
if [[ ! "$SEARCH_API_LIVE_URL" =~ ^https://[a-z0-9-]+\.vercel\.app$ ]]; then
    echo "deploy: expected SEARCH_API_LIVE_URL=https://<alias>.vercel.app" >&2
    exit 1
fi

for tool in jq shasum uv vercel; do
    command -v "$tool" >/dev/null || { echo "deploy: install $tool first" >&2; exit 1; }
done
commit=$(git rev-parse HEAD)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT

# Keep ignored local state, credentials and dev dependencies outside the upload.
git archive "$commit" api/index.py vercel.json .vercelignore src/search_api | tar -xf - -C "$stage"
mv "$stage/src/search_api" "$stage/search_api"
# Publish only the offline player and committed recordings as static assets.
mkdir -p "$stage/public/walkthroughs"
git archive "$commit:docs/demos" index.html '*.mp4' | tar -xf - -C "$stage/public/walkthroughs"
uv export --locked --no-dev --no-emit-project --no-hashes --no-annotate --no-header \
    > "$stage/requirements.txt"
echo 3.12 > "$stage/.python-version"

# Reuse fastembed's cache if the exact snapshot is present. Dereference its symlinks.
revision=aa8f8b060edb00e03bfdd08813a2949946c8ba55
cache=${FASTEMBED_CACHE_PATH:-${TMPDIR:-/tmp}/fastembed_cache}
snapshot="$cache/models--Qdrant--bge-small-en-v1.5-onnx-Q/snapshots/$revision"
files=(model_optimized.onnx config.json tokenizer.json tokenizer_config.json special_tokens_map.json)
if [[ ! -d "$snapshot" ]]; then
    uv run --locked hf download Qdrant/bge-small-en-v1.5-onnx-Q "${files[@]}" \
        --revision "$revision" --cache-dir "$cache"
fi
mkdir "$stage/model"
for file in "${files[@]}"; do
    cp -L "$snapshot/$file" "$stage/model/"
done
(cd "$stage/model" && shasum -a 256 -c -) < scripts/model.sha256

export SEARCH_API_LOCAL_QWEN=false SEARCH_API_USE_FAKES=false SEARCH_API_USE_FAKE_EMBEDDINGS=false SEARCH_API_GROQ_API_KEY=
make migrate
SEED_MODEL_DIR="$stage/model" make seed
unset SEARCH_API_DATABASE_URL
echo "deploy: releasing $commit"
deployment=$(cd "$stage" && vercel deploy --prod --yes --meta "commit=$commit")
# Inspect the immutable deployment URL. Never follow a redirect with the key.
vercel inspect "$deployment" --scope "$VERCEL_ORG_ID" --format json |
    jq -e --arg origin "$SEARCH_API_LIVE_URL" '
        .target == "production" and .readyState == "READY" and
        any(.aliases[]; ("https://" + .) == $origin)
    ' >/dev/null || { echo "deploy: production alias verification failed" >&2; exit 1; }
echo "deploy: verified $SEARCH_API_LIVE_URL on $deployment"
make test-live

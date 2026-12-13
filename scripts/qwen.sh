#!/usr/bin/env bash
# Install the Qwen build used for the financial document comparison (TASK-069).
set -euo pipefail
export OLLAMA_HOST=127.0.0.1:11434
if ! ollama list >/dev/null; then
    echo 'Start Ollama locally (ollama serve), then run make qwen again.' >&2
    exit 1
fi
sha=3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597
if ! ollama show nevis-qwen >/dev/null 2>&1; then
    mkdir -p build
    model=build/qwen.gguf
    url=https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/a06e946bb6b655725eafa393f4a9745d460374c9/Qwen3-4B-Instruct-2507-Q4_K_M.gguf
    downloaded=false
    if [[ ! -f $model ]]; then
        curl -fL --retry 3 "$url" -o "$model.part"
        mv "$model.part" "$model"
        downloaded=true
    fi
    printf '%s  %s\n' "$sha" "$model" | shasum -a 256 -c -
    printf 'FROM ./qwen.gguf\n' >build/qwen.Modelfile
    ollama create nevis-qwen -f build/qwen.Modelfile
    if [[ $downloaded == true ]]; then rm "$model"; fi
fi
if ! ollama show nevis-qwen --modelfile | grep -Eq "^FROM .*sha256[-:]${sha}$"; then
    echo 'The installed nevis-qwen model does not match the benchmark weights.' >&2
    exit 1
fi
echo 'Qwen ready. Set SEARCH_API_LOCAL_QWEN=true in .env and run make seed or make up.'

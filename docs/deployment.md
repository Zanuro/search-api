# Deployment

## Vercel embedding measurements

On 2026-12-12, a FastAPI probe on Vercel in `iad1` embedded `address proof` with
the production dependency set and no database calls. **Bundle the model** (D-041).
The function fits the [standard Python limit of 500 MB uncompressed](https://vercel.com/docs/functions/runtimes/python#controlling-what-gets-bundled)
and a new worker can load it without reaching Hugging Face.

| Model source | Uncompressed function files | First HTTP request | Python startup through first vector | Model load | Warm embed median (range) |
|---|---:|---:|---:|---:|---:|
| Bundled snapshot | 265.62 MB before optimization | 3.36 s | 1.14 s | 0.34 s | 17.04 ms (16.12–18.57), n=10 |
| Download to `/tmp` | 230.69 MB after optimization | 2.75 s | 1.78 s | 0.98 s | 17.58 ms (14.76–22.22), n=8 |

Vercel's build log reported 265.62 MB before it optimized the larger bundle.
The stages differ, so subtracting the rows would misstate the cost of the model.
The five snapshot files alone total 67,179,163 bytes. After optimization the
bundled function occupied 145,671,373 bytes in `/var/task`. A follow-up probe found
another 211,717,540 bytes of extracted packages in `/tmp/_vc_deps`. Adding both
directories would count the packaged dependencies twice. The download variant
kept its dependencies in `/var/task` (230,690,528 bytes including the probe) and
wrote 67,181,387 bytes to the model cache. Runtime counts sum regular file sizes,
excluding symlinks, with 1 MB = 1,000,000 bytes.

The first HTTP request was slower with the bundle even though model initialization
was faster. Each variant had just one first request from the client. This comparison
cannot predict tail latency. The full API and Neon's wake-up time still need the
live smoke test in TASK-019.

### Repeat the comparison

1. Use a disposable staging directory with Python 3.12 in `.python-version`.
   From the repo root, redirect
   `uv export --locked --no-dev --no-emit-project --no-hashes --no-annotate --no-header`
   to its `requirements.txt`. The previews ran Python 3.12.16 and fastembed 0.9.1.
2. Expose one fixed-query FastAPI handler in `api/index.py`, rewriting `/(.*)`
   to `/api/index.py`. Initialize one `TextEmbedding` per worker on first use,
   with `model_name="BAAI/bge-small-en-v1.5"`, `threads=2` and an empty cache
   under `/tmp`. For the bundled run, also set `local_files_only=True` and
   `specific_model_path` to a directory of regular files copied from
   [the pinned Qdrant snapshot](https://huggingface.co/Qdrant/bge-small-en-v1.5-onnx-Q/tree/aa8f8b060edb00e03bfdd08813a2949946c8ba55).
   Copy `model_optimized.onnx`, `config.json`, `tokenizer.json`,
   `tokenizer_config.json` and `special_tokens_map.json`, dereferencing cache
   symlinks. Omit the directory and both options for the download run.
3. Use an established project with preview protection. Verify the target with
   `vercel inspect` before testing. On a new project the first deployment was
   assigned production despite `--target preview`. We deleted it without querying
   it and used static 404 placeholders with `--skip-domain` to verify preview routing.
4. Call each protected preview sequentially 11 times. Record curl's `time_total`
   for the first 200. With `time.perf_counter()`, measure from module entry through
   the first vector, time the model constructor separately and time consumption of
   `query_embed("address proof")` on warm requests. Require 384 values and unit
   norm within 0.001. Group by worker ID. The download run switched workers on
   request 10, so its last two requests were excluded from the first-worker figures.
5. Measure disk usage separately after timing. Check the build log and count
   files where the runtime actually loads the packages. Remove each disposable
   deployment by ID and revoke any temporary automation credential. We verified
   zero deployments and zero bypass credentials remained after the spike.

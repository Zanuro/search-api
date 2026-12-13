"""Only the Vercel entry point requires explicit credentials."""

import runpy
import subprocess
from pathlib import Path

import pytest

ENTRY = Path("api/index.py").resolve()


def test_production_cannot_start_with_auth_disabled(monkeypatch):
    monkeypatch.setenv("SEARCH_API_API_KEYS", " ")
    monkeypatch.setenv("SEARCH_API_DATABASE_URL", "postgresql://test.invalid/demo")
    with pytest.raises(SystemExit, match="SEARCH_API_API_KEYS"):
        runpy.run_path(str(ENTRY))


@pytest.mark.parametrize("database", [None, "", "invalid-secret"])
def test_production_requires_configured_database(monkeypatch, database, tmp_path):
    monkeypatch.chdir(tmp_path)  # Ignore any developer .env file.
    monkeypatch.setenv("SEARCH_API_API_KEYS", "example")
    monkeypatch.delenv("SEARCH_API_DATABASE_URL", raising=False)
    if database is not None:
        monkeypatch.setenv("SEARCH_API_DATABASE_URL", database)
    with pytest.raises(SystemExit, match="SEARCH_API_DATABASE_URL") as exc:
        runpy.run_path(str(ENTRY))
    assert "invalid-secret" not in str(exc.value)


def test_deployment_requires_bundled_weights(monkeypatch, tmp_path):
    entry = tmp_path / "index.py"
    entry.write_bytes(ENTRY.read_bytes())
    monkeypatch.setenv("SEARCH_API_API_KEYS", "example")
    monkeypatch.setenv("SEARCH_API_DATABASE_URL", "postgresql://test.invalid/demo")
    with pytest.raises(SystemExit, match="model"):
        runpy.run_path(str(entry))


@pytest.mark.parametrize(("configured", "threads"), [(None, 2), ("1", 1), ("6", 6)])
def test_vercel_embeds_with_two_threads_unless_configured(
    monkeypatch, tmp_path, configured, threads
):
    # A Vercel function has 1 vCPU (2 on Performance) whatever CPU count it reports (D-071).
    (tmp_path / "api").mkdir()
    (tmp_path / "model").mkdir()
    (tmp_path / "model" / "model_optimized.onnx").write_bytes(b"")
    entry = tmp_path / "api" / "index.py"
    entry.write_bytes(ENTRY.read_bytes())
    monkeypatch.chdir(tmp_path)  # Ignore any developer .env file.
    monkeypatch.setenv("SEARCH_API_API_KEYS", "example")
    monkeypatch.setenv("SEARCH_API_DATABASE_URL", "postgresql://test.invalid/demo")
    monkeypatch.delenv("SEARCH_API_EMBEDDING_THREADS", raising=False)
    if configured is not None:
        monkeypatch.setenv("SEARCH_API_EMBEDDING_THREADS", configured)

    assert runpy.run_path(str(entry))["settings"].embedding_threads == threads


async def test_missing_local_model_cannot_fall_back_to_download(tmp_path):
    from search_api.config import Settings
    from search_api.domain.errors import EmbeddingUnavailable
    from search_api.factory import make_embedder

    embedder = make_embedder(
        Settings(use_fakes=False, use_fake_embeddings=False), model_dir=tmp_path
    )
    with pytest.raises(EmbeddingUnavailable):
        await embedder.query("address proof")


@pytest.mark.parametrize(
    ("status", "reason"), [("?? untracked", "clean"), ("", "SEARCH_API_DATABASE_URL")]
)
def test_deploy_preflight_stops_before_reaching_database_or_host(tmp_path, status, reason):
    git = tmp_path / "git"
    git.write_text(f"#!/bin/sh\necho '{status}'\n")
    git.chmod(0o700)
    result = subprocess.run(
        ["/bin/bash", "scripts/deploy.sh"],
        env={"PATH": str(tmp_path)},
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert reason in result.stderr


@pytest.mark.parametrize("url", ["http://demo.vercel.app", "https://demo.vercel.app.evil.test"])
def test_live_smoke_refuses_untrusted_urls(url):
    from tests.live.test_smoke import LiveSettings

    with pytest.raises(ValueError) as exc:
        LiveSettings(url=url, key="secret-example")
    assert "secret-example" not in str(exc.value)


def test_malformed_live_key_is_rejected_without_printing_header():
    from tests.live.test_smoke import LiveSettings

    with pytest.raises(ValueError) as exc:
        LiveSettings(url="https://demo.vercel.app", key="secret-example\n")
    assert "secret-example" not in str(exc.value)


def test_local_servers_disable_access_logs_that_would_include_client_searches() -> None:
    # Uvicorn's default access log includes the whole URL, including ?q=<email>.
    serve = subprocess.check_output(["make", "-n", "serve"], text=True)
    runtime = next(
        line
        for line in Path("Dockerfile").read_text().splitlines()
        if line.startswith("CMD") and "uvicorn " in line
    )
    for command in (serve, runtime):
        assert "--no-access-log" in command


def test_vercel_rejects_local_inference(monkeypatch):
    monkeypatch.setenv("SEARCH_API_LOCAL_QWEN", "true")
    with pytest.raises(SystemExit, match="SEARCH_API_LOCAL_QWEN"):
        runpy.run_path(str(ENTRY))

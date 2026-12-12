import json
import subprocess
from pathlib import Path

import pytest

from search_api.evals.golden import EvalError
from search_api.evals.judge.claude import MODEL, ClaudeJudge


def test_claude_reads_untrusted_stdin_without_tools_secrets_or_worktree(monkeypatch):
    monkeypatch.setenv("SEARCH_API_GROQ_API_KEY", "private")

    def run(command, **kwargs):
        assert MODEL in command
        assert "private" not in str(kwargs["env"])
        assert "untrusted" not in str(command)
        assert kwargs["input"] == "untrusted"
        assert not list(Path(kwargs["cwd"]).iterdir())
        assert 0 < kwargs["timeout"] <= 180
        assert command[command.index("--tools") + 1] == ""
        assert "--no-session-persistence" in command
        assert "--strict-mcp-config" in command
        raw = json.dumps(
            {"is_error": False, "modelUsage": {MODEL: {"outputTokens": 12}}, "result": "[]"}
        )
        return subprocess.CompletedProcess(command, 0, raw)

    monkeypatch.setattr(subprocess, "run", run)
    assert ClaudeJudge().score("rubric", "untrusted") == "[]"


@pytest.mark.parametrize(
    "reply",
    [
        FileNotFoundError("private"),
        subprocess.TimeoutExpired("private", 180),
        subprocess.CalledProcessError(1, "private"),
        "private",
        json.dumps(
            {"is_error": True, "modelUsage": {MODEL: {"outputTokens": 12}}, "result": "private"}
        ),
        json.dumps(
            {"is_error": False, "modelUsage": {"other": {"outputTokens": 10}}, "result": "private"}
        ),
        json.dumps(
            {"is_error": False, "modelUsage": {MODEL: {"outputTokens": 0}}, "result": "private"}
        ),
    ],
)
def test_unavailable_or_wrong_model_cannot_produce_a_score(monkeypatch, reply):
    def run(command, **kwargs):
        if isinstance(reply, Exception):
            raise reply
        return subprocess.CompletedProcess(command, 0, reply)

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(EvalError, match="Claude") as exc:
        ClaudeJudge().score("rubric", "request")
    assert "private" not in str(exc.value)


def test_only_explicit_test_settings_select_fake():
    from search_api.evals.judge.claude import make_judge

    assert make_judge(fake_reply="[]").score("", "") == "[]"
    assert isinstance(make_judge(), ClaudeJudge)

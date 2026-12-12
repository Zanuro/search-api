"""Single-turn, tool-free model inference using the local Claude CLI login."""

import os
import subprocess
from tempfile import TemporaryDirectory

from pydantic import BaseModel, Field, ValidationError

from search_api.evals.golden import EvalError
from search_api.evals.judge.scoring import FakeJudge, Judge

MODEL = "claude-opus-5-5"


class _Usage(BaseModel, strict=True):
    outputTokens: int = Field(gt=0)


class _Reply(BaseModel, strict=True):
    modelUsage: dict[str, _Usage]
    is_error: bool
    result: str


class ClaudeJudge:
    def score(self, rubric: str, request: str) -> str:
        command = [
            "claude",
            "--print",
            "--model",
            MODEL,
            "--system-prompt",
            rubric,
            "--output-format",
            "json",
            "--no-session-persistence",
            "--tools",
            "",
            "--strict-mcp-config",
            "--disable-slash-commands",
            "--setting-sources",
            "",
            "--max-turns",
            "1",
        ]
        env = {k: os.environ[k] for k in ("PATH", "HOME", "USER", "LANG") if k in os.environ}
        try:
            with TemporaryDirectory() as cwd:
                proc = subprocess.run(
                    command,
                    input=request,
                    cwd=cwd,
                    env=env,
                    timeout=180,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    check=True,
                    text=True,
                    encoding="utf-8",
                )
            reply = _Reply.model_validate_json(proc.stdout)
        except subprocess.TimeoutExpired:
            raise EvalError("Claude timed out") from None
        except (OSError, subprocess.CalledProcessError):
            raise EvalError("Claude unavailable: check CLI installation and login") from None
        except (ValidationError, UnicodeError):
            raise EvalError("invalid Claude reply") from None
        if reply.is_error or reply.modelUsage.keys() != {MODEL}:
            raise EvalError("Claude failed or returned an unexpected model")
        return reply.result


def make_judge(*, fake_reply: str | None = None) -> Judge:
    return FakeJudge(fake_reply) if fake_reply is not None else ClaudeJudge()

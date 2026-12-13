"""Local JSON chat, shared with the financial document benchmark."""

import json

import httpx

from search_api.summaries import SummaryResult, SummaryUnavailable
from search_api.summaries.generation import SYSTEM_PROMPT, GeneratedSummary


class OllamaSummarizer:
    def __init__(
        self,
        client: httpx.AsyncClient,
        *,
        model: str = "nevis-qwen",
        prompt: str = SYSTEM_PROMPT,
        port: int = 11434,
        host: str = "127.0.0.1",
        max_input_chars: int = 12000,
    ) -> None:
        self.client = client
        self.model = model
        self.prompt = prompt
        self.limit = max_input_chars
        self.url = f"http://{host}:{port}/api/chat"

    async def summarize(self, content: str) -> SummaryResult:
        try:
            response = await self.client.post(
                self.url,
                json={
                    "model": self.model,
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 384},
                    "messages": [
                        {"role": "system", "content": self.prompt},
                        {
                            "role": "user",
                            "content": json.dumps({"document": content[: self.limit]}),
                        },
                    ],
                },
            )
            response.raise_for_status()
            output = GeneratedSummary.model_validate_json(response.json()["message"]["content"])
        except httpx.HTTPStatusError as exc:
            raise SummaryUnavailable(f"HTTP {exc.response.status_code}") from exc
        except httpx.RequestError as exc:
            raise SummaryUnavailable("local inference unavailable") from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise SummaryUnavailable("invalid output") from exc
        return SummaryResult(summary=output.summary, tags=output.tags, source="llm")

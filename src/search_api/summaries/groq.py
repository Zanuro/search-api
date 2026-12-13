"""One chat completion per upload. Only the document body goes in the user message."""

import json

import httpx
from pydantic import BaseModel, Field, SecretStr, ValidationError

from search_api.summaries import SummaryResult, SummaryUnavailable
from search_api.summaries.generation import SYSTEM_PROMPT, GeneratedSummary

_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"


class _Message(BaseModel):
    content: str


class _Choice(BaseModel):
    message: _Message


class _Completion(BaseModel):
    choices: list[_Choice] = Field(min_length=1)


class GroqSummarizer:
    def __init__(
        self,
        client: httpx.AsyncClient,
        api_key: SecretStr,
        model: str,
        max_input_chars: int,
        *,
        system_prompt: str = SYSTEM_PROMPT,
    ) -> None:
        self._client = client
        self._key = api_key
        self._model = model
        self._limit = max_input_chars
        self._system_prompt = system_prompt

    async def summarize(self, content: str) -> SummaryResult:
        user = json.dumps({"document": content[: self._limit]}, ensure_ascii=False)
        try:
            response = await self._client.post(
                _ENDPOINT,
                headers={"Authorization": f"Bearer {self._key.get_secret_value()}"},
                json={
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": self._system_prompt},
                        {"role": "user", "content": user},
                    ],
                    "response_format": {"type": "json_object"},
                    "temperature": 0,
                },
            )
        except httpx.TimeoutException as exc:
            raise TimeoutError from exc
        except httpx.RequestError as exc:
            raise SummaryUnavailable("network error") from exc
        if not response.is_success:
            raise SummaryUnavailable(f"HTTP {response.status_code}")
        try:
            completion = _Completion.model_validate_json(response.content)
            output = GeneratedSummary.model_validate_json(completion.choices[0].message.content)
            return SummaryResult(summary=output.summary, source="llm", tags=output.tags)
        except ValidationError as exc:
            raise SummaryUnavailable("invalid output") from exc

import json

import httpx
import pytest

from evals import holdout, local_summaries


async def test_local_replay_uses_original_inputs_and_never_exports_generated_text():
    calls = []

    def respond(request):
        data = json.loads(request.content)
        assert request.url.host == "127.0.0.1"
        assert "authorization" not in request.headers
        assert data["format"] == "json" and data["options"]["temperature"] == 0
        calls.append(data["messages"])
        result = {"summary": "Private text. EUR 137 by 4 June 2027.", "tags": ["tax refund"]}
        return httpx.Response(200, json={"message": {"content": json.dumps(result)}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        rows = await local_summaries.replay(client, "qwen")
    assert len(rows) == len(calls) == 48 + 18
    assert {m[0]["content"] for m in calls} == set(holdout.PROMPTS.values())
    assert json.loads(calls[0][1]["content"]) == {"document": holdout.CASES["refund"].document}
    assert [r.prompt for r in rows if r.key == "refund"] == [
        "current",
        "revised",
        "revised",
        "current",
    ]
    assert rows[0].grade and rows[0].grade.facts and rows[0].grade.tags
    assert len({r.key for r in rows if r.dataset == "seed"}) == 18
    assert "Private text" not in repr(rows)
    for row in rows:
        encoded = row.model_dump_json(exclude_none=True)
        assert local_summaries.Measurement.model_validate_json(encoded) == row


@pytest.mark.parametrize("status", [200, 503])
async def test_invalid_or_unavailable_local_generations_stay_in_the_denominator(status):
    def respond(request):
        return httpx.Response(status, json={"message": {"content": "private text"}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        rows = await local_summaries.replay(client, "granite")
    assert len(rows) == 66
    assert all(r.error and r.grade is None for r in rows)
    assert "private text" not in repr(rows)


async def test_preload_uses_no_documents_and_reports_connection_failure_safely():
    def offline(request):
        assert request.url == "http://127.0.0.1:11689/api/chat"
        assert json.loads(request.content)["messages"] == []
        raise httpx.ConnectError("private connection details")

    async with httpx.AsyncClient(transport=httpx.MockTransport(offline)) as client:
        with pytest.raises(local_summaries.SummaryUnavailable, match="Ollama") as error:
            await local_summaries.preload(client, "nevis-granite", 11689)
        assert "private" not in str(error.value)


async def test_review_flags_keep_the_original_holdout_score_intact():
    def respond(request):
        result = {
            "summary": "Tenancy deposit of EUR 845 to be returned by 8 August 2027.",
            "tags": ["tenancy deposit", "proof of income"],
        }
        return httpx.Response(200, json={"message": {"content": json.dumps(result)}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        rows = await local_summaries.replay(client, "qwen")
    deposit = next(r for r in rows if r.key == "deposit")
    assert deposit.grade and deposit.grade.facts and deposit.grade.tags
    assert deposit.review == "unsupported income tag"
    sale = next(r for r in rows if r.key == "sr_sale")
    assert sale.grade is None and sale.review == "check sale price"


@pytest.mark.parametrize("price", ["EUR 1.2 million", "€1,200,000", "1 200 000 euros"])
def test_sale_price_review_recognises_common_formats(price):
    result = local_summaries.SummaryResult(summary=price, tags=["sale"], source="llm")
    assert local_summaries.review("sr_sale", result) is None

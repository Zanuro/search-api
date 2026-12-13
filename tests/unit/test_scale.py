"""The local benchmark must not report a fast error as a successful search."""

from uuid import UUID

import httpx
import pytest

from evals.scale import measure


async def test_timing_separates_failures_degraded_responses_and_wrong_hits():
    replies = iter(
        [
            httpx.Response(
                200,
                json=[
                    {
                        "type": "client",
                        "matched_terms": ["NevisWealth"],
                        "matched_fields": ["email"],
                        "score": 0.8,
                        "client": {
                            "id": "00000000-0000-0000-0000-000000000001",
                            "first_name": "John",
                            "last_name": "Doe",
                            "created_at": "2026-01-01T00:00:00Z",
                            "email": "john.doe@neviswealth.com",
                        },
                    }
                ],
            ),
            httpx.Response(200, json=[]),
            httpx.Response(503),
            httpx.Response(200, json={"hits": []}),
            httpx.Response(200, json=[], headers={"X-Search-Degraded": "semantic"}),
        ]
    )

    def handle(request):
        assert request.url.params["q"] == "NevisWealth"
        return next(replies)

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handle), base_url="http://test"
    ) as api:
        result = await measure(api, ["NevisWealth"] * 5, concurrency=2)
    assert result["samples"] == 5
    assert result["errors"] == {"wrong hits": 1, "503": 1, "degraded": 1, "schema": 1}
    assert result["ok"] == 1
    assert result["failures_by_query"] == {"NevisWealth": 4}
    attempts = result["all_requests_ms"]
    assert isinstance(attempts, dict) and attempts["p95_ms"] >= attempts["p50_ms"]


def test_nearest_rank_latency_counts_slow_tail_and_uses_milliseconds():
    from evals.scale import latency

    assert latency([1000.0, *range(1, 100)]) == {"p50_ms": 50, "p95_ms": 95, "p99_ms": 99}


def test_scale_documents_have_two_distinct_real_passages_per_owner():
    from evals.scale import synthetic_document

    first, second, third = [synthetic_document(i) for i in range(3)]
    assert first[1] == second[1] != third[1]
    assert len({first[0], second[0], third[0]}) == 3
    assert len({first[3], second[3], third[3]}) == 3


@pytest.mark.parametrize("fault", ["none", "overlap", "gap", "no cursor", "duplicate", "degraded"])
async def test_large_result_pages_must_reproduce_the_same_twenty_hits(fault):
    from evals.scale import verify_pages

    def hit(i):
        return {
            "type": "document",
            "matched_terms": ["ledger"],
            "matched_fields": ["title"],
            "highlight": "Ledger",
            "score": 0.9,
            "document": {
                "id": str(UUID(int=i + 1)),
                "client_id": str(UUID(int=100)),
                "owner_name": "Case North",
                "created_at": "2026-01-01T00:00:00Z",
                "title": f"Bond Ledger {i}",
                "content_preview": "Portfolio adjustment",
                "summary": "Portfolio adjustment",
            },
        }

    def handle(request):
        params = request.url.params
        assert params["q"] == "ledger"
        limit = int(params["limit"])
        offset = 0
        headers = {"X-Next-Cursor": "next"} if fault != "no cursor" else {}
        if "cursor" in params:
            assert params["cursor"] == "next"
            offset = {"overlap": 9, "gap": 11}.get(fault, 10)
            if fault == "degraded":
                headers["X-Search-Degraded"] = "semantic"
        return httpx.Response(
            200,
            headers=headers,
            json=[hit(0 if fault == "duplicate" else i) for i in range(offset, offset + limit)],
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handle), base_url="http://test"
    ) as api:
        if fault == "none":
            await verify_pages(api)
        else:
            with pytest.raises(RuntimeError, match="pagination"):
                await verify_pages(api)


def test_benchmark_checks_year_specific_search_at_each_size():
    from evals.scale import CASES, correct

    assert "2023 tax filing" in CASES
    assert not correct("2023 tax filing", [])

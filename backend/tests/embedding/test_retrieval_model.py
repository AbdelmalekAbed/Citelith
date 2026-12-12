"""Actual isolated model, restricted PostgreSQL and authenticated HTTP search."""

import asyncio
import json
import socket
from time import monotonic

import pytest
from documents.support import headers
from evidoc.embeddings.query_ipc import QueryError, address, get_vector
from httpx2 import AsyncClient
from tenant.conftest import TenantFixture

from .support import indexed
from .test_model import pinned_model as pinned_model
from .test_model import until_status, worker

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.retrieval_model]


async def test_real_semantic_hybrid_partial_coverage_unavailability_and_deletion(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    doc, url = await indexed(
        api, embedding, b"Visitors collect temporary badges from the east reception desk."
    )
    _, _ = await indexed(api, embedding, b"An unrelated unembedded pamphlet.")
    endpoint = f"/api/v1/workspaces/{embedding.spaces[0]}/search"
    request = await headers(api, mime="application/json")

    async def search(mode: str) -> tuple[int, dict[str, object]]:
        response = await api.post(
            endpoint,
            json={"query": "Where are temporary visitor passes collected?", "mode": mode},
            headers=request,
        )
        result: dict[str, object] = response.json()
        return response.status_code, result

    async with worker(embedding):
        assert (await api.post(url, headers=await headers(api))).status_code == 202
        await until_status(api, url, "succeeded")
        # The auth fixture rotates CSRF; keep the current authenticated token for both requests.
        request = await headers(api, mime="application/json")
        for mode in ("semantic", "hybrid"):
            response = await api.post(
                endpoint,
                json={"query": "visitor passes", "mode": mode},
                headers=request,
            )
            assert response.status_code == 200, response.text
            result = response.json()
            assert result["requested_mode"] == result["executed_mode"] == mode
            assert result["coverage"]["lexical_documents"] == 2
            assert result["coverage"]["semantic_documents"] == 1
            hit = result["items"][0]
            assert hit["document_id"] == doc["id"] and "east reception desk" in hit["text"]
            assert hit["representation"]["start"] == 0
            assert hit["representation"]["locations"][0]["kind"] == "line"
            assert all(key not in hit for key in ("embedding", "vector", "values"))
    for mode in ("semantic", "hybrid"):
        status, result = await search(mode)
        assert status == 503 and result["code"] == "model_unavailable" and "items" not in result
    assert (await search("lexical"))[0] == 200
    assert (
        await api.delete(url.split("/versions/")[0], headers=await headers(api))
    ).status_code == 202
    request = await headers(api, mime="application/json")
    status, result = await search("semantic")
    assert status == 200 and result["state"] == "no_semantic_index" and result["items"] == []


async def test_interactive_requests_are_isolated_and_worker_retains_progress(
    embedding: TenantFixture, api: AsyncClient
) -> None:
    notes = b"Record A!b?C:d#E;f/G.h!J?k:M#n;P/q.r!S?t:U#v;W/x.y!Z?\n"
    _, url = await indexed(api, embedding, notes * 2000)
    db = embedding.settings.db_name

    def query(value: str) -> tuple[float, ...]:
        return get_vector(db, value, monotonic() + 6, lambda: None).values

    async with worker(embedding) as parent:
        assert (await api.post(url, headers=await headers(api))).status_code == 202
        await until_status(api, url, "running")

        def unauthorized() -> None:
            with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as client:
                client.settimeout(4)
                client.connect(str(address(db)))
                now = monotonic()
                client.send(
                    json.dumps(
                        {
                            "id": "0" * 32,
                            "key": "0" * 64,
                            "query": "Fictional calibration",
                            "deadline": now + 3,
                            "started": now,
                        }
                    ).encode()
                )
                assert client.recv(16384) == b""

        await asyncio.to_thread(unauthorized)
        first, second = await asyncio.gather(
            asyncio.to_thread(query, "Where are badges issued?"),
            asyncio.to_thread(query, "Comment vérifier le niveau de carburant ?"),
        )
        assert len(first) == len(second) == 384 and first != second

        def cancel() -> None:
            raise RuntimeError("cancelled by caller")

        with pytest.raises(RuntimeError, match="cancelled by caller"):
            await asyncio.to_thread(
                get_vector, db, "Cancelled fictional query", monotonic() + 6, cancel
            )
        for _ in range(3):
            assert await asyncio.to_thread(query, "Where are badges issued?") == first
        progress = await until_status(api, url, "succeeded", attempts=500)
        assert progress["attempt"] == 1 and progress["completed_chunks"] == progress["total_chunks"]
        assert parent.poll() is None
    with pytest.raises(QueryError, match="model_unavailable"):
        query("No active model")

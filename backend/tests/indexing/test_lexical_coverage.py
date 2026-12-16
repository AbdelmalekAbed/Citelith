"""P3.3b lexical coverage profile on actual PostgreSQL.

Strict matches keep the original order and scores. Partial matches follow them.
These cases use only the `integration` marker. That keeps the separately reviewed
67-case `index_integration` gate unchanged.
"""

from typing import Any
from uuid import uuid4

import pytest
from documents.support import headers, route
from evidoc.indexing.profile import CONFIG, LEXICAL_PROFILE
from evidoc.indexing.search import lexical_rows
from evidoc.workspaces.context import tenant_transaction
from httpx2 import AsyncClient
from sqlalchemy import text
from tenant.conftest import TenantFixture

from .support import extracted, find, path

pytestmark = [pytest.mark.anyio, pytest.mark.integration]

# Exact lexical SQL of checkpoint 3da7068 (profile english-plain-ts_rank_cd32), kept verbatim
# as the strict-match reference.
ORIGINAL_SQL = """
WITH query AS (SELECT plainto_tsquery('pg_catalog.english',:query) AS q),
eligible_indexes AS MATERIALIZED (
 SELECT id FROM evidoc.index_runs
 WHERE workspace_id=:w AND status='succeeded' AND config_sha=:config
),
ranked AS MATERIALIZED (
 SELECT ch.id,ch.workspace_id,ch.document_id,ch.version_id,ch.extraction_id,ch.index_id,
  ch.ordinal,ch.start_offset,ch.end_offset,ch.body,ch.sha256,ch.span_id,ch.source_generation,
  ts_rank_cd(ch.terms,query.q,32) AS score
 FROM evidoc.chunks ch CROSS JOIN query
 WHERE ch.workspace_id=:w AND ch.index_id IN (SELECT id FROM eligible_indexes)
  AND ch.status='published' AND ch.terms @@ query.q AND numnode(query.q)>0
 ORDER BY score DESC,ch.document_id,ch.ordinal,ch.id LIMIT :limit
)
SELECT ranked.*,v.original_filename,v.content_type,sp.canonical_starts,
 sp.byte_starts,sp.byte_ends,sp.format_locators,ir.char_count
FROM ranked JOIN evidoc.source_spans sp ON sp.workspace_id=ranked.workspace_id
 AND sp.id=ranked.span_id
JOIN evidoc.ingestion_runs ir ON ir.workspace_id=ranked.workspace_id
 AND ir.id=ranked.extraction_id
JOIN evidoc.document_versions v ON v.workspace_id=ranked.workspace_id AND v.id=ranked.version_id
ORDER BY ranked.score DESC,ranked.document_id,ranked.ordinal,ranked.id
"""

SOURCES = [
    b"Harbor pump inspection policy.\n" * 70 + b"Closing depot notes.\n",
    b"Pump room log: pump pressure, pump valve and pump seals.\n" * 3,
    b"Quarterly inspection schedule for the depot.\n" * 4,
    b"Pump inspection once. Then unrelated ledger rows follow.\n" + b"Ledger row.\n" * 60,
    b"Alpha beta register entry AB-12 dated 2024-03-15, 12.5 kg.\n",
    b"Gamma gamma gamma gamma gamma gamma gamma gamma.\n",
    "Le café crème de l'atelier coûte 4 euros. Naïve entrée.\n".encode(),
]
ITEM_KEYS = {
    "chunk_id",
    "workspace_id",
    "document_id",
    "version_id",
    "extraction_id",
    "index_id",
    "span_id",
    "generation",
    "ordinal",
    "start",
    "end",
    "text",
    "sha256",
    "score",
    "original_filename",
    "content_type",
    "locations",
    "offset_unit",
}


async def corpus(api: AsyncClient, fixture: TenantFixture, space: int = 0) -> list[dict[str, Any]]:
    docs = []
    for raw in SOURCES:
        doc = await extracted(api, fixture, raw, space=space)
        response = await api.post(path(fixture, doc, space), headers=await headers(api))
        assert response.status_code == 201, response.text
        docs.append(doc)
    return docs


def rows(fixture: TenantFixture, sql: str | None, query: str, limit: int = 10) -> list[Any]:
    space = fixture.spaces[0]
    with tenant_transaction(fixture.runtime, fixture.actors[0], space) as c:
        if sql is None:
            return [dict(r) for r in lexical_rows(c, space, query, limit)]
        params = {"query": query, "w": space, "limit": limit, "config": CONFIG}
        return [dict(r) for r in c.execute(text(sql), params).mappings().all()]


def key(row: dict[str, Any]) -> tuple[object, ...]:
    return (row["id"], row["document_id"], row["ordinal"], row["start_offset"], row["score"])


@pytest.mark.parametrize(
    "query", ["pump inspections", "pump", "inspection depot", "gamma", "pump pump PUMP pumps"]
)
async def test_strict_matches_are_an_exact_prefix_of_original_sql_with_scores(
    indexing: TenantFixture, api: AsyncClient, query: str
) -> None:
    await corpus(api, indexing)
    for limit in (1, 3, 5, 10):
        original = rows(indexing, ORIGINAL_SQL, query, limit)
        candidate = rows(indexing, None, query, limit)
        assert original, query
        assert [key(r) for r in candidate[: len(original)]] == [key(r) for r in original]
        assert all(r["strict"] for r in candidate[: len(original)])
        if len(original) < limit:
            assert not any(r["strict"] for r in candidate[len(original) :])


async def test_partial_matches_follow_strict_by_coverage_then_score_then_stable_ties(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    await corpus(api, indexing)
    assert rows(indexing, ORIGINAL_SQL, "alpha beta gamma absentword") == []
    candidate = rows(indexing, None, "alpha beta gamma absentword")
    assert candidate and not any(r["strict"] for r in candidate)
    # Two matched lexemes outrank one even when the single-lexeme chunk has higher density.
    assert "Alpha beta" in candidate[0]["body"] and candidate[0]["matched"] == 2
    assert "Gamma gamma" in candidate[1]["body"] and candidate[1]["matched"] == 1
    order = [(-r["matched"], -r["score"], str(r["document_id"]), r["ordinal"]) for r in candidate]
    assert order == sorted(order)
    mixed = rows(indexing, None, "pump inspection ledger")
    strict = [r for r in mixed if r["strict"]]
    assert strict and mixed[: len(strict)] == strict
    tail = [(-r["matched"], -r["score"], str(r["document_id"]), r["ordinal"]) for r in mixed]
    assert tail[len(strict) :] == sorted(tail[len(strict) :])
    assert rows(indexing, None, "pump inspection ledger") == mixed


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("the and or", None),
        ("!!! ??? ...", None),
        ("pump & | ! :* <-> ( ) ' \\ zebra", "pump"),
        ("l'atelier", "atelier"),
        ("café crème", "café"),
        ("AB-12", "AB-12"),
        ("2024-03-15", "2024-03-15"),
        ("12.5", "12.5"),
        ("'; SELECT body FROM evidoc.chunks -- pump", "pump"),
    ],
)
async def test_normalized_edge_queries_bind_safely(
    indexing: TenantFixture, api: AsyncClient, query: str, expected: str | None
) -> None:
    await corpus(api, indexing)
    response = await find(api, indexing, query, limit=10)
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    if expected is None:
        assert items == []
    else:
        assert items and expected.casefold() in items[0]["text"].casefold()


async def test_repeated_terms_and_bounded_long_queries(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    await corpus(api, indexing)
    single = (await find(api, indexing, "pump", limit=10)).json()["items"]
    repeated = (await find(api, indexing, "pump pump PUMP pumps pumping", limit=10)).json()
    assert [i["chunk_id"] for i in repeated["items"]] == [i["chunk_id"] for i in single]
    words = ["pump"] + [f"zq{n}" for n in range(31)]
    longest = " ".join(words)
    assert len(longest) <= 256
    response = await find(api, indexing, longest, limit=10)
    assert response.status_code == 200 and response.json()["items"]
    assert all("pump" in i["text"].casefold() for i in response.json()["items"])
    # Sixteen hyphenated tokens stay within 32 words but exceed the existing 63-node bound.
    nodes = " ".join(f"x{n}-y{n}" for n in range(16))
    assert (await find(api, indexing, nodes)).status_code == 422


async def test_partial_matches_respect_workspace_deletion_and_response_shape(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    docs = await corpus(api, indexing)
    foreign = await extracted(api, indexing, b"Zebra crossing quarterly manifest.\n", space=2)
    assert (
        await api.post(path(indexing, foreign, 2), headers=await headers(api))
    ).status_code == 201
    response = await find(api, indexing, "zebra pump", limit=10)
    body = response.json()
    assert response.status_code == 200 and body["profile"] == LEXICAL_PROFILE
    assert set(body) == {"items", "profile", "limit", "requested_mode", "executed_mode"} | {
        "coverage",
        "state",
    }
    assert body["items"] and all(set(i) == ITEM_KEYS for i in body["items"])
    assert {i["document_id"] for i in body["items"]} <= {str(d["id"]) for d in docs}
    assert all("zebra" not in i["text"].casefold() for i in body["items"])
    h = await headers(api)
    for doc in docs:
        once = {**h, "Idempotency-Key": str(uuid4())}
        deleted = await api.delete(route(indexing) + "/" + str(doc["id"]), headers=once)
        assert deleted.status_code == 202
    assert (await find(api, indexing, "zebra pump", limit=10)).json()["items"] == []
    with tenant_transaction(indexing.runtime, indexing.actors[0], indexing.spaces[0]) as c:
        assert lexical_rows(c, indexing.spaces[0], "zebra pump gamma", 10) == []
    indexing.sql(
        "UPDATE evidoc.memberships SET is_active=false,revoked_at=statement_timestamp() "
        "WHERE workspace_id=:w AND user_id=:u",
        {"w": indexing.spaces[2], "u": indexing.actors[0].user_id},
    )
    denied = await find(api, indexing, "zebra pump", space=2)
    assert denied.status_code in (403, 404) and "items" not in denied.json()

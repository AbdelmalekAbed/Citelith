"""An index from an earlier profile is reported, left out of search and replaced atomically."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Event
from typing import Any
from uuid import UUID, uuid4

import pytest
from documents.support import headers, store
from evidoc.indexing import service
from evidoc.indexing.chunking import Window
from evidoc.indexing.passages import passages
from evidoc.indexing.profile import CONFIG, VERSION
from evidoc.workspaces.context import tenant_transaction
from httpx2 import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from tenant.conftest import TenantFixture

from .support import FIRST_PASSAGES, FIXED_WINDOWS, age, extracted, find, path

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.index_integration]


def stored(fixture: TenantFixture) -> list[tuple[Any, ...]]:
    with fixture.admin.connect() as c:
        return [
            tuple(row)
            for row in c.execute(
                text(
                    "SELECT r.id::text,r.config_sha,r.status,count(c.id) FROM evidoc.index_runs r "
                    "LEFT JOIN evidoc.chunks c ON c.index_id=r.id GROUP BY r.id ORDER BY r.id::text"
                )
            )
        ]


async def earlier(
    api: AsyncClient, fixture: TenantFixture, raw: bytes = b"Harbor pump inspection policy.\n"
) -> tuple[dict[str, object], str, str]:
    doc = await extracted(api, fixture, raw)
    url = path(fixture, doc)
    assert (await api.post(url, headers=await headers(api))).status_code == 201
    assert (await api.get(url)).json()["outdated"] is False
    return doc, url, age(fixture, doc)


async def test_an_earlier_index_is_reported_and_left_out_of_search(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    _, url, old = await earlier(api, indexing)
    state = (await api.get(url)).json()
    assert state["outdated"] is True and state["status"] == "not_requested"
    assert state["id"] is None and state["chunk_count"] is None
    assert (await find(api, indexing, "pump")).json()["items"] == []
    assert stored(indexing) == [(old, FIXED_WINDOWS[1], "succeeded", 1)]


async def test_reindexing_replaces_only_the_earlier_index_of_the_same_document(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    _, url, old = await earlier(api, indexing)
    other, _, kept = await earlier(api, indexing, b"Another pump record.\n")
    key = await headers(api)
    created = await api.post(url, headers=key)
    assert created.status_code == 201 and created.json()["outdated"] is False
    assert created.json()["config_sha"] == CONFIG and created.json()["id"] != old
    rows = stored(indexing)
    assert (kept, FIXED_WINDOWS[1], "succeeded", 1) in rows and len(rows) == 2
    assert old not in {row[0] for row in rows}
    hits = (await find(api, indexing, "pump")).json()["items"]
    assert len(hits) == 1 and hits[0]["document_id"] != other["id"]
    repeat = await api.post(url, headers=await headers(api, key=UUID(key["Idempotency-Key"])))
    assert repeat.status_code == 200 and repeat.json() == created.json()
    assert stored(indexing) == rows


async def test_a_late_publication_of_an_earlier_profile_never_removes_a_current_index(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    """A process started before the upgrade may finish its claimed run after it."""
    doc, url, _ = await earlier(api, indexing)
    current = (await api.post(url, headers=await headers(api))).json()["id"]
    same = await extracted(api, indexing, space=2)
    await api.post(path(indexing, same, 2), headers=await headers(api))
    foreign = age(indexing, same)
    late = str(uuid4())
    with indexing.admin.begin() as c:
        c.execute(text("SET LOCAL session_replication_role=replica"))
        c.execute(
            text(
                "INSERT INTO evidoc.index_runs SELECT (jsonb_populate_record(r,jsonb_build_object("
                "'id',CAST(:late AS text),'profile_version',CAST(:version AS text),"
                "'config_sha',CAST(:sha AS text),'status','running','attempt_token',:late,"
                "'output_sha',NULL,'chunk_count',NULL,'finished_at',NULL))).* "
                "FROM evidoc.index_runs r WHERE r.id=:current"
            ),
            {
                "late": late,
                "version": FIRST_PASSAGES[0],
                "sha": FIRST_PASSAGES[1],
                "current": current,
            },
        )
    with tenant_transaction(indexing.runtime, indexing.actors[0], indexing.spaces[0]) as c:
        names = "workspace_id,document_id,version_id,extraction_id,source_generation,span_id"
        c.execute(
            text(
                f"INSERT INTO evidoc.chunks(id,{names},index_id,ordinal,start_offset,end_offset,"
                f"body,sha256) SELECT :chunk,{names},:late,ordinal,start_offset,end_offset,body,"
                "sha256 FROM evidoc.chunks WHERE index_id=:current"
            ),
            {"chunk": uuid4(), "late": late, "current": current},
        )
        c.execute(
            text(
                "UPDATE evidoc.index_runs r SET status='succeeded',attempt_token=NULL,"
                "chunk_count=1,finished_at=statement_timestamp(),output_sha="
                "(SELECT output_sha FROM evidoc.index_runs WHERE id=:current) WHERE r.id=:late"
            ),
            {"late": late, "current": current},
        )
    assert sorted(stored(indexing)) == sorted(
        [
            (current, CONFIG, "succeeded", 1),
            (late, FIRST_PASSAGES[1], "succeeded", 1),
            (foreign, FIXED_WINDOWS[1], "succeeded", 1),
        ]
    )
    state = (await api.get(url)).json()
    assert state["id"] == current and state["outdated"] is False
    hits = (await find(api, indexing, "pump")).json()["items"]
    assert [hit["document_id"] for hit in hits] == [doc["id"]]


async def test_a_second_request_waits_for_the_replacement_and_the_earlier_index_stays(
    indexing: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc, url, old = await earlier(api, indexing)
    entered, release = Event(), Event()

    def pause(*args: Any) -> list[Window]:
        entered.set()
        assert release.wait(5)
        return passages(*args)

    monkeypatch.setattr(service, "passages", pause)
    with closing(store(indexing)) as storage, ThreadPoolExecutor(max_workers=1) as worker:
        future = worker.submit(
            service.publish,
            indexing.runtime,
            storage,
            indexing.actors[0],
            indexing.spaces[0],
            UUID(str(doc["id"])),
            UUID(str(doc["version_id"])),
            uuid4(),
        )
        try:
            assert entered.wait(5)
            state = (await api.get(url)).json()
            assert state["status"] == "running" and state["outdated"] is True
            assert (await api.post(url, headers=await headers(api))).status_code == 429
            assert (old, FIXED_WINDOWS[1], "succeeded", 1) in stored(indexing)
        finally:
            release.set()
        first, created = future.result(timeout=10)
    assert created
    replay = await api.post(url, headers=await headers(api))
    assert replay.status_code == 200 and replay.json()["id"] == str(first["id"])
    assert stored(indexing) == [(str(first["id"]), CONFIG, "succeeded", 1)]


@pytest.mark.parametrize("fault", ["compute", "publish"])
async def test_a_failed_replacement_keeps_the_earlier_index(
    indexing: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch, fault: str
) -> None:
    _, url, old = await earlier(api, indexing)

    def broken(*args: Any) -> list[Window]:
        if fault == "compute":
            raise RuntimeError
        first = passages(*args)[0]
        # The database refuses the wrong text after the first statement of the publication.
        return [first, Window(2, first.start, first.end, "wrong", first.sha256)]

    monkeypatch.setattr(service, "passages", broken)
    assert (await api.post(url, headers=await headers(api))).status_code >= 500
    state = (await api.get(url)).json()
    assert state["status"] == "failed" and state["outdated"] is True
    assert (old, FIXED_WINDOWS[1], "succeeded", 1) in stored(indexing)
    assert {row[3] for row in stored(indexing) if row[0] != old} == {0}
    monkeypatch.setattr(service, "passages", passages)
    assert (await api.post(url, headers=await headers(api))).status_code == 201
    assert [row[1:] for row in stored(indexing)] == [(CONFIG, "succeeded", 1)]


async def test_the_application_role_can_neither_write_nor_remove_an_earlier_index(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    doc, _, old = await earlier(api, indexing)
    before = stored(indexing)
    insert = (
        "INSERT INTO evidoc.index_runs(id,workspace_id,document_id,version_id,extraction_id,"
        "source_generation,span_id,initiated_by,last_attempt_by,attempt_token,input_sha,"
        "profile_version,config_sha) SELECT :r,workspace_id,document_id,version_id,extraction_id,"
        "source_generation,span_id,:u,:u,:t,input_sha,:v,:sha FROM evidoc.index_runs WHERE id=:old"
    )
    remove = "DELETE FROM evidoc.index_runs WHERE id=:old"
    for statement, version, sha in (
        (insert, *FIXED_WINDOWS),
        (insert, *FIRST_PASSAGES),
        (insert, VERSION, FIXED_WINDOWS[1]),
        (remove, "", ""),
    ):
        with (
            pytest.raises(DBAPIError) as denied,
            tenant_transaction(indexing.runtime, indexing.actors[0], indexing.spaces[0]) as c,
        ):
            c.execute(
                text(statement),
                {
                    "r": uuid4(),
                    "u": indexing.actors[0].user_id,
                    "t": uuid4(),
                    "v": version,
                    "sha": sha,
                    "old": old,
                },
            )
        assert getattr(denied.value.orig, "sqlstate", None) in {"42501", "23514"}
    assert stored(indexing) == before and doc["id"]

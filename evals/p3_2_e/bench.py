"""Frozen production extraction inventory or development-only evaluation."""

import argparse
import asyncio
import hashlib
import json
import logging
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from time import monotonic
from typing import Any
from uuid import uuid4

from evidoc.indexing.locators import intersections
from evidoc.indexing.retrieval import coverage
from evidoc.workspaces.context import tenant_transaction
from sqlalchemy import text

sys.path[:0] = ["scripts", "backend/tests"]
from documents.conftest import api, documents  # noqa: E402
from documents.support import headers  # noqa: E402
from embedding.support import worker_command, worker_env  # noqa: E402
from evaluate_lexical import MIME  # noqa: E402
from tenant.conftest import tenant  # noqa: E402

ROOT = Path(__file__).parent
Row = dict[str, Any]


def read(name: str) -> Any:
    return json.loads((ROOT / name).read_bytes())


def save(path: Path, value: Any) -> None:
    with path.open("x") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)
        file.write("\n")


def digest(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def snapshot(state: Any, workspace: Any, doc: Row, original: Row) -> Row:
    with tenant_transaction(state.runtime, state.actors[0], workspace) as c:
        span = dict(
            c.execute(
                text("""SELECT canonical_text,canonical_starts,byte_starts,byte_ends,format_locators
        FROM evidoc.source_spans WHERE workspace_id=:w AND document_id=:d"""),
                {"w": workspace, "d": original["id"]},
            )
            .mappings()
            .one()
        )
        chunks = c.execute(
            text("""SELECT ordinal,start_offset,end_offset,body,sha256 FROM evidoc.chunks
        WHERE workspace_id=:w AND document_id=:d ORDER BY ordinal"""),
            {"w": workspace, "d": original["id"]},
        ).all()
    canonical = span.pop("canonical_text")
    span["char_count"] = len(canonical)
    assert chunks
    for _, start, end, body, sha in chunks:
        assert canonical[start:end] == body and digest(body.encode()) == sha
    return dict(
        **doc,
        text=canonical,
        span=span,
        sha256=digest(canonical.encode()),
        chunks=[dict(ordinal=n, start=a, end=b) for n, a, b, _, _ in chunks],
    )


async def run(output: Path, prepare: bool) -> None:
    assert __debug__
    db = read("../../.cache/p1.2a/test-database.json")["database"]
    assert re.fullmatch("evidoc_test_[a-f0-9]{12}", db)
    inventory = read("inventory.json")
    if not prepare:
        from freeze import validate

        validate()
        inventory = [d for d in inventory if d["split"] == "development"]
        assert len(inventory) == 15
    os.environ.update(EVIDOC_RUN_TENANT_TESTS="1", EVIDOC_RUN_DOCUMENT_TESTS="1")
    fixture = tenant.__wrapped__()  # type: ignore[attr-defined]
    state = next(fixture)
    with tempfile.TemporaryDirectory(prefix="evidoc-p32-") as directory:
        docs = documents.__wrapped__(state, Path(directory))  # type: ignore[attr-defined]
        next(docs)
        browser = api.__wrapped__(state)  # type: ignore[attr-defined]
        client = await anext(browser)
        logging.getLogger("evidoc").setLevel(logging.WARNING)
        worker = None
        try:
            with state.runtime.connect() as c:
                info = c.execute(
                    text("""SELECT current_user,version_num,
                    current_setting('server_version'),extversion
                FROM evidoc.alembic_version CROSS JOIN pg_extension WHERE extname='vector'""")
                ).one()
                assert tuple(info[:2]) == ("evidoc_runtime", "0010_semantic_visibility")
            csrf = await headers(client)

            def request() -> Row:
                return {**csrf, "Idempotency-Key": str(uuid4())}

            bindings: Row = {}
            sources: Row = {}
            timing: Row = {}
            workspace = state.spaces[2]
            base = f"/api/v1/workspaces/{workspace}"
            if not prepare:
                output.mkdir(parents=True, exist_ok=False)
                started = monotonic()
                worker = subprocess.Popen(
                    worker_command(), env=worker_env(state), stdout=subprocess.DEVNULL
                )
            for d in inventory:
                ident = d["id"]
                data = (ROOT / d["path"]).read_bytes()
                clock = monotonic()
                reply = await client.post(
                    base + "/documents",
                    content=data,
                    headers={
                        **request(),
                        "Content-Type": MIME[d["format"]],
                        "Upload-Filename": Path(d["path"]).name,
                    },
                )
                assert reply.status_code == 201, (ident, reply.status_code)
                original = reply.json()
                url = f"{base}/documents/{original['id']}/versions/{original['version_id']}"
                stamp = monotonic()
                times = {"upload": stamp - clock}
                for action in ["extraction", "index"] + ([] if prepare else ["embeddings"]):
                    response = await client.post(url + "/" + action, headers=request())
                    assert response.status_code == (202 if action == "embeddings" else 201), (
                        ident,
                        action,
                        response.status_code,
                        response.json().get("code"),
                    )
                    if action == "embeddings":
                        while True:
                            job = (await client.get(url + "/embeddings")).json()
                            if job["status"] == "succeeded":
                                break
                            assert (
                                job["status"] in ["queued", "running"]
                                and worker
                                and worker.poll() is None
                                and monotonic() - stamp < 320
                            )
                            await asyncio.sleep(0.1)
                    times[action] = monotonic() - stamp
                    stamp = monotonic()
                timing[ident] = times
                sources[ident] = snapshot(state, workspace, d, original)
                bindings[original["id"]] = (ident, url, original)
                print(ident, len(sources[ident]["text"]), len(sources[ident]["chunks"]), flush=True)
            if prepare:
                save(output, sources)
                return
            frozen = read("canonical.json")
            assert all(frozen[k] == v for k, v in sources.items())
            with tenant_transaction(state.runtime, state.actors[0], workspace) as c:
                counts = coverage(c, workspace)
            assert counts["semantic_documents"] == counts["lexical_documents"] == len(sources)
            assert (
                counts["semantic_chunks"]
                == counts["lexical_chunks"]
                == sum(len(d["chunks"]) for d in sources.values())
            )
            assert worker
            save(
                output / "preparation.json",
                dict(
                    environment=list(info),
                    coverage=counts,
                    seconds=timing,
                    elapsed_s=monotonic() - started,
                ),
            )
            await measure(client, base, csrf, bindings, sources, counts, output, worker, state)
        finally:
            if worker:
                worker.terminate()
                worker.wait(timeout=30)
            await browser.aclose()
            docs.close()
            fixture.close()


def memory(pid: int) -> Row:
    children = Path(f"/proc/{pid}/task/{pid}/children").read_text().split()

    def peak(n: str) -> int:
        return int(
            next(
                s.split()[1]
                for s in Path(f"/proc/{n}/status").read_text().splitlines()
                if s.startswith("VmHWM:")
            )
        )

    return dict(parent_hwm_kib=peak(str(pid)), children_hwm_kib=[peak(i) for i in children])


async def measure(
    client: Any,
    base: str,
    csrf: Row,
    bindings: Row,
    sources: Row,
    counts: Row,
    output: Path,
    process: subprocess.Popen[bytes],
    state: Any,
) -> None:
    from evidoc.embeddings.profile import PROFILE
    from evidoc.embeddings.query_ipc import address
    from evidoc.indexing.retrieval import LEXICAL_PROFILE
    from httpx2 import RequestError, TimeoutException
    from metrics import MODES

    parts = read("partitions.json")
    qs = [q for q in read("questions.json") if parts[q["id"]] == "development"]
    assert [q["id"] for q in qs] == [f"Q{i:02}" for i in range(1, 41)]
    assert {q["family"] for q in qs} == {d["family"] for d in sources.values()}
    assert all(d["split"] == "development" for d in sources.values())
    refs: Row = {}
    probes = [memory(process.pid)]

    async def query(q: Row, m: str) -> Row:
        assert parts[q["id"]] == "development"
        rec: Row = dict(id=q["id"], mode=m, status="failure", hits=[])
        start = monotonic()
        try:
            r = await client.post(
                base + "/search",
                headers={**csrf, "Content-Type": "application/json"},
                json=dict(query=q["query"], mode=m, limit=5),
            )
            rec["ms"] = (monotonic() - start) * 1000
            rec["http"] = r.status_code
            body = r.json()
            if r.status_code != 200:
                rec["code"] = body.get("code")
                if rec["code"] in ("query_deadline", "query_inference_deadline"):
                    rec["status"] = "timeout"
                return rec
            if not (
                body["state"] == "searched"
                and body["executed_mode"] == body["requested_mode"] == m
                and body["coverage"] == counts
                and body["limit"] == 5
                and len(body["items"]) <= 5
                and body["profile"] == (LEXICAL_PROFILE if m == "lexical" else PROFILE)
            ):
                rec["code"] = "invalid_response"
                return rec
            hits = []
            for h in body["items"]:
                ident, url, original = bindings[h["document_id"]]
                d = sources[ident]
                a, b = h["start"], h["end"]
                assert (
                    h["workspace_id"] == base.rsplit("/", 1)[1]
                    and h["version_id"] == original["version_id"]
                )
                assert h["offset_unit"] == "unicode_code_points" and h["generation"] == 1
                assert dict(ordinal=h["ordinal"], start=a, end=b) in d["chunks"]
                assert h["text"] == d["text"][a:b] and h["sha256"] == digest(h["text"].encode())
                assert h["locations"] == intersections(d["span"], a, b) and h["locations"]
                if "representation" in h:
                    z = h["representation"]
                    assert a <= z["start"] < z["end"] <= b
                    assert z["locations"] == intersections(d["span"], z["start"], z["end"])
                assert m != "semantic" or "representation" in h
                refs[h["chunk_id"]] = (ident, url, h)
                hits.append(
                    dict(
                        document=ident,
                        **{k: h[k] for k in ("start", "end", "score", "ordinal", "sha256")},
                        match=h.get("representation"),
                    )
                )
            rec.update(status="ok", hits=hits)
        except (RequestError, ValueError, KeyError, AssertionError, TypeError) as error:
            rec.update(ms=(monotonic() - start) * 1000, code=type(error).__name__)
            if isinstance(error, TimeoutException):
                rec["status"] = "timeout"
        return rec

    with (output / "quality.jsonl").open("x") as journal:
        for i, q in enumerate(qs):
            for j in range(3):
                result = await query(q, MODES[(i + j) % 3])
                journal.write(json.dumps(result) + "\n")
                journal.flush()
    probes.append(memory(process.pid))
    print("quality journal closed", flush=True)
    with (output / "timing.jsonl").open("x") as journal:
        for cycle in (1, 2):
            for i, q in enumerate(qs[::-1] if cycle == 1 else qs):
                for j in range(3):
                    result = await query(q, MODES[(i + j + cycle) % 3])
                    result.pop("hits")
                    journal.write(json.dumps(dict(cycle=cycle, **result)) + "\n")
                    journal.flush()
    probes.append(memory(process.pid))
    save(output / "memory.json", probes)
    # A separate process-cold probe after all warm samples, with no second live model.
    process.terminate()
    process.wait(timeout=30)
    socket_path = address(state.settings.db_name)
    assert not socket_path.exists()
    start_cold = monotonic()
    fresh = subprocess.Popen(worker_command(), env=worker_env(state), stdout=subprocess.DEVNULL)
    try:
        while not socket_path.exists():
            assert fresh.poll() is None and monotonic() - start_cold < 30
            await asyncio.sleep(0.005)
        cold = await query(qs[0], "semantic")
        cold.pop("hits")
        cold["spawn_to_response_ms"] = (monotonic() - start_cold) * 1000
        save(output / "cold.json", cold)
    finally:
        fresh.terminate()
        fresh.wait(timeout=30)
    checks = []
    cases = []
    for chunk, (ident, url, h) in refs.items():
        d = sources[ident]
        start = h["start"]
        path = url + "/extraction/preview?offset=" + str(start) + "&limit=4096"
        header = {"X-Evidoc-Chunk": chunk}
        resp = await client.get(path, headers=header)
        assert resp.status_code == 200, (ident, start, resp.status_code)
        p = resp.json()
        assert (
            p["start"] == start
            and p["span_id"] == h["span_id"]
            and p["run_id"] == h["extraction_id"]
        )
        assert all(
            p[k] == h[k] for k in ("workspace_id", "document_id", "version_id", "offset_unit")
        )
        segments = p.get("lines", p.get("locations"))
        assert segments and segments[0]["preview_start"] >= start
        for z in segments:
            assert z["text"] == d["text"][z["preview_start"] : z["preview_end"]]
        assert not d["text"][start : segments[0]["preview_start"]].strip()
        assert any(z["preview_start"] < h["end"] for z in segments)
        checks.append(
            dict(
                document=ident, start=start, end=h["end"], preview_end=p["end"], format=d["format"]
            )
        )
        cases.append((url.split("/versions/")[0], path, header))
    save(output / "navigation.json", checks)
    assert {c["format"] for c in checks} == {"txt", "md", "pdf", "docx"}
    removed: set[str] = set()
    removed_urls: set[str] = set()
    for check, (docurl, _, _) in zip(checks, cases, strict=True):
        if check["format"] in removed:
            continue
        result = await client.delete(docurl, headers={**csrf, "Idempotency-Key": str(uuid4())})
        assert result.status_code == 202
        removed.add(check["format"])
        removed_urls.add(docurl)
    deleted = 0
    for docurl, path, header in cases:
        expected = 404 if docurl in removed_urls else 200
        assert (await client.get(path, headers=header)).status_code == expected
        if expected == 404:
            deleted += 1
    assert deleted and deleted < len(cases)
    state.sql(
        "UPDATE evidoc.memberships SET is_active=false,revoked_at=statement_timestamp() "
        "WHERE workspace_id=:w AND user_id=:u",
        {"w": state.spaces[2], "u": state.actors[0].user_id},
    )
    for _, path, header in cases:
        assert (await client.get(path, headers=header)).status_code == 404
    save(
        output / "denials.json",
        dict(
            formats=sorted(removed),
            after_deletion=deleted,
            remaining_denied_after_revocation=len(cases) - deleted,
        ),
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["catalog", "development"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    asyncio.run(run(args.output, args.action == "catalog"))

"""First held-out evaluation (Q41–80) on the CR-01 v2 freeze. One exposure, never rerun.

The frozen development runner (bench.py) stays unchanged. This module reuses its helpers and
mirrors its ingestion, quality, latency, cold, navigation and denial sequence for the held-out
split and the v2 questions and annotations. Every request is journalled as an intent before it is
sent and as a result after it returns. An existing output directory or sentinel stops the run.
"""

import argparse
import asyncio
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic
from typing import IO, Any
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
Row = dict[str, Any]
MANIFEST_SHA256 = "2ff8c73c930523b9ca1cbceccc9ddabec4a40461c5a575a01e6005d3411beb84"
SPLIT = "held_out"
FAMILIES = {"dune", "sedge", "luciole", "spool", "givre"}
IDS = [f"Q{i:02}" for i in range(41, 81)]
QUESTIONS = "questions-v2.json"
ANNOTATIONS = "annotations-v2.json"
Q68 = dict(document="spool-a", start=3415, end=3524, grade=3)
EXPECTED_CHUNKS = 44
QUALITY_REQUESTS = 120
TIMING_REQUESTS = 240


def read(name: str) -> Any:
    return json.loads((ROOT / name).read_bytes())


def check_q68(annotations: Row) -> None:
    [[only]] = annotations["Q68"]["groups"]
    assert {k: only[k] for k in Q68} == Q68, "Q68 must accept only spool-a [3415,3524)"


def select(questions: list[Row], annotations: Row, partitions: Row, canonical: Row) -> Row:
    """Held-out questions and documents only; refuses any development identifier."""
    qs = [q for q in questions if partitions[q["id"]] == SPLIT]
    assert [q["id"] for q in qs] == IDS, "selection must be exactly Q41–Q80"
    assert all(partitions[i] == SPLIT for i in IDS)
    docs = {k: d for k, d in canonical.items() if d["split"] == SPLIT}
    assert len(docs) == 15 and {d["family"] for d in docs.values()} == FAMILIES
    assert {q["family"] for q in qs} == FAMILIES
    assert {d["format"] for d in docs.values()} == {"txt", "md", "pdf", "docx"}
    assert sum(len(d["chunks"]) for d in docs.values()) == EXPECTED_CHUNKS
    supported = [q["id"] for q in qs if annotations[q["id"]]["groups"]]
    assert len(supported) == 32 and len(qs) - len(supported) == 8
    for q in qs:
        g = annotations[q["id"]]
        for s in [*(s for group in g["groups"] for s in group), *g["distractors"]]:
            assert docs[s["document"]]["family"] == q["family"]
    check_q68(annotations)
    return dict(questions=qs, documents=docs, supported=supported)


def require_held_out(question_id: str, partitions: Row) -> None:
    if partitions.get(question_id) != SPLIT:
        raise PermissionError(f"Refusing non-held-out question {question_id}")


def gate() -> Row:
    """Validate v1 and v2 freezes, pin the v2 manifest and return the held-out selection."""
    if not __debug__:
        raise RuntimeError("Assertions must be enabled")
    import freeze_v2

    raw = (ROOT / "freeze-v2.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256, "Unapproved v2 manifest"
    assert json.loads(raw)["held_out"] == "not_run"
    freeze_v2.validate()
    return select(
        read(QUESTIONS), read(ANNOTATIONS), read("partitions.json"), read("canonical.json")
    )


class Journal:
    """Exclusive-create, append-only, fsynced JSON lines."""

    def __init__(self, path: Path) -> None:
        self.file: IO[str] = path.open("x")

    def write(self, value: Row) -> None:
        self.file.write(json.dumps(value, ensure_ascii=False) + "\n")
        self.file.flush()
        os.fsync(self.file.fileno())

    def close(self) -> None:
        self.file.close()


def exposure(output: Path) -> Row:
    """Requests sent (intent) versus recorded (result) for each journal pair."""

    def lines(name: str) -> list[Row]:
        path = output / name
        return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []

    result: Row = {}
    for kind in ("quality", "timing"):
        intents = lines(kind + "-intents.jsonl")
        results = lines(kind + ".jsonl")
        sent = [(x["seq"], x["id"], x["mode"]) for x in intents]
        done = [(x["seq"], x["id"], x["mode"]) for x in results]
        assert done == sent[: len(done)], kind + " journal results do not follow intents"
        result[kind] = dict(
            intents=len(intents),
            results=len(results),
            unrecorded=[dict(seq=s, id=i, mode=m) for s, i, m in sent[len(done) :]],
            exposed_questions=sorted({i for _, i, _ in sent}),
        )
    return result


async def run(output: Path) -> None:
    selection = gate()
    db = read("../../.cache/p1.2a/test-database.json")["database"]
    assert re.fullmatch("evidoc_test_[a-f0-9]{12}", db)
    output.mkdir(parents=True, exist_ok=False)
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    with (output / "EXPOSED").open("x") as sentinel:
        json.dump(
            dict(
                started=datetime.now(UTC).isoformat(timespec="seconds"),
                commit=commit,
                manifest="freeze-v2.json",
                manifest_sha256=MANIFEST_SHA256,
                split=SPLIT,
                questions=IDS,
            ),
            sentinel,
            indent=2,
        )
        sentinel.write("\n")

    import logging

    from bench import save as bsave
    from bench import snapshot
    from documents.conftest import api, documents
    from documents.support import headers
    from embedding.support import worker_command, worker_env
    from evaluate_lexical import MIME
    from evidoc.indexing.retrieval import coverage
    from evidoc.workspaces.context import tenant_transaction
    from sqlalchemy import text
    from tenant.conftest import tenant

    inventory = [d for d in read("inventory.json") if d["split"] == SPLIT]
    assert {d["id"] for d in inventory} == set(selection["documents"])
    os.environ.update(EVIDOC_RUN_TENANT_TESTS="1", EVIDOC_RUN_DOCUMENT_TESTS="1")
    fixture = tenant.__wrapped__()  # type: ignore[attr-defined]
    state = next(fixture)
    completed = False
    with tempfile.TemporaryDirectory(prefix="evidoc-p32h-") as directory:
        docs = documents.__wrapped__(state, Path(directory))  # type: ignore[attr-defined]
        next(docs)
        browser = api.__wrapped__(state)  # type: ignore[attr-defined]
        client = await anext(browser)
        logging.getLogger("evidoc").setLevel(logging.WARNING)
        worker = None
        try:
            assert state.settings.db_name == db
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
                for action in ["extraction", "index", "embeddings"]:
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
            frozen = read("canonical.json")
            assert all(frozen[k] == v for k, v in sources.items())
            with tenant_transaction(state.runtime, state.actors[0], workspace) as c:
                counts = coverage(c, workspace)
            assert counts["semantic_documents"] == counts["lexical_documents"] == 15
            assert counts["semantic_chunks"] == counts["lexical_chunks"] == EXPECTED_CHUNKS
            bsave(
                output / "preparation.json",
                dict(
                    environment=list(info),
                    coverage=counts,
                    seconds=timing,
                    elapsed_s=monotonic() - started,
                ),
            )
            await measure(
                client, base, csrf, bindings, sources, counts, output, worker, state, selection
            )
            completed = True
        finally:
            if worker:
                worker.terminate()
                worker.wait(timeout=30)
            if not completed:
                with (output / "ABORTED").open("x") as f:
                    json.dump(
                        dict(
                            at=datetime.now(UTC).isoformat(timespec="seconds"),
                            exception=type(sys.exc_info()[1]).__name__,
                            exposure=exposure(output),
                        ),
                        f,
                        indent=2,
                    )
                    f.write("\n")
            await browser.aclose()
            docs.close()
            fixture.close()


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
    selection: Row,
) -> None:
    from bench import digest, memory
    from bench import save as bsave
    from embedding.support import worker_command, worker_env
    from evidoc.embeddings.profile import PROFILE
    from evidoc.embeddings.query_ipc import address
    from evidoc.indexing.locators import intersections
    from evidoc.indexing.retrieval import LEXICAL_PROFILE
    from httpx2 import RequestError, TimeoutException
    from metrics import MODES

    parts = read("partitions.json")
    qs = selection["questions"]
    assert [q["id"] for q in qs] == IDS
    assert {q["family"] for q in qs} == {d["family"] for d in sources.values()}
    assert all(d["split"] == SPLIT for d in sources.values())
    refs: Row = {}
    probes = [memory(process.pid)]

    async def query(q: Row, m: str) -> Row:
        require_held_out(q["id"], parts)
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

    intents = Journal(output / "quality-intents.jsonl")
    journal = Journal(output / "quality.jsonl")
    seq = 0
    for i, q in enumerate(qs):
        for j in range(3):
            mode = MODES[(i + j) % 3]
            intents.write(dict(seq=seq, id=q["id"], mode=mode))
            result = await query(q, mode)
            journal.write(dict(seq=seq, **result))
            seq += 1
    intents.close()
    journal.close()
    assert seq == QUALITY_REQUESTS
    probes.append(memory(process.pid))
    print("quality journal closed", flush=True)
    intents = Journal(output / "timing-intents.jsonl")
    journal = Journal(output / "timing.jsonl")
    seq = 0
    for cycle in (1, 2):
        for i, q in enumerate(qs[::-1] if cycle == 1 else qs):
            for j in range(3):
                mode = MODES[(i + j + cycle) % 3]
                intents.write(dict(seq=seq, cycle=cycle, id=q["id"], mode=mode))
                result = await query(q, mode)
                result.pop("hits")
                journal.write(dict(seq=seq, cycle=cycle, **result))
                seq += 1
    intents.close()
    journal.close()
    assert seq == TIMING_REQUESTS
    probes.append(memory(process.pid))
    bsave(output / "memory.json", probes)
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
        bsave(output / "cold.json", cold)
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
    bsave(output / "navigation.json", checks)
    formats = {c["format"] for c in checks}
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
    assert deleted and deleted <= len(cases)
    state.sql(
        "UPDATE evidoc.memberships SET is_active=false,revoked_at=statement_timestamp() "
        "WHERE workspace_id=:w AND user_id=:u",
        {"w": state.spaces[2], "u": state.actors[0].user_id},
    )
    for _, path, header in cases:
        assert (await client.get(path, headers=header)).status_code == 404
    bsave(
        output / "denials.json",
        dict(
            formats=sorted(removed),
            returned_formats=sorted(formats),
            after_deletion=deleted,
            remaining_denied_after_revocation=len(cases) - deleted,
        ),
    )


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertions required")
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["gate", "run"])
    parser.add_argument("output", type=Path, nargs="?")
    args = parser.parse_args()
    sys.path[:0] = [str(ROOT), "scripts", "backend/tests"]
    selection = gate()
    print(
        "gate passed:",
        len(selection["questions"]),
        "questions,",
        len(selection["documents"]),
        "documents,",
        EXPECTED_CHUNKS,
        "chunks,",
        len(selection["supported"]),
        "supported",
    )
    if args.action == "run":
        assert args.output is not None
        asyncio.run(run(args.output))

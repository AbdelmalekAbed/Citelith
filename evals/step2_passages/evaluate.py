"""Compare retrieval before and after the passage profile, through a running application.

Every step uses the public API with the recorded browser fixture identity, so the same script
serves the earlier code and the current code. The documents are uploaded once. They keep their
identifiers through the upgrade, so equal scores are ordered the same way on both sides.

    python evals/step2_passages/evaluate.py load STATE       # upload, extract, index, embed
    python evals/step2_passages/evaluate.py search STATE OUT  # answer every question
    python evals/step2_passages/evaluate.py report BEFORE AFTER
"""

import json
import re
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from statistics import mean
from time import monotonic, sleep
from typing import Any
from uuid import uuid4

import httpx2

HERE = Path(__file__).parent
EARLIER = HERE.parent / "p3_2_e"
API, ORIGIN = "http://127.0.0.1:18000/api/v1", "http://127.0.0.1:15173"
MODES = ("lexical", "semantic", "hybrid")
MIME = {
    "txt": "text/plain",
    "md": "text/markdown",
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
spec = spec_from_file_location("metrics", EARLIER / "metrics.py")
assert spec and spec.loader
metrics = module_from_spec(spec)
spec.loader.exec_module(metrics)


class Client:
    def __init__(self) -> None:
        identity = json.loads(Path(".cache/p1.2b/browser-identity.json").read_text())
        self.http = httpx2.Client(base_url=API, timeout=60)
        login = {"username": identity["email"], "password": identity["password"]}
        self.renew()
        assert self.http.post("/auth/login", data=login, headers=self.guard()).status_code == 204
        self.renew()

    def renew(self) -> None:
        self.token = self.http.get("/auth/csrf").json()["csrf_token"]

    def guard(self) -> dict[str, str]:
        return {"Origin": ORIGIN, "X-CSRF-Token": self.token, "Idempotency-Key": str(uuid4())}

    def post(self, url: str, **options: Any) -> Any:
        extra = options.pop("headers", {})
        response = self.http.post(url, headers={**self.guard(), **extra}, **options)
        assert response.status_code in (200, 201, 202), (url[-40:], response.status_code)
        return response.json()


def read(path: Path) -> Any:
    return json.loads(path.read_text())


def sets() -> dict[str, dict[str, Any]]:
    """Documents with their bytes, and questions, of the development and the new set."""
    sys.path.insert(0, "backend/tests")
    from passage_samples import build, load

    # The held-out questions and documents of the earlier evaluation are not used.
    corpus = read(EARLIER / "canonical.json")
    corpus = {k: v for k, v in corpus.items() if v["split"] == "development"}
    split = read(EARLIER / "partitions.json")
    return {
        "development": {
            "documents": {
                k: (v["format"], (EARLIER / v["path"]).read_bytes()) for k, v in corpus.items()
            },
            "questions": [
                q for q in read(EARLIER / "questions.json") if split[q["id"]] == "development"
            ],
        },
        "new": {
            "documents": {d["id"]: (d["format"], build(d)) for d in load()},
            "questions": read(HERE / "questions.json"),
        },
    }


def load_all(state: Path) -> None:
    client = Client()
    result: dict[str, Any] = {}
    for name, data in sets().items():
        space = client.post("/workspaces", json={"name": "Evaluation " + name})["id"]
        result[name] = {"workspace": space, "documents": {}}
        for key, (fmt, raw) in data["documents"].items():
            headers = {"Content-Type": MIME[fmt], "Upload-Filename": f"{key}.{fmt}"}
            base = f"/workspaces/{space}/documents"
            doc = client.post(base, content=raw, headers=headers)
            url = f"{base}/{doc['id']}/versions/{doc['version_id']}"
            client.post(url + "/extraction")
            client.post(url + "/index")
            client.post(url + "/embeddings")
            while (job := client.http.get(url + "/embeddings").json())["status"] != "succeeded":
                assert job["status"] in ("queued", "running"), job["status"]
                sleep(0.2)
            result[name]["documents"][doc["id"]] = key
    state.write_text(json.dumps(result))


def search_all(state: Path, output: Path) -> None:
    client = Client()
    result: dict[str, Any] = {}
    for name, data in sets().items():
        saved = read(state)[name]
        url = f"/workspaces/{saved['workspace']}"

        def ask(task: tuple[str, str, str], saved: Any = saved, url: str = url) -> dict[str, Any]:
            key, query, mode = task
            started = monotonic()
            answer = client.post(url + "/search", json={"query": query, "mode": mode, "limit": 5})
            return {
                "id": key,
                "mode": mode,
                "ms": round((monotonic() - started) * 1000),
                "hits": [
                    {
                        "document": saved["documents"][hit["document_id"]],
                        "start": hit["start"],
                        "end": hit["end"],
                        "text": hit["text"],
                    }
                    for hit in answer["items"]
                ],
            }

        tasks = [(q["id"], q["query"], mode) for q in data["questions"] for mode in MODES]
        rows = [ask(task) for task in tasks]
        result[name] = rows
    output.write_text(json.dumps(result))


def gold() -> dict[str, Any]:
    """Required evidence: ranges for the development set, quotes for the new set."""
    result: dict[str, Any] = dict(read(EARLIER / "annotations-v2.json"))
    for question in read(HERE / "questions.json"):
        result[question["id"]] = question["evidence"]
    return result


def words(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def rate(evidence: Any, hits: list[dict[str, Any]]) -> dict[str, float] | None:
    """A passage counts only when it contains the whole required evidence."""
    if isinstance(evidence, dict):
        if not evidence["groups"]:
            return None
        value = metrics.score(evidence, {"status": "ok", "hits": hits})["metrics"]
        found = {name: float(value[name]) for name in ("recall1", "recall5", "mrr5")}
    else:
        covered: set[int] = set()
        first = 0
        one = 0.0
        for rank, hit in enumerate(hits, 1):
            covered |= {
                index
                for index, group in enumerate(evidence)
                if any(
                    hit["document"] == doc and words(quote) in words(hit["text"])
                    for doc, quote in group
                )
            }
            first = first or (rank if covered else 0)
            one = one if rank > 1 else len(covered) / len(evidence)
        found = {
            "recall1": one,
            "recall5": len(covered) / len(evidence),
            "mrr5": 1 / first if first else 0.0,
        }
    return {**found, "characters": float(sum(hit["end"] - hit["start"] for hit in hits))}


def report(before: Path, after: Path) -> None:
    evidence = gold()
    runs = {"before": read(before), "after": read(after)}
    for name in runs["before"]:
        for mode in MODES:
            rated = {
                side: {
                    row["id"]: value
                    for row in run[name]
                    if row["mode"] == mode and (value := rate(evidence[row["id"]], row["hits"]))
                }
                for side, run in runs.items()
            }
            for side, rows in rated.items():
                line = " ".join(
                    f"{key}={mean(row[key] for row in rows.values()):.3f}"
                    for key in ("recall1", "recall5", "mrr5")
                )
                size = mean(row["characters"] for row in rows.values())
                print(f"{name:12}{mode:9}{side:7}n={len(rows)} {line} characters={size:.0f}")
            old, new = rated["before"], rated["after"]
            print(
                " " * 21,
                "better",
                [key for key in old if new[key]["mrr5"] > old[key]["mrr5"]],
                "worse",
                [key for key in old if new[key]["mrr5"] < old[key]["mrr5"]],
                "lost evidence",
                [key for key in old if new[key]["recall5"] < old[key]["recall5"]],
            )


if __name__ == "__main__":
    action, *paths = sys.argv[1:]
    {"load": load_all, "search": search_all, "report": report}[action](*map(Path, paths))

"""Development-only PostgreSQL experiment over the frozen fictional corpus."""

import argparse
import hashlib
import json
import re
import statistics
from pathlib import Path
from time import perf_counter
from typing import Any

import psycopg
from evidoc.core.config import get_settings
from evidoc.indexing.chunking import windows
from evidoc.indexing.metrics import measure
from evidoc.parsing.contract import parse
from psycopg import sql

ROOT = Path("evals/p2_3a")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-directory", type=Path, default=ROOT)
    destination = parser.parse_args().output_directory
    if (destination / "results/development.json").exists() or (
        destination / "selected.json"
    ).exists():
        raise SystemExit("Results exist. Use a new --output-directory for a disclosed rerun.")
    freeze = json.loads((ROOT / "freeze.json").read_text())
    for filename, digest in freeze["files"].items():
        assert hashlib.sha256((ROOT / filename).read_bytes()).hexdigest() == digest
    name = json.loads(Path(".cache/p1.2a/test-database.json").read_text())["database"]
    assert re.fullmatch(r"evidoc_test_[0-9a-f]{12}", name)
    settings = get_settings()
    documents = json.loads((ROOT / "corpus.json").read_text())
    questions = [
        q for q in json.loads((ROOT / "queries.json").read_text()) if q["split"] == "development"
    ]
    assert len(questions) == 20
    rows = []
    for doc in documents:
        if doc["split"] != "development":
            continue
        raw = (ROOT / doc["path"]).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == doc["sha256"]
        if doc["format"] in {"pdf", "docx"}:
            result = parse(doc["format"], raw, lambda: None)
            assert result.text == doc["canonical"]
            bounds = [int(loc["end"]) for loc in result.locations]
        else:
            assert raw.decode() == doc["canonical"]
            bounds = [i + 1 for i, c in enumerate(doc["canonical"]) if c == "\n"]
        for strategy in ("fixed", "source"):
            for chunk in windows(doc["canonical"], bounds, strategy):
                rows.append(
                    (strategy, doc["id"], chunk.ordinal, chunk.start, chunk.end, chunk.text)
                )
    with psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=name,
        user="postgres",
        password=Path(".secrets/postgres_password").read_text().strip(),
    ) as connection:
        connection.execute(
            "CREATE TEMP TABLE comparison(strategy text,document text,ordinal integer,"
            "lo integer,hi integer,body text,neutral tsvector,en tsvector,fr tsvector)"
        )
        with connection.cursor() as cursor:
            cursor.executemany(
                "INSERT INTO comparison VALUES (%s,%s,%s,%s,%s,%s,"
                "to_tsvector('pg_catalog.simple',%s),to_tsvector('pg_catalog.english',%s),"
                "to_tsvector('pg_catalog.french',%s))",
                [(*row, row[-1], row[-1], row[-1]) for row in rows],
            )
        results: list[dict[str, Any]] = []
        for strategy in ("fixed", "source"):
            for config in ("simple", "english", "french", "multilingual"):
                columns = (
                    ["neutral", "en", "fr"]
                    if config == "multilingual"
                    else [{"simple": "neutral", "english": "en", "french": "fr"}[config]]
                )
                for grammar in ("plainto_tsquery", "websearch_to_tsquery"):
                    for ranker in ("ts_rank_cd", "ts_rank"):
                        per_query = []
                        for question in questions:
                            started = perf_counter()
                            conditions = []
                            ranks = []
                            for column in columns:
                                language = {"neutral": "simple", "en": "english", "fr": "french"}[
                                    column
                                ]
                                query = sql.SQL("{}('pg_catalog.{}',%(query)s)").format(
                                    sql.SQL(grammar), sql.SQL(language)
                                )
                                conditions.append(
                                    sql.SQL("{} @@ {}").format(sql.Identifier(column), query)
                                )
                                ranks.append(
                                    sql.SQL("{}({},{},32)").format(
                                        sql.SQL(ranker), sql.Identifier(column), query
                                    )
                                )
                            statement = sql.SQL(
                                "SELECT document,lo,hi,GREATEST({ranks}) score FROM comparison "
                                "WHERE strategy=%(strategy)s AND ({conditions}) "
                                "ORDER BY score DESC,document,ordinal LIMIT 10"
                            ).format(
                                ranks=sql.SQL(",").join(ranks),
                                conditions=sql.SQL(" OR ").join(conditions),
                            )
                            hits = connection.execute(
                                statement, {"query": question["query"], "strategy": strategy}
                            ).fetchall()
                            elapsed = (perf_counter() - started) * 1000
                            matched = [
                                {
                                    gold["group"]
                                    for gold in question["evidence"]
                                    if gold["document"] == hit[0]
                                    and hit[1] <= gold["start"]
                                    and hit[2] >= gold["end"]
                                }
                                for hit in hits
                            ]
                            metrics = measure({e["group"] for e in question["evidence"]}, matched)
                            per_query.append(
                                dict(
                                    id=question["id"],
                                    metrics=metrics,
                                    hit_count=len(hits),
                                    latency_ms=round(elapsed, 4),
                                )
                            )
                        answerable = [q["metrics"] for q in per_query if q["metrics"] is not None]
                        averages = {
                            m: statistics.mean(q[m] for q in answerable) for m in answerable[0]
                        }
                        unsupported = [q for q in per_query if q["metrics"] is None]
                        results.append(
                            dict(
                                strategy=strategy,
                                configuration=config,
                                grammar=grammar,
                                ranker=ranker,
                                metrics=averages,
                                empty_no_answer=sum(q["hit_count"] == 0 for q in unsupported),
                                answerable=len(answerable),
                                unanswerable=len(unsupported),
                                chunk_count=sum(row[0] == strategy for row in rows),
                                per_query=per_query,
                            )
                        )
    # Stable preference order in the experiment list resolves exact metric ties.
    best = max(
        results,
        key=lambda r: (
            r["metrics"]["recall@5"],
            r["metrics"]["mrr@10"],
            r["metrics"]["ndcg@10"],
            r["empty_no_answer"],
        ),
    )
    selected = {key: best[key] for key in ("strategy", "configuration", "grammar", "ranker")}
    selected.update(
        size=1000,
        overlap=150,
        normalization=32,
        top_k=10,
        selected_using="development only",
        frozen_inputs=freeze["files"],
    )
    target = destination / "results"
    target.mkdir(parents=True, exist_ok=True)
    (target / "development.json").write_text(json.dumps(results, indent=2) + "\n")
    (destination / "selected.json").write_text(json.dumps(selected, indent=2) + "\n")
    print(
        "Development-only selected profile:",
        selected["strategy"],
        selected["configuration"],
        selected["grammar"],
        selected["ranker"],
        best["metrics"],
    )
    print("Configurations compared:", len(results), "development questions:", len(questions))


if __name__ == "__main__":
    main()

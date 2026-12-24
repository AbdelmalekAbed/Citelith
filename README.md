# Citelith

**Local-first document search with verifiable sources**

[![Portable checks](https://github.com/AbdelmalekAbed/Citelith/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/AbdelmalekAbed/Citelith/actions/workflows/ci.yml)

[Demo and screenshots](docs/portfolio/demo.md) · [Architecture](docs/portfolio/architecture.md) · [Local setup](docs/setup.md) · [Evaluation](#retrieval-results)

When a supplier agreement says 30 days and its amendment says 45, a ranked list only gets you halfway. Citelith finds the relevant passages, puts them side by side and takes you back to the exact source location. You can check the wording before deciding which document to trust.

### See Citelith in action

A 57-second walkthrough of source comparison, semantic search and cross-language retrieval.

<video controls playsinline preload="metadata" width="480" src="recordings/Citelith-Demo.mp4"></video>

[Watch the demo (MP4)](recordings/Citelith-Demo.mp4)

![Citelith comparing an amendment that sets a 45-day payment period with the agreement that sets 30 days](docs/portfolio/screenshots/source-comparison.png)

*The current interface with fictional documents and passages retrieved by the local model. [Follow the walkthrough and see all six screens](docs/portfolio/demo.md).*

## What you can do

- **Build a private library.** Upload TXT, Markdown, text-based PDF or supported DOCX files. Extract and index text with line, page or structural references. Scanned documents are not supported because there is no OCR.
- **Search by wording or meaning.** Start with model-free lexical search. Add local multilingual E5 embeddings for semantic search or combine both rankings with hybrid search.
- **Check the evidence.** Inspect indexing coverage, compare passages and open the source at the cited range. Generative QA is disabled. Citelith leaves conflicting evidence visible for you to assess.

![Hybrid search ranking the supplier agreement and its payment amendment above other documents](docs/portfolio/screenshots/hybrid-search.png)

## Architecture

```mermaid
flowchart LR
    UI[React + TypeScript] <--> API[FastAPI]
    API <--> Files[Private originals]
    API <--> Parser[Isolated PDF and DOCX extraction]
    API <--> DB[(Restricted PostgreSQL + pgvector)]
    DB <-->|Jobs and vectors| Worker[Async CPU worker]
    Worker <--> E5[Isolated E5 model]
    API <-->|Query embedding| Worker
    DB --> Search[Lexical, semantic and hybrid ranking]
    Search --> Verify[Source and access checks]
    Verify --> API
```

The Vite frontend talks to a Python API built with FastAPI, Pydantic and SQLAlchemy. PostgreSQL stores the searchable text, vectors and durable job state. The worker publishes a complete set of vectors together, so interrupted jobs leave lexical search usable. [Follow a passage through the system](docs/portfolio/architecture.md).

## Run locally

1. On Linux, follow the [verified Python 3.13 writer setup](docs/setup.md#verified-binary-writer) with uv, then [install dependencies](docs/setup.md#first-setup-and-dependency-resolution) with Node 24.16.0 and npm. Existing installations need a [separate environment](docs/setup.md#distribution-upgrade).
2. Use Docker Compose to [initialize a fresh PostgreSQL 18 and pgvector instance](docs/setup.md#database-initialization), provision restricted roles and run the documented checks. Have a [local application account](docs/authentication.md) ready.
3. From the checkout root, start each command in a separate terminal. Keep the verified environment active in the API terminal.

```bash
uv run --no-sync uvicorn evidoc.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
npm --prefix frontend run dev
```

Open `http://127.0.0.1:5173`, sign in and [try the payment terms demo](docs/portfolio/demo.md). Lexical search works immediately after indexing. Semantic, Hybrid and Evidence Discovery require the [separate CPU runtime, weights and worker](docs/embedding-worker.md#provision-and-operate). The [Python import name](docs/publication-notes.md#compatibility) remains unchanged for compatibility.

## Retrieval results

The [historical P3.2-E held-out run](docs/reports/P3.2-E-held-out-report.md) used 40 fictional English and French questions. For the 32 with supporting evidence, how often did the top five passages contain **all required evidence**?

| Historical method | Complete coverage | Precision@5 |
| --- | ---: | ---: |
| Lexical v1 | 2 of 32 | 0.013 |
| Semantic | 26 of 32 | 0.206 |
| Hybrid | 26 of 32 | 0.206 |

All six semantic misses crossed languages. Hybrid produced the same rankings as Semantic on all 40 queries because Lexical returned nothing on 38 and reinforced the top result on two. This small synthetic study cannot establish a fusion advantage or predict performance on other libraries.

**Development only.** The [P3.3b lexical correction](docs/reports/P3.3b-lexical-correction-report.md) added partial matches. On a separate development set, lexical Recall@5 rose from 0.031 to 0.625. All eight unsupported questions also returned results. The exposed held-out set cannot provide a fresh blind test of this change.

## Verification and privacy

The [complete release command](docs/release-verification.md) passed locally on 23 December 2026. All **824 unique tests** passed, with no failures, skips or flaky cases. The tested revision was `afbaeec`. A later cleanup of commit messages gave it the ID `4092c79` in this repository, with [identical files](docs/publication-notes.md#release-gates).

| Suite | Passed |
| --- | ---: |
| Backend unit | 184 |
| Backend integration | 434 |
| Frontend | 174 |
| Chrome, including three accessibility regressions | 32 |

Eleven integration gates also passed. They repeat cases from the table and add nothing to the total. The run verified the isolated parser and the local E5 model, then removed its test databases. Later commits change documentation only.

GitHub Actions separately runs the portable checks: linting, type checks, backend tests that need no database or parser runtime, frontend tests, the production build, and documentation and secret checks. They [passed on `84c74cd`](https://github.com/AbdelmalekAbed/Citelith/actions/runs/51472404669) in 1m 15s. The rewritten candidate awaits hosted CI. They do not cover PostgreSQL, the isolated parser, the E5 model or Chrome, so the local release command remains the full check.

Citelith is intended for local use. Public hosting of the application remains blocked pending deployment and security review.

[Workspace access checks](docs/tenant-isolation.md), restricted roles and forced row-level security protect document access. Originals stay outside the web root. The application keeps no search history. Operators must protect host access, database logs and backups. [Security boundaries and deletion](docs/portfolio/architecture.md#trust-boundary)

## License and credits

The [MIT License](LICENSE) covers eligible original code, documentation and evaluation data. See [third-party terms](THIRD_PARTY_NOTICES.md). Development and fictional evaluation authoring included [AI assistance](docs/publication-notes.md).

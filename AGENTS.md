# Contributor and coding agent guidance

Citelith 0.1.0 is released. The upload, extraction, indexing, embedding, search and evidence discovery workflows are complete for local use. Generated answers are disabled, and public hosting is blocked pending deployment and security review.

Read the [architecture](docs/portfolio/architecture.md), [setup guide](docs/setup.md) and [decisions](DECISIONS.md) before changing code. [Project state](PROJECT_STATE.md) and the milestone reports are historical records. Their stop notices and pending reviews describe the project at that date.

## Stack and layout

- `backend/src/evidoc`: modular FastAPI and Pydantic application, synchronous SQLAlchemy and psycopg persistence, Alembic migrations. The import name predates the Citelith name and stays for [compatibility](docs/publication-notes.md#compatibility).
- `frontend/src`: strict TypeScript, React and Vite with accessible, semantic UI.
- `evals`: frozen corpora, annotations and recorded results. `spikes`: isolated experiments outside the application.

## Rules that protect users

- Runtime credentials never own schemas and never have superuser, BYPASSRLS, DDL or privileged SET ROLE access. Keep forced row-level security and composite workspace foreign keys on every workspace table.
- Parse PDF and DOCX files only in the bounded seccomp child. Run embedding inference only in the isolated CPU child.
- Preserve exact source provenance, atomic publication, immediate denial after deletion, and redaction of derived text before originals are purged.
- Keep secrets, document text and database objects out of API errors and logs. Never print, commit or embed credentials.

## Rules that protect the evidence

- Never edit frozen evaluation files, rerun a held-out set as if it were unseen, or tune parameters on it.
- Database tests use only the recorded disposable database, never application data.
- Report passed, failed, skipped and not run separately. Label mocked tests. Never invent a test or benchmark result.

## Before proposing a change

1. Use type annotations, small explicit interfaces, Ruff and strict mypy in Python, and strict TypeScript in the frontend.
2. Run the portable checks listed in the [CI workflow](.github/workflows/ci.yml). For changes to the application, database, parser or worker, also run the [complete local release command](docs/release-verification.md).
3. Update the affected guide and the [changelog](CHANGELOG.md).
4. Review staged files and run `python3 scripts/check_secrets.py`.

Publishing, pushing, paid services, visibility changes and destructive data operations need the owner's explicit approval. So do new inference, retrieval or deployment features.

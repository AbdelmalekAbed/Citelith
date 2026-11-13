# Evidoc engineering guidance

Codex is the sole implementation agent. The user owns product decisions and phase authorization; ChatGPT independently reviews deliverables. Current authorized scope: **P1.1 only**, engineering foundation. P1.A/authentication and all later milestones require separate authorization.

P1.1 final verification recommends PASS, awaiting ChatGPT independent review and user acceptance. Real PostgreSQL/pgvector, migrations, all nine database tests, restricted roles, live readiness and persistence across a user-operated restart passed. Database tests use direct TCP through sanctioned host execution; Docker administration remains user-operated. Current evidence is in PROJECT_STATE.md and the final verification report. P1.1 does not prove future tenant isolation or authorize later milestones.

Read [project state](PROJECT_STATE.md), [decisions](DECISIONS.md), [backlog](docs/phase-0/09-milestone-backlog.md) and the relevant Phase 0 specifications before changes. Historical specification approval notices do not override newer explicit user authorization.

- Modular FastAPI/Pydantic backend, synchronous SQLAlchemy/psycopg business persistence, Alembic; React/TypeScript/Vite frontend; PostgreSQL/pgvector. Future async identity persistence is isolated and must first pass P1.A. Do not add empty modules, ML libraries, workers, auth or tenant schemas prematurely.
- Use Python type annotations, small explicit interfaces, Ruff formatting/linting and strict mypy. Use strict TypeScript and accessible semantic UI. Keep secrets and database objects out of API error details and logs.
- Runtime credentials never own schemas or have superuser/BYPASSRLS/DDL/privileged SET ROLE access. Future workspace filtering, forced RLS, provenance and deletion rules are non-negotiable but are not implemented/proven by P1.1.
- Routine tests must not invoke real inference or paid APIs. Run relevant backend/frontend/database checks; identify mocked tests explicitly and never substitute them for real integration evidence. Report passing, failing, skipped and NOT RUN separately. Never invent test or benchmark results.
- Update PROJECT_STATE.md, DECISIONS.md, CHANGELOG.md and the milestone report with concrete changes, commands, results, limitations and reproduction instructions. Use the mandatory phase reporting protocol and requested engineering report.
- Never print, commit or embed secrets. No paid service, cloud provisioning, remote repository creation, publishing, Git push, visibility change or destructive data operation without explicit applicable authorization. Do not remove protected environment metadata to work around permissions.
- Review staged changes/ignore rules and scan for secrets/generated files before local commits. Stop after the authorized milestone report; do not advance automatically.

Setup and check commands are in [the setup guide](docs/setup.md). Existing applicable agent instructions take precedence where appropriate; user instructions take precedence over local guidance.

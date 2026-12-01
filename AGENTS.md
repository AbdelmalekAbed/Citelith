# Evidoc engineering guidance

Codex is the sole implementation agent. The user owns product decisions and phase authorization; ChatGPT independently reviews deliverables. P1.1 is approved. The user's 2026-12-01 **P1.A.2 authorization** accepted the P1.A incompatibility finding and permitted only an isolated SQLAlchemy 2.0.58 authentication experiment. P1.2 and all later milestones remain unauthorized.

P1.A.2 recommends **A — ADOPT CANDIDATE FOR REVIEW**, not automatic application adoption. The independent environment/lock under spikes/p1a2 passed 57 real-PostgreSQL/ASGI compatibility, security and concurrency cases, zero skips. The unchanged foundation passed its 31 tests under both the original 2.1 and isolated 2.0 environments. Disposable schema/roles/private state were removed. Public manager override, digest Strategy, explicit CSRF and a credential-invalidation trigger are experimental only; maintenance/transaction caveats are documented. Do not downgrade root dependencies, mount experimental routes, implement an alternative or start P1.2. Current evidence is in PROJECT_STATE.md and the P1.A.2 report; await independent review.

Read [project state](PROJECT_STATE.md), [decisions](DECISIONS.md), [backlog](docs/phase-0/09-milestone-backlog.md) and the relevant Phase 0 specifications before changes. Historical specification approval notices do not override newer explicit user authorization.

- Modular FastAPI/Pydantic backend, synchronous SQLAlchemy/psycopg business persistence, Alembic; React/TypeScript/Vite frontend; PostgreSQL/pgvector. Future async identity persistence is isolated and must first pass P1.A. Do not add empty modules, ML libraries, workers, auth or tenant schemas prematurely.
- Use Python type annotations, small explicit interfaces, Ruff formatting/linting and strict mypy. Use strict TypeScript and accessible semantic UI. Keep secrets and database objects out of API error details and logs.
- Runtime credentials never own schemas or have superuser/BYPASSRLS/DDL/privileged SET ROLE access. Future workspace filtering, forced RLS, provenance and deletion rules are non-negotiable but are not implemented/proven by P1.1.
- Routine tests must not invoke real inference or paid APIs. Run relevant backend/frontend/database checks; identify mocked tests explicitly and never substitute them for real integration evidence. Report passing, failing, skipped and NOT RUN separately. Never invent test or benchmark results.
- Update PROJECT_STATE.md, DECISIONS.md, CHANGELOG.md and the milestone report with concrete changes, commands, results, limitations and reproduction instructions. Use the mandatory phase reporting protocol and requested engineering report.
- Never print, commit or embed secrets. No paid service, cloud provisioning, remote repository creation, publishing, Git push, visibility change or destructive data operation without explicit applicable authorization. Do not remove protected environment metadata to work around permissions.
- Review staged changes/ignore rules and scan for secrets/generated files before local commits. Stop after the authorized milestone report; do not advance automatically.

Setup and check commands are in [the setup guide](docs/setup.md). Existing applicable agent instructions take precedence where appropriate; user instructions take precedence over local guidance.

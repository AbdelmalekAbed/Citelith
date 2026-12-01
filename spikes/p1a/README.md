# P1.A compatibility assessment

Historical snapshot. The separately authorized P1.A.2 experiment now has its own directory/environment and report at docs/reports/P1.A.2-authentication-compatibility-report.md. It does not change this negative current-foundation result or authorize a main-application downgrade.

Assessment date: 2026-11-30. **OPTION B — REVISE DESIGN; authentication feasibility remains BLOCKED.**

The authorized stop condition was reached before an executable authentication spike: FastAPI Users' current official SQLAlchemy adapter requires SQLAlchemy >=2.0,<2.1; the approved foundation uses 2.1.8. No authentication package was installed, no route added, and no identity role/schema or session table created. This directory contains diagnostic inputs/evidence only, outside the built application package.

From repository root, with the existing isolated uv tool and public registry access:

```bash
mkdir -p .cache/p1a-assessment
UV_CACHE_DIR="$PWD/.cache/uv" .cache/bin/uv pip compile spikes/p1a/requirements-current.in --python-version 3.13 --output-file .cache/p1a-assessment/reproduced-current.txt
```

Expected exit **1**, incompatible SQLAlchemy requirements. This is the negative compatibility result, not a passing authentication test.

Metadata-only proposed revision:

```bash
UV_CACHE_DIR="$PWD/.cache/uv" .cache/bin/uv pip compile spikes/p1a/requirements-sqlalchemy20-control.in --python-version 3.13 --output-file .cache/p1a-assessment/reproduced-control.txt
```

Observed exit **0**, 38 packages, SQLAlchemy 2.0.58. The control is not installed or approved for application use. Resolver success does not prove supported runtime behavior, security, async/sync cleanup or PostgreSQL-backed sessions. Transitive resolution is a dated assessment, not a production lock.

The adjacent assessment.json records inspected package versions, wheel hashes and results. The full report is docs/reports/P1.A-authentication-feasibility-report.md. Await independent review and explicit authorization for the proposed isolated 2.0 continuation or another revised approach. Do not modify the foundation lock, bypass declared dependency bounds, implement a replacement adapter or start P1.2 automatically.

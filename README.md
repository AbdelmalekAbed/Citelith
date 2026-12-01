# Evidoc

Evidence-first document intelligence. Internal working name; public branding and licensing remain undecided.

**P1.2a authentication integration: PASS recommended, awaiting independent ChatGPT review.** The application uses one SQLAlchemy 2.0.58 baseline with FastAPI Users 15.0.5 and official adapter 7.0.0. All 104 backend tests passed without skips, including 57 integrated authentication cases and the original nine real PostgreSQL cases. Five frontend tests, typing, lint/format and build passed. P1.2b remains unauthorized.

The local foundation includes health/readiness, a React service-status shell, PostgreSQL/pgvector and migrated private identity storage. Four backend authentication routes exercise digest-only sessions, CSRF and restricted identity/business persistence. No login UI, public registration, workspace/tenant policies, uploads, retrieval or inference. This is local acceptance evidence, not production security certification.

- [Setup and verification](docs/setup.md)
- [Current project state](PROJECT_STATE.md)
- [Engineering decisions](DECISIONS.md)
- [P1.1 engineering report](docs/reports/P1.1-engineering-report.md)
- [P1.1 recovery report](docs/reports/P1.1-recovery-report.md)
- [P1.1 final verification report](docs/reports/P1.1-final-verification-report.md)
- [P1.A authentication feasibility report](docs/reports/P1.A-authentication-feasibility-report.md)
- [P1.A.2 authentication compatibility report](docs/reports/P1.A.2-authentication-compatibility-report.md)
- [P1.2a authentication integration report](docs/reports/P1.2a-authentication-integration-report.md)
- [Authentication API and security boundaries](docs/authentication.md)
- [Product requirements](docs/phase-0/01-prd.md)
- [Architecture](docs/phase-0/02-architecture.md)
- [Milestone backlog](docs/phase-0/09-milestone-backlog.md)

Current authorization: P1.2a only. Stop for independent review and explicit next-milestone authorization. No public deployment, remote creation or push is authorized.

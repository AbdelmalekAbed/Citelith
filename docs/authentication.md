# Authentication contract and security boundaries

P1.2a is approved for local development; P1.2b frontend is approved for local development. P1.3a adds separately reviewed [workspace APIs/RLS](tenant-isolation.md); me remains UUID-only. No full tenant authorization or production certification. Architecture/maintenance decision: [DECISIONS](../DECISIONS.md); measured acceptance: [report](reports/P1.2a-authentication-integration-report.md).

## Routes and client sequence

All routes use `/api/v1/auth`, no query parameters, no-store responses and the existing generic problem format/request ID. No registration, reset, invitations, admin or workspace routes.

| Route | Input | Success | Failure examples |
| --- | --- | --- | --- |
| GET /csrf | Existing session or preauth HttpOnly cookie | 200 `{csrf_token}` and anonymous preauth cookie when needed | foreign origin 403, invalid session 401, throttle 429 |
| POST /login | Form username/password; preauth cookie; X-CSRF-Token; trusted Origin or Referer | 204, session cookie; preauth cookie cleared | credential failure 401, preauth/source failure 403, invalid form 422 |
| GET /me | Session cookie | 200 `{id}` only | unauthenticated/revoked 401 |
| POST /logout | Session cookie; rotated X-CSRF-Token; trusted Origin or Referer | 204, session revoked and cookie cleared | source/CSRF failure 403, invalid session 401 |

Call csrf anonymously, send the returned CSRF value in the login header, then bootstrap csrf again after login before logout. The bearer credential is set only in an HttpOnly cookie; never copy it into JSON, localStorage, logs or URLs. The CSRF token intentionally appears in its bootstrap response and should remain in client memory. GET /me uses a frozen identity and a revalidated synchronous business transaction; it returns no user profile or tenant information.

## Cookies, origin and multi-tab policy

HTTPS policy uses `__Host-evidoc_session`/`__Host-evidoc_preauth`, Secure, HttpOnly, SameSite=Lax, Path=/ and no Domain. Session lifetime is 3600 seconds on server and cookie; anonymous preauth expires after 600 seconds. No sliding lifetime. Local HTTP requires explicit `EVIDOC_AUTH_ALLOW_HTTP_LOOPBACK=true` and a loopback `EVIDOC_AUTH_ORIGIN` (default development URL http://127.0.0.1:5173); local cookie names have `_local` and intentionally omit Secure. Core settings default to HTTPS/HTTP opt-out; the setup helper enables only explicit local development.

Origin matching uses the configured full origin, not forwarded headers. If Origin is present it must match exactly; only its absence permits an equally trusted parsed Referer. Mutation requests without either are rejected. No CORS allowance is installed. Cross-site bootstrap metadata is rejected; same-origin GET without Origin/Referer is allowed under the browser same-origin policy. Auth Host hostname must match the configured hostname; Vite API/backend ports differ intentionally. Query input is rejected. Declared POST Content-Length is limited to 4096; this is not a deployment-grade streaming body limit, which belongs at the reviewed proxy/server boundary.

Bootstrap rotates the CSRF digest, invalidating earlier tokens for the same preauth/session, including another tab. Current client policy: keep tokens in memory, refresh after login and a CSRF rejection, coordinate refresh across tabs and permit at most one deliberate retry only if rejection proves the operation never ran. A lost response or arbitrary 401/500 must not trigger blind replay of non-idempotent work. A confirmed 401 on csrf/me/logout expires the invalid HttpOnly session cookie server-side; bootstrap can then safely repeat GET once. Invalid login does not clear a session. No browser script manipulates the cookie. P1.2b implements and verifies this client coordination; see the [frontend/browser guide](frontend-authentication.md).

## Database and transaction boundaries

NOLOGIN evidoc_owner owns identity tables; evidoc_identity has only schema USAGE/table CRUD. Business evidoc_runtime cannot read password hashes or session/preauth records. Its only identity check is evidoc.session_valid(UUID,UUID), a boolean SECURITY DEFINER function owned by non-owner NOLOGIN evidoc_session_fn with fixed path, qualified relations, narrow column grants and no PUBLIC EXECUTE/DDL. The credential-change trigger is SECURITY INVOKER and revokes sessions on password hash change/deactivation in the same transaction. Reactivation does not restore old sessions; upgrading a hash also conservatively revokes older sessions.

The public manager uses Argon2id (64 MiB, three iterations, parallelism one), missing-user dummy verification and a capacity limiter of two workers. Unknown hash encodings and invalid/inactive users receive generic rejection. A locked current-hash recheck prevents an upgrade from overwriting a concurrent password change. Official adapter upgrade commits precede the separate issuance transaction. That transaction locks preauth and user rows, rechecks expiry/CSRF/activity/hash, consumes preauth and inserts only token/CSRF SHA-256 digests before returning the session cookie. Concurrent use of one preauth permits one winner.

Async identity and sync business pools each allow two connections with no overflow and bounded timeouts. Identity ORM objects remain inside async sessions; only immutable UUID Actor values cross into sync code. READ COMMITTED business transactions check validity at entry and before commit. Failure/cancellation rolls back and returns checked-out connections. A revocation committed after the final check cannot recall committed work or delivered bytes; no distributed atomicity or strict future tenant authorization is claimed.

Cleanup removes at most 100 expired/old-revoked sessions and 100 expired preauth records per call; active sessions remain. Bootstrap calls cleanup, and an explicit maintenance command is available; no background worker/scheduler exists. Capacity limits and 20 login/30 bootstrap requests per minute are per-process, not distributed or per-account brute-force protection.

## Local development identity

After setup/provision/migrations, an ordinary interactive terminal may run:

```bash
uv run --no-sync python -m evidoc.auth.manage create-development-user --email developer@example.com --confirm-local
```

Enter a new password at the hidden prompts (12–1024 characters); do not put it in a command, environment variable, script or report. The command requires explicit confirmation, environment=local, database=evidoc, loopback DB host and explicit local HTTP policy. It rejects HTTPS/public configurations and noninteractive input, never seeds automatically, never overwrites an existing identity and creates no superuser. API startup never invokes this command. No main-database identity was created during acceptance. P1.2b verified the real positive interactive CLI through a private PTY only in the exact recorded disposable test database (environment=test); it retains all confirmation/loopback/interactive restrictions. Generated browser credentials remain owner-private and are removed with that database.

Bounded maintenance, without removing active sessions:

```bash
uv run --no-sync python -m evidoc.auth.manage cleanup-expired
uv run --no-sync python scripts/check_auth_database.py
```

## Future review gates

P1.2b implemented local client login/session/CSRF UX and real Chrome two-tab/recovery tests; see its [report](reports/P1.2b-frontend-authentication-report.md). Explicitly schedule real browser/TLS/cookie/proxy trust/body-limit checks before any exposure, distributed abuse protection/credential policy, dependency advisory review and identity-secret rotation/backup/restore before deployment. P1.3a verifies workspace/membership RLS and cross-workspace denial only; future document authorization and stronger business transaction serialization require separate scope. No endpoint here authorizes a workspace or accesses documents.

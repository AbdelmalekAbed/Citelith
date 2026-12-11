# Frontend authentication and browser verification

Current P2.1 status (2026-12-11): P1.3b was approved locally; secure TXT/Markdown originals are implemented, PASS recommended awaiting independent review. The historical contracts/evidence below remain valid for their original scope; [documents](documents.md) and the [P2.1 report](reports/P2.1-secure-document-foundation-report.md) describe new document RLS/storage/UI and current270/70/14 regressions. No extraction/RAG/member administration/deployment.


P1.2a backend is approved for local development. P1.2b is approved for local development. P1.3a is approved locally. P1.3b adds the [workspace frontend](workspace-frontend.md), awaiting review; auth contracts stay unchanged. The [report](reports/P1.2b-frontend-authentication-report.md) separates mocked component, actual database and actual browser evidence. No full tenant/workspace, document/RAG or deployment authorization.

## Client contract

React Authentication renders a typed SessionClient snapshot through useSyncExternalStore: checking, anonymous, authenticated or uncertain; mutations have a synchronous duplicate-submission guard. Native labeled required email/password fields, autocomplete, visible keyboard focus, generic alerts and responsive layout are used. Password input clears on submission. The original five service-status cases exercise the extracted unchanged ServiceConnection behavior.

GET me restores a session on load/refresh. Only a validated UUID is displayed, never profile/workspace data. Confirmed 401 conceals identity and returns to login; server expires invalid HttpOnly cookies on csrf/me/logout. Fresh anonymous CSRF is obtained before login, then login POST, me verification and authenticated CSRF rotation complete the transition. Explicit logout obtains fresh CSRF and changes to signed-out only after 204 or a confirmed invalid-session response (shown as expired rather than successful logout).

Browser manages the same-origin HttpOnly session cookie; no JavaScript cookie access, token localStorage/sessionStorage/IndexedDB or storage-event credential sharing. CSRF lives only in private controller memory. All requests use same-origin credentials/no-store, request/lock waiting is bounded. No passwords/CSRF/cookies appear in messages, URLs or application logs. Invalid response data and server failures display generic feedback.

## Tabs, retries and uncertainty

Web Locks serialize a whole auth operation per origin when available; BroadcastChannel sends only `{type: session}` or `{type: csrf}` hints. Known session changes immediately remove the old identity, then GET me verifies server truth. A CSRF hint only invalidates memory, never initiates a competing bootstrap. Session reads/focus checks do not rotate CSRF. Explicit mutations bootstrap afresh, so tabs need not exchange tokens.

A received 403 from these protected endpoints proves rejection before mutation: bootstrap and retry once, then stop. No network/timeout/5xx mutation replay. Lost login/logout responses produce an uncertain view with no identity and an explicit Check session action. Failed logout is not proof of revocation; the UI says the session may still be active. After a check, a fresh intentional action is required. Cancellation of GET does not authorize replay of a POST.

Focus/visibility and 30-second polling while visible revalidate without CSRF rotation. These background rechecks keep the verified view on screen while checking and publish only an actual state change; a 401 or failed check still conceals identity as before, and cross-tab session hints still conceal immediately. (Previously a focus recheck blanked the view, which unmounted the documents form and discarded a just-chosen upload file when the native file picker returned focus.) Without BroadcastChannel, another tab's change is detected on focus or a visible poll; without Web Locks, bounded server-side CSRF recovery remains, but cross-tab serialization is not promised. Sleeping/hidden tabs cannot guarantee immediate delivery; the server still authorizes every request. Known changes hide identity immediately. No membership/tenant data is displayed or authorized here.

## Ordinary local use and intentional account creation

Start the existing database if needed using the approved setup, initialize private config, provision the identity role and migrate; see [setup](setup.md). Do not reset volumes. Start backend on loopback 8000 and Vite on 5173, then open http://127.0.0.1:5173.

The user intentionally creates a local development account in a terminal:

```bash
uv run --no-sync python -m evidoc.auth.manage create-development-user --email developer@example.com --confirm-local
```

Enter a unique password at the two hidden prompts (12–1024 characters). Never use a command-line password, committed example credential or public signup. The CLI requires local environment/database, explicit confirmation, loopback DB and explicit loopback HTTP policy, plus an interactive terminal. It never overwrites an existing account or creates an admin. No main account was created by automated verification.

## Automated actual-browser reproduction

Prerequisites: existing PostgreSQL, root locked Python dependencies, Node 24.16.0, npm locked dependencies and installed Google Chrome. The tested system Chrome is 158.0.8127.88; exact Playwright is 1.65.1. Only approximately 19 MiB JS packages were added. Browser binaries were not installed/downloaded. Missing Chrome is an explicit failure, not a skipped test. Do not install a large browser without approval.

Run from repository root with ports 8000/5173 free:

```bash
uv sync --locked
PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm --prefix frontend ci --ignore-scripts
uv run --no-sync python scripts/auth_test_database.py create
EVIDOC_RUN_DB_TESTS=1 EVIDOC_RUN_AUTH_TESTS=1 uv run --no-sync pytest
uv run --no-sync python scripts/check_auth_integration.py
uv run --no-sync python scripts/check_integration.py
uv run --no-sync python scripts/prepare_browser_identity.py
uv run --no-sync python scripts/prepare_workspace_browser.py
PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm --prefix frontend run test:browser
python3 scripts/check_secrets.py
# After successful inspection, remove only recorded test DB and private browser state:
uv run --no-sync python scripts/auth_test_database.py drop
```

Do not run backend auth tests concurrently with browser tests: both intentionally share the recorded disposable database, and backend fixtures reseed only that database. Run prepare_browser_identity after backend tests. It drives the actual CLI through a private PTY using a generated password, then verifies a non-admin row. CLI test mode permits only the exact recorded disposable database; arbitrary test names, absent/mismatched state, public HTTPS and missing confirmation are rejected. Private `.cache/p1.2b/browser-identity.json` is exclusive, owner-readable only, never a committed account. On failure it is retained for diagnosis; do not overwrite or reset main. Guarded database drop verifies owner and matching browser state, then removes both fixture files.

Playwright starts/stops only its own loopback backend and Vite servers, refuses already occupied servers, uses actual production app/migrations/restricted identities and no raw-token fixtures. The runner executes six existing auth and four workspace tests in separate fresh server lifetimes, without retries/skip, preserving backend throttles. Browser logs/results/screenshots remain ignored under .cache/p1.2b; traces/video are disabled to avoid credential-bearing captures. The lost-logout test actually commits through the server before dropping its response. Selected network/503 routes are deliberately fault-injected; normal login, cookies, refresh, expiry and CSRF rejection still hit real PostgreSQL. Results are not attributed to mocked component fetch tests.

## Manual browser checklist

These human/assistive-technology checks remain NOT RUN; the automated Chrome journey separately covers the functional path:

1. Open the local URL; check initial loading, service status, responsive layout and visible focus/skip link. Submit empty fields and verify native validation.
2. Try wrong credentials; verify generic feedback and no password in URL, logs or persistent storage. Sign in intentionally and verify the restrained shell/account ID.
3. Refresh; session should restore. Open a second tab. Sign out in one and confirm both conceal identity, then sign in again and confirm the peer updates.
4. Rotate CSRF using a same-origin request, without copying the value; logout must safely obtain a fresh token. Automated tests additionally rotate between bootstrap and POST to force real 403 recovery.
5. Temporarily disconnect during logout. Do not assume revocation; verify the uncertainty message, reconnect, Check session and intentionally retry only if still signed in.
6. Sign out; unauthenticated GET /api/v1/auth/me must be 401. Inspect HttpOnly/SameSite/path/local Secure policy in DevTools without copying cookies/passwords/CSRF. Check for unexpected console/page errors.

Chrome screenshots were generated and visually inspected by Codex: desktop active-session shell, mobile empty login; kept ignored rather than committing fixture identifiers/binary artifacts. Full-page mobile capture verifies scroll layout rather than fitting every field into one viewport. No human accessibility certification.

## Remaining security gates

This is loopback HTTP. TLS/Secure/__Host delivery, reverse-proxy/forwarding/body limits, CSP/deployment headers, distributed abuse prevention, account recovery/rotation, backup/restore, dependency monitoring and tenant/RLS authorization are not complete. Specify and authorize those gates before public exposure. No later milestone is started by these instructions.

API/backend reference: [authentication contract](authentication.md). Platform references: [Playwright browser channels](https://playwright.dev/docs/browsers), [Web Locks](https://developer.mozilla.org/en-US/docs/Web/API/Web_Locks_API), [BroadcastChannel](https://developer.mozilla.org/en-US/docs/Web/API/Broadcast_Channel_API).

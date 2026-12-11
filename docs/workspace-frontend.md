# Workspace frontend — P1.3b

Current P2.1 status (2026-12-11): P1.3b was approved locally; secure TXT/Markdown originals are implemented, PASS recommended awaiting independent review. The historical contracts/evidence below remain valid for their original scope; [documents](documents.md) and the [P2.1 report](reports/P2.1-secure-document-foundation-report.md) describe new document RLS/storage/UI and current270/70/14 regressions. No extraction/RAG/member administration/deployment.


P1.3a was approved for local development; P1.3b implementation awaits independent review. Read the [Stage A source review](decisions/P1.3b-source-review.md), [report](reports/P1.3b-workspace-frontend-report.md) and [backend tenant contract](tenant-isolation.md). No membership administration, documents, inference/RAG or deployment.

## Screens and server authority

After session restoration, the main screen loads actual authorized workspaces. Empty state offers intentional creation; nonempty lists display names/roles and cursor Load more. One accessible workspace can be selected automatically, but only after a fresh detail GET; multiple spaces can be explicitly selected/switched. A restored selector can reference a workspace beyond the first list page, and is always independently authorized. The existing account/session/logout panel remains.

WorkspacesClient owns loading/ready/uncertain state, immutable server snapshots, selected detail, cursor, busy guard and one pending creation intent. It subscribes to SessionClient rather than independently managing authentication. Existing HttpOnly cookies, bounded same-origin transport, Web Locks, CSRF bootstrap/rotation and BroadcastChannel are reused. A new credential-free workspaces hint requests fresh server data after creation; no names/roles/IDs/tokens cross the channel.

Names/roles are display data, not trusted authorization claims. Known session uncertainty/logout/account change immediately clears or conceals snapshots; stale responses cannot publish them afterward. Focus/visible polling and hints reauthorize through existing session coordination. Focus/poll reauthorization is quiet: it fetches the same fresh list/detail but republishes only when access, role, list or notice changed, so an unchanged workspace does not remount Documents or discard in-progress input. Revocation/archive/role change still update the view; failures still conceal. A confirmed404 removes selection/name/role and refreshes the authorized list. Network errors do not claim selection succeeded. Without notification support, detection waits for focus/visible polling; server checks still govern every request.

## Preferences and privacy

No localStorage/sessionStorage/IndexedDB use. The URL fragment may contain only account/workspace/request UUIDs. Account binding is checked against freshly authenticated me, then detail authorized before display; mismatched binding clears the preference. Manually changing the hash triggers fresh verification, never membership assignment. Roles, names, passwords, session bearers and CSRF never enter the fragment or history state. UUID selectors/idempotency keys are not credentials and cannot override server authorization.

Normal navigation uses replaceState so the application does not build a preference history. Skip/switch controls focus their targets without corrupting selection; home reload preserves pending recovery. Confirmed logout/account change clears the preference. Deliberate URL deletion/leaving the app can discard recovery; inspect the accessible list before an intentional new creation. This is a local user preference, not a secure storage mechanism.

## Creation and ambiguity

The form validates a bounded nonempty name and blocks duplicate submissions synchronously. Each intentionally new creation gets one crypto UUID Idempotency-Key. Names stay in memory; the pending key stays in the identity-bound fragment until confirmed. Only a definite403 proving rejection permits one same-key/body CSRF refresh/retry. Confirmed200/201 is followed by current authorized detail/list before selected content is shown. Matching names alone never identify a successful creation.

Transport/timeouts/5xx/malformed responses leave an unresolved intent and generic message, with no automatic POST. User can Check available workspaces (GET only) or Retry original creation with the same key/body. After refresh the original name must be re-entered because it was not persisted; the key is preserved. Server409 on different/already-inaccessible payload is a conflict, not permission to create with a fresh key. Rejected422/403 are separately described.

Starting a separate intent requires explicit acknowledgement that it may create another workspace, and then a fresh submit; it never auto-POSTs. These controls do not promise deduplication across intentionally different keys or user-cleared recovery. No privileged workspace/member-management endpoint was added.

## Automated reproduction

Use root locked Python/npm dependencies, running local PostgreSQL, installed Chrome and free loopback ports8000/5173. No browser/model/image download. Avoid concurrent backend/browser runs sharing the recorded fixture.

```bash
uv run --no-sync python scripts/auth_test_database.py create
EVIDOC_RUN_DB_TESTS=1 EVIDOC_RUN_AUTH_TESTS=1 EVIDOC_RUN_TENANT_TESTS=1 uv run --no-sync pytest
uv run --no-sync python scripts/check_auth_integration.py
uv run --no-sync python scripts/check_integration.py
uv run --no-sync python scripts/check_tenant_integration.py
uv run --no-sync python scripts/prepare_browser_identity.py
uv run --no-sync python scripts/prepare_workspace_browser.py
PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 npm --prefix frontend run test:browser
python3 scripts/check_secrets.py
uv run --no-sync python scripts/auth_test_database.py drop
npm --prefix frontend test
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

Expected179 backend (134 actual PostgreSQL),51 mocked frontend unit/component and ten actual Chrome journeys. Browser runner executes original six auth and four workspace cases in separate fresh server lifetimes, preserving production throttle values. It rejects missing/skipped/flaky cases. CI runs the same wrapper; remote GitHub Actions NOT RUN. Results stay private under .cache/p1.3b; no trace/video credential capture.

Private primary/secondary users are generated only in the recorded test database. Secondary fixture creation uses restricted identity credentials; fixture reset/member/archive changes use offline admin only after recorded DB/prefix/ownership checks and target creator matching. They are test scripts, never public API or production setup. Secret scanner checks both generated passwords while state exists. Guarded database drop removes both identities/workspaces and the private credential file; main remains unseeded.

New real cases: A/B creation/refresh/switch; User B denied A despite selector, fixture grant/revoke; archive denial; cross-tab logout/account change; lost response after an actual201 commit, reload and original-key replay200 with one workspace. Intercepted response loss is an intentional transport fault, while creation, authorization and RLS still execute in real PostgreSQL. Existing six auth cases retained unchanged. Deterministic component/controller cases separately cover pagination, invalid input, duplicate guard, stale responses, HTTP403/409/422/5xx and malformed role data. Mock tests are not real-browser evidence.

## Manual checklist and remaining boundaries

Human/assistive-technology acceptance remains NOT RUN. The automated functional journey is not a certification:

1. Intentionally create a local account via the guarded CLI in the [auth guide](frontend-authentication.md), log in and verify empty list.
2. Create/select a workspace, refresh and verify name/role come back only after authorization. Add another and switch using keyboard-visible controls.
3. Use two tabs to sign out/change account; prior workspace content must disappear. Inspect cookie flags and empty browser storage without copying secrets.
4. Check uncertainty recovery only in the disposable test environment: do not blindly repeat a fresh creation after a lost response; reuse the original key or inspect the list.
5. Verify accessible labels/focus/mobile scrolling with a human and assistive technology before broader exposure.

Loopback HTTP proves neither real TLS/Secure/proxy behavior nor public deployment, abuse controls, backup/recovery or future document isolation. The P1.3a GUC/arbitrary-SQL and final-revocation-check limits remain. No further milestone starts without approval.

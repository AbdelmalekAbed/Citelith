# Local release verification

Run from the repository root in a clean Bash shell. Use the [verified
writer installation](setup.md#verified-binary-writer) and the current
locked frontend install. Keep the baseline `.venv` recoverable. This
procedure needs the provisioned loopback PostgreSQL roles and vector
extension, the existing private configuration, pinned offline E5 child and
model in `.cache/p2.3b`, system Chrome with its sandbox enabled, Node
24.16.0 and uv 0.13.8. Leave 15173 and 18000 free. Do not share the fixture
with another run. Clear database, test selection and model overrides in
the calling shell.

```bash
set -eo pipefail
umask 077
unset PYTHONHOME PYTHONPATH
export PATH="$PWD/.cache/bin:$PATH"
export R="$HOME/.local/share/evidoc/p51e"
export UV_PROJECT_ENVIRONMENT="$R/venv" UV_PYTHON="$R/python/bin/python3.13"
export UV_PYTHON_DOWNLOADS=never
source "$UV_PROJECT_ENVIRONMENT/bin/activate"
log=$(mktemp)
echo "Private local log $log"
python scripts/check_release.py --disposable 2>&1 | tee "$log"
```

Require exit zero and the final cleanup confirmation. Keep the log
private and redact diagnostics before sharing. Record the Git revision
and working tree state with the result. A rerun needs its own record
and an explanation for any preceding failure.

## Coverage

The entry point checks the isolated parser and provenance, frozen Python
environment, Ruff lint and formatting, strict mypy, Vitest, TypeScript
and Vite build. It then creates separate fixtures in sequence for the
integration suite, exact gates, and browser journeys. The model checks use
existing local files. No generator or evaluation run is part of this command.

| Suite | Required unique cases |
| --- | ---: |
| Backend unit | 309 |
| Foundation, auth, tenant, documents | 9 + 60 + 65 + 80 |
| Text extraction, binary, indexing | 54 + 22 + 74 |
| Queue, actual model, retrieval, actual retrieval model | 16 + 10 + 13 + 2 |
| Additional profile compatibility and lexical coverage | 23 + 17 |
| Frontend Vitest | 247 |
| Chrome original and accessibility | 29 + 3 |

All 754 backend cases must pass across two complementary selections.
The 309 unit cases need the normal configuration defaults, including the
local-scope refusal tests. The 445 integration cases require the recorded
database and explicit test overrides. Each selection deselects the other.
Both recovery and parser isolation are required. The eleven designated PostgreSQL gates
repeat 404 of those cases. Each marker selects only its reviewed group.
The 23 profile and 17 lexical cases use the general integration marker
and stay outside the original manifests. Never add gate executions to
the suite total. Require zero skipped, failed or flaky cases. A legitimate
suite change requires reviewing the expected counts.

The browser launcher verifies the selected interpreter and runs temporary
copies of the specs, redirecting legacy Python calls and evidence screenshot
paths without editing the originals. Each group starts new servers. The
worker and fixture helpers inherit the same test target. The two embedding,
two retrieval and two Evidence Discovery cases use disjoint selectors.
Chrome runs one worker with zero retries. Browser assertions include
controlled error responses as well as live server requests.

## Target and cleanup

The helper requires the standard local configuration on port 55432 and no
explicit target overrides when creating or dropping. Administration uses
`postgres`. Only a newly recorded `evidoc_test_` name with twelve lowercase
hexadecimal digits is admitted. Each fixture command gets the selected
name, test environment and foundation fixture flag. The index and worker
catalog audits run before and after the eleven gates. Require Alembic
`0013_passage_headings` and both restricted checks.

Existing state blocks a new run. After an interruption, stop only owned
processes and verify the private record belongs to that run. If the state,
browser identity or ownership is ambiguous, stop and investigate. Never
discard a record to bypass a guard. For a confirmed fixture, use the
activated shell without target overrides.

```bash
python scripts/cleanup_document_browser.py &&
python scripts/auth_test_database.py drop
```

## CI and historical checks

Hosted CI uses a portable Python 3.13 environment on Ubuntu 24.04. Its
unit selector excludes integration and three parser files (70 cases).
Only the verified local runtime can attest CPython 3.13.18, pypdf 7.4.2,
the accepted Ubuntu libexpat1 package, the loaded library checksum and the
isolated child with its fixed samples. Require the complete local result for the same
revision even when portable checks pass. Hosted CI does not run the
database, real model or Chrome gates. Publication requires separate
approval and operational review.

Frozen lexical validators belong to their original source revisions.
For manual provenance verification use a separate clean checkout with
its matching dependencies. At `3da7068ef8964608c1233b8311c7360cf5720aae`
run `python evals/p3_2_e/freeze.py` and
`python evals/p3_2_e/freeze_v2.py`. These pin the v1 backend bytes.
At `be392e705fa7b12a9235431928d5d5ed72c69e71` use
`python evals/p3_3b/run.py validate` with the baseline commit reachable.
It checks the historical backend against the baseline and validates the
candidate configuration separately. See the
[lexical correction record](reports/P3.3b-lexical-correction-report.md).
Keep historical equivalence, sealing and held-out evaluation out of the
release run. Never regenerate frozen files to resolve source drift.

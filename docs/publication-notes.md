# Citelith publication notes

Citelith is the public-facing name for version 0.1.0. The original working name conflicted with another document product. This change preserves internal identifiers and historical evidence. The owner confirmed independent origin and selected MIT for eligible original source, documentation and evaluation data.

Development was AI-assisted. Codex supported implementation and evaluation authoring. Historical commits also credit Claude. Fictional corpora, recorded model outputs and exposed evaluation sets have different evidentiary limits. See the [inventory](third-party-inventory.md) and [notices](../THIRD_PARTY_NOTICES.md).

## Compatibility

The distribution name changed. Python imports, worker commands, the browser session protocol, API identifiers, extraction profiles, database roles, Compose volume and environment names stay stable. Keep the previous environment recoverable. Follow the [separate installation instructions](setup.md#distribution-upgrade) before using the release runner.

## Privacy and provenance

This repository preserves the release branch's development history. Historical references in reports, messages and frozen records use the original IDs listed below. The mapping covers the 42 historical commits. Later commits exist only in this repository.

Author and committer identities use the owner's approved GitHub handle and noreply address. AI co-author credits, dates and parent order are unchanged. Across 43 historical file versions, local account names and home directories were generalized. The early recovery report also omits numerical account and group details. In three validation JSON records only paths in command text changed. Line counts were retained. Some changes apply only to older revisions.

Commit messages were later edited for clarity. The cleanup changed 43 titles, removed an internal review note from one message and updated a revision reference in another. Every commit received a new ID. Files, authorship, dates and order stayed the same in all 47 commits. The revision map lists the current IDs.

Affected files across history

- `DECISIONS.md`
- `PROJECT_STATE.md`
- `docs/phase-0/01-prd.md`
- `docs/reports/P1.1-final-verification-report.md`
- `docs/reports/P1.1-recovery-report.md`
- `docs/reports/P1.A-authentication-feasibility-report.md`
- `docs/reports/P1.A.2-authentication-compatibility-report.md`
- `docs/reports/P2.1-secure-document-foundation-report.md`
- `docs/reports/P2.2a-text-extraction-report.md`
- `docs/reports/P2.2a-validation.json`
- `docs/reports/P2.3b.2-validation.json`
- `docs/reports/P3.1-validation.json`
- `docs/setup.md`

All evaluation blobs and pinned source files retain their original bytes at corresponding revisions. Legacy package paths, roles, environment variables and wire identifiers preserve imports, storage access and protocol compatibility. Historical charts and screenshots remain evidence of their time. Citelith is the current application and distribution name.

## Offline reproducibility

Use a separate clean checkout of the mapped revision for each row, with line-ending conversion disabled. Run from its root with matching Python 3.13 dependencies and set `PYTHONPATH` to that checkout's absolute `backend/src` directory. Confirm that `evidoc.__file__` resolves inside that checkout. Keep other editable installations off the import path. The comparison used isolated Python with explicit checkout paths and bytecode writes disabled.

| Original prefix | Offline verification |
|---|---|
| `2edc2f1` | `python evals/p3_2_e/freeze.py` and `python evals/p3_2_e/check_results.py` |
| `b1c38ee` | `python evals/p3_2_e/freeze_v2.py` |
| `3da7068` | `python evals/p3_2_e/heldout.py gate` and `python evals/p3_2_e/freeze_v2.py` |
| `da782d1` and `2691079` | `python scripts/evaluate_retrieval.py held-out-v2 --verify-only` |
| `3bb7862` | Compare frozen grounding source blobs only. The original run requires external artifacts. |

At `2691079` the older P3.2-E checks fail in both histories because later retrieval sources differ from the original freeze. Use their matching revisions above. Never rerun held-out experiments, regenerate outputs or reseal manifests to reconcile these differences.

## Release gates

The complete local release command passed on 23 December 2026 and the result was independently approved.

| Item | Result |
|---|---|
| Revision tested | `afbaeec6a6e659ffb2941b847e5e30c185a8a48f`, the ID before the message cleanup |
| Same files in this repository | `406aa980f7eac616722a7f97103a40263f307622` |
| Git tree shared by both | `b1c5f8009580167489d60f6d933f0c130e822b1d` |
| Backend | 184 unit and 434 integration cases passed |
| Frontend | 174 cases passed, production build succeeded |
| Chrome | 32 cases passed, including three accessibility regressions |
| Unique total | 824 passed, with no failures, skips or flaky cases |
| Integration gates | All 11 passed. They repeat 395 integration cases and are not added to the total. |
| Runtime | Isolated parser and pinned local E5 model verified |
| Completion | Exit code zero and successful cleanup |

The release command ran on `afbaeec` and was not repeated on `406aa98`. The original ID is not part of this repository. `git rev-parse 406aa98^{tree}` prints the shared tree, which identifies the exact files tested.

An earlier run at `3885885` (now `94ba4ec`) failed three integration tests that used a hard-coded interpreter path. The tested revision corrected those tests without changing application code. Later commits change documentation only. They were not run through the release command.

The local result covers one machine.

GitHub Actions ran the [portable workflow](../.github/workflows/ci.yml) on `84c74cd48cb3c3895c4c81d48776a94f280f977c`. [Run 51472404669](https://github.com/AbdelmalekAbed/Citelith/actions/runs/51472404669) succeeded in 1m 15s, and the independent reviewer confirmed the result. The commit that records it came afterwards and is not part of that run.

The hosted workflow covers linting, formatting, type checks, the backend tests that need no database or parser runtime, the frontend tests and build, and documentation and secret checks. It does not run PostgreSQL integration, the isolated parser, the E5 model or Chrome. It cannot replace the 824-case local command, and its tests are not added to that total.

Public hosting of the application remains blocked pending deployment and security review. No database, model, browser or hosting tests were performed during history preparation. No weights or runtime binaries are distributed.

## Revision map

| Original | Current |
|---|---|
| `462819cd4b38299874e4ee99054b4504a14a38ce` | `ede5421870cf82c31c73fbf4e015ad19ad12d5f7` |
| `7852017ec90cdb19c1ef106a67526c6e82e90184` | `babcdabf75ad8adc8b9f8731a08e8a7062d64ed4` |
| `66a5b2cf6b422905ffc017563d136ea00505a7a9` | `7b34f4e8bacaa41b6244d670e1ea67922a745b7b` |
| `a7ad214594d3e38a10ef5dc0685de1e58a59f6b1` | `6f6d4865ac5ee73549cd761d20c7cb1da9232241` |
| `21bf993011835e2cfb9c5b898b946827c191e9a1` | `c5ae3d70b558b1af65f5bffaba0ee8d0ca1642fa` |
| `77f0127a10e9bff216a3d8a6333b91260a1406b7` | `d2f8907c3a10fd04c3f7a3b506a48decb57bd153` |
| `13df42c07b0c5ccffdcc56365dfc8230e0880529` | `7dd5c9f2b170b18e32365c44371827aeccf826b1` |
| `5107d85129987f4729160026aa46cbafcf4a63f3` | `6697b85503de9760f025d6fac24251dd186c9f76` |
| `ebadcdea61d3376231d0a2e70ddef3def8012d5e` | `f2fc754329e35e7bfc0d3f19a7b7bc2003e63b46` |
| `a45d0947508ae03b3772afe78c2d604147dc37f4` | `b5d00afd7c5a30b5efa3739b9d2db91d1e1dc8b8` |
| `fd8941263fee4e20843b730d9e5d9bcba86e9556` | `6558f731ddcf7e80e93512ffa244c1563ea7384c` |
| `5072047376a1948631f4433643edde506c59a4e6` | `f5378d7a2e03ff4e1fab82ede363ff52b69fac69` |
| `22b767247cc13b245ac2822cb1e971bfbd0f85dc` | `5d136c04e6ab261134bcdf18a220f21948111d81` |
| `e54be378e0578b643a1d2f5d2e1ef7cf134ecff2` | `870cc3ac42d37aa14291221a8b0639801d4ab8c0` |
| `8a482bff37ca208832fc4a9128ad562e396c4dae` | `ca004c1d9333d364bf142fc65eb61dbe5f1b52ae` |
| `39827bee12c37eca4b1380c01dcb91988071d646` | `37c5ec7152a2937c8b7e3a9c8e4506260b429f9f` |
| `6f2020a77fcc6c6d698d5e94f1e09791b87adb43` | `02d7aa593861a2f8684a754dfc7d50c30bff9831` |
| `24a845c1e40c098a00d0e90634165b4c30dae52c` | `a9f009e0064ffeee1b8292077b86b6c949bc6f2c` |
| `da782d17df40ca56ae79814468b3167158d35992` | `702c87f1abf85e1d21b6e8546e293ff6c177a5be` |
| `4a5ed4a0320361b928a26ea8776d586c847a0475` | `d3d0f217980c1155a365d567ee6c06a6466752f0` |
| `3bb7862d87fd75d73b14dea0effabe7360ec698e` | `1524685baa718509e609b39ce484aa21e76b2eb1` |
| `32c4121c24cad099a5ea5199f10daf948ed476fb` | `32cdbabd2c10bb73a1335d319719a1f2d7b7cc75` |
| `0d8112588ef641bb4c69f5009d9189c6242fed0c` | `e8dc34d7e1c492a4f67cdaaa767549ad0a40ec8f` |
| `2edc2f118045b9fe8a8e88c6a0e81cf26048c45f` | `6a2cd2beb0ad8fb400bd001ea849099a14015639` |
| `b1c38ee985efc41f474f70d406704ecd178ada74` | `d9bc5202da26a6f7dc97cad4616e3e254273e537` |
| `3da7068ef8964608c1233b8311c7360cf5720aae` | `18f721408be5e1eb1792fa7c0f390e318316cdec` |
| `be392e705fa7b12a9235431928d5d5ed72c69e71` | `a2b750f9b84560a8b9524a015f52997c6bca2a14` |
| `fd1906c066691c26a472cddc1601432ccc22cef5` | `68ae60c0a2e1f467a7c691375da1e80ad530f0e6` |
| `115a05c4954f156137ea68dff80f105481be6ee8` | `a9aa7aa2d98967b32c1fb7dc2a9534432346d60a` |
| `b64cda22cd01f24af1aa5e364cc5c5799f70b062` | `98f82072cde38783d784eb798e2c92ac4b3ce701` |
| `bb416158e44b93e2fc59bae25754fc57722b2692` | `2bc41813ab042b267cdbcca795fc32dd4d9bc566` |
| `99610556015a9fb66bd76c44305d0429437a1a0f` | `4d0dee6916a2bd0dbb6fb997e284e8264143700d` |
| `b752e67c17fb2c4dc61cac9d527d483c0c5098f5` | `28b15951683927b4a3a3ef5b4ca31f54cb8bfa6b` |
| `3cf139934e4a8c7ca99f24620a9adabb372c6df1` | `28a892879b3ec0acd661332a8311c9bb93ece3d8` |
| `036e96e0d584895271e05f104a09de44ab83f502` | `0e19ee117a8596377b04de2c095b8f7a94294803` |
| `aa18863e3e735328fa65051dc5bb123821841ba7` | `84b5a306eae15dab866b429761c2e9774a8e65fe` |
| `f5f4913d854895322e00e611ae13cd150484a71b` | `67824905b72b250e414377a8a9b2999ba2c3cb8a` |
| `21f6be0ec54cb6e751f4e360240e8090c97f013c` | `cd745f572b16ba36ad9f6633f85cc35cefc013fc` |
| `0b4b4dcb505ab4d50d3a1d4cf078d4b74ffa9a43` | `d25552588c071ab9325f4d2fb661268cbd004687` |
| `97ad91c09245f35edca30e5b39fab4651eded87b` | `7e6cc6d1843e84135e06dc91c14fb7035955fa9b` |
| `3fdebf9ee666f13c6c3b9f0d1e9e6ddc9e61e72c` | `3cbd43d61bc26eda176434deb0984168e9d65d6e` |
| `2691079b014ff51257545353c96233b02dbe701f` | `01ae33db24f340c5ed6511c2ead7cf153bac7c49` |

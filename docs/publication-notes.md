# Citelith publication notes

Citelith is the public-facing name for version 0.1.0. The original working name conflicted with another document product. This change preserves internal identifiers and historical evidence. The owner confirmed independent origin and selected MIT for eligible original source, documentation and evaluation data.

Development was AI-assisted. Codex supported implementation and evaluation authoring. Nine historical commit messages credited Claude through automatic co-author trailers. Fictional corpora, recorded model outputs and exposed evaluation sets have different evidentiary limits. See the [inventory](third-party-inventory.md) and [notices](../THIRD_PARTY_NOTICES.md).

## Compatibility

The distribution name changed. Python imports, worker commands, the browser session protocol, API identifiers, extraction profiles, database roles, Compose volume and environment names stay stable. Keep the previous environment recoverable. Follow the [separate installation instructions](setup.md#distribution-upgrade) before using the release runner.

## Privacy and provenance

This repository preserves the release branch's development history. Historical references in reports, messages and frozen records use the original IDs listed below. The mapping covers the 42 historical commits. Later commits exist only in this repository.

Author and committer identities use the owner's approved GitHub handle and noreply address. The initial privacy cleanup preserved AI co-author credits, dates and parent order. Across 43 historical file versions, local account names and home directories were generalized. The early recovery report also omits numerical account and group details. In three validation JSON records only paths in command text changed. Line counts were retained. Some changes apply only to older revisions.

Commit messages were later edited for clarity. The cleanup changed 43 titles, removed an internal review note from one message and updated a revision reference in another. Every commit received a new ID. Files, authorship, dates and order stayed the same in all 47 commits. A subsequent cleanup removed nine automatic Claude trailers. All 49 trees, author and committer identities, timestamps and parent relationships were preserved. The revision map lists the current IDs.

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

### Current verification

The complete local release command passed on `979763a` on 24 December 2026. The commit message was edited after the run, which changed its ID but none of its files. All 824 unique cases and all 11 integration gates passed, with no failures, skips or flaky cases and successful cleanup. Between `4092c79` and `979763a` the application code is identical. The differences are documentation, the demo recording, the CI trigger, the secret scan and one frontend test that now waits for focus.

### Release candidate, 23 December 2026

The command first passed on 23 December 2026 and the result was independently approved.

| Item | Result |
|---|---|
| Revision tested | `afbaeec6a6e659ffb2941b847e5e30c185a8a48f`, the ID before the message cleanup |
| Same files in this repository | `4092c79e7d29506bdd140371863986b8c6c33108` |
| Git tree shared by both | `b1c5f8009580167489d60f6d933f0c130e822b1d` |
| Backend | 184 unit and 434 integration cases passed |
| Frontend | 174 cases passed, production build succeeded |
| Chrome | 32 cases passed, including three accessibility regressions |
| Unique total | 824 passed, with no failures, skips or flaky cases |
| Integration gates | All 11 passed. They repeat 395 integration cases and are not added to the total. |
| Runtime | Isolated parser and pinned local E5 model verified |
| Completion | Exit code zero and successful cleanup |

The previous publication ID for the tested files was `406aa98`. The release command ran on `afbaeec` and was not repeated on `4092c79`. The original ID is not part of this repository. `git rev-parse 4092c79^{tree}` prints the shared tree, which identifies the exact files tested.

An earlier run at `3885885` (now `0a74c21`) failed three integration tests that used a hard-coded interpreter path. The tested revision corrected those tests without changing application code. Every later revision up to `979763a` is covered by the current verification above.

The local result covers one machine.

GitHub Actions ran the [portable workflow](../.github/workflows/ci.yml) on `84c74cd48cb3c3895c4c81d48776a94f280f977c`. [Run 51472404669](https://github.com/AbdelmalekAbed/Citelith/actions/runs/51472404669) succeeded in 1m 15s, and the independent reviewer confirmed the result. The same files now appear at `a2639e1`. The later documentation commit `295b95d` maps to `8ff31f4`. Hosted checks also passed on `56eb379`, the revision tagged `v0.1.0`. Since `979763a` the workflow runs on every push to `main`.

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
| `5072047376a1948631f4433643edde506c59a4e6` | `43b098fe8ba8c4e42b144f003fd63b774cdb0ab2` |
| `22b767247cc13b245ac2822cb1e971bfbd0f85dc` | `6596cae8c64d0aa3ff7f6ec991cb8508b805c268` |
| `e54be378e0578b643a1d2f5d2e1ef7cf134ecff2` | `37341129f43bd7bcc1612ca154e33d7e0905951c` |
| `8a482bff37ca208832fc4a9128ad562e396c4dae` | `52e30a6ff84baf8ac39bea2b2971454b15f27866` |
| `39827bee12c37eca4b1380c01dcb91988071d646` | `863901baf06cab1e30c27424cb24cfd4899c10f8` |
| `6f2020a77fcc6c6d698d5e94f1e09791b87adb43` | `60b3649ec3741fcd1fc2cd4251e5f5184091a736` |
| `24a845c1e40c098a00d0e90634165b4c30dae52c` | `beccb460284ba5cc68430941207b7f9d3281728c` |
| `da782d17df40ca56ae79814468b3167158d35992` | `298196a74bd87ac89b8a1d47620204e73c453520` |
| `4a5ed4a0320361b928a26ea8776d586c847a0475` | `f9824334000961ee4fec003778949e6015edb59a` |
| `3bb7862d87fd75d73b14dea0effabe7360ec698e` | `bc3adc417482fd6f59d58339c8bc3fa0cac846aa` |
| `32c4121c24cad099a5ea5199f10daf948ed476fb` | `700485a8371c4d03e423ccd8d3fac00b964c25e1` |
| `0d8112588ef641bb4c69f5009d9189c6242fed0c` | `f50f173dc528696661d58f4272213fe9b2cce5d9` |
| `2edc2f118045b9fe8a8e88c6a0e81cf26048c45f` | `32f5cac8725d34981f5f4c26bec335619ec69451` |
| `b1c38ee985efc41f474f70d406704ecd178ada74` | `1f8da297bed948739db4cd4556f5b6c049b506d8` |
| `3da7068ef8964608c1233b8311c7360cf5720aae` | `0447089e5b6e7ef9548487448673d93c6fc58640` |
| `be392e705fa7b12a9235431928d5d5ed72c69e71` | `ff369191739eb06c88ffe7ed02f91b6d60996f05` |
| `fd1906c066691c26a472cddc1601432ccc22cef5` | `137a0e12fb163485d5307183cb82c0e5deff9a3b` |
| `115a05c4954f156137ea68dff80f105481be6ee8` | `e81f97876278ede5b104055837219f360eea0b4f` |
| `b64cda22cd01f24af1aa5e364cc5c5799f70b062` | `e87e454cd181741a3abaeac39dc2ee3228f704e1` |
| `bb416158e44b93e2fc59bae25754fc57722b2692` | `12889b744609afe865c11c025e83cac8bab6224a` |
| `99610556015a9fb66bd76c44305d0429437a1a0f` | `8c1dff840e28580a274b3a4ba92ff0cc064ae20c` |
| `b752e67c17fb2c4dc61cac9d527d483c0c5098f5` | `17b5580e66be42ab9f6802c3f0a1a39d4d83459d` |
| `3cf139934e4a8c7ca99f24620a9adabb372c6df1` | `84037e8b7693f32b7f0df75c1eaf7f8480c4bd37` |
| `036e96e0d584895271e05f104a09de44ab83f502` | `64ca671a406630b415948d67c7c57bca9974867d` |
| `aa18863e3e735328fa65051dc5bb123821841ba7` | `7ecc902a2ede56d14d1af6d06a0bb2ebabb15041` |
| `f5f4913d854895322e00e611ae13cd150484a71b` | `fe6aaa297f4a3b86df44323b9aa9745a5dabfd96` |
| `21f6be0ec54cb6e751f4e360240e8090c97f013c` | `97b9801d4086968d92075c68fca1516744a16d1e` |
| `0b4b4dcb505ab4d50d3a1d4cf078d4b74ffa9a43` | `abeddaa6d514b217c09b75496b6c5c0d62fd3c2d` |
| `97ad91c09245f35edca30e5b39fab4651eded87b` | `bd4afbcb4b1f240c379cd2cd53bd362bbdaa9a50` |
| `3fdebf9ee666f13c6c3b9f0d1e9e6ddc9e61e72c` | `0c6be8ef239776544eab783f149e6bc1d247af42` |
| `2691079b014ff51257545353c96233b02dbe701f` | `eeb30285b3f2a208557947df14ad09ca2427e6d3` |

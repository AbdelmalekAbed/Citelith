# Citelith publication notes

Citelith is the public-facing name for version 0.1.0. The original working name conflicted with another document product. This change preserves internal identifiers and historical evidence. The owner confirmed independent origin and selected MIT for eligible original source, documentation and evaluation data.

Development was AI-assisted. Codex supported implementation and evaluation authoring. Historical commits also credit Claude. Fictional corpora, recorded model outputs and exposed evaluation sets have different evidentiary limits. See the [inventory](third-party-inventory.md) and [notices](../THIRD_PARTY_NOTICES.md).

## Compatibility

The distribution name changed. Python imports, worker commands, the browser session protocol, API identifiers, extraction profiles, database roles, Compose volume and environment names stay stable. Keep the previous environment recoverable. Follow the [separate installation instructions](setup.md#distribution-upgrade) before using the release runner.

## Privacy and provenance

This repository preserves the release branch's development history. Historical references in reports, messages and frozen records use the original IDs listed below. The mapping covers the 42 historical commits. Later commits exist only in this repository.

Author and committer identities use the owner's approved GitHub handle and noreply address. Commit messages, AI co-author credits, dates and parent order are unchanged. Across 43 historical file versions, local account names and home directories were generalized. The early recovery report also omits numerical account and group details. In three validation JSON records only paths in command text changed. Line counts were retained. Some changes apply only to older revisions.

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
| Verified application revision | `afbaeec6a6e659ffb2941b847e5e30c185a8a48f` |
| Backend | 184 unit and 434 integration cases passed |
| Frontend | 174 cases passed, production build succeeded |
| Chrome | 32 cases passed, including three accessibility regressions |
| Unique total | 824 passed, with no failures, skips or flaky cases |
| Integration gates | All 11 passed. They repeat 395 integration cases and are not added to the total. |
| Runtime | Isolated parser and pinned local E5 model verified |
| Completion | Exit code zero and successful cleanup |

An earlier run at `3885885` failed three integration tests that used a hard-coded interpreter path. Revision `afbaeec` corrected those tests without changing application code. The commit that records this result follows `afbaeec` and changes only this file and the README. It was not run through the release command.

The result covers one local machine. Hosted CI has not run yet, and its portable checks cannot replace the local command. Public hosting of the application remains blocked pending deployment and security review. No database, model, browser or hosting tests were performed during history preparation. No weights or runtime binaries are distributed.

## Revision map

| Original | Sanitized |
|---|---|
| `462819cd4b38299874e4ee99054b4504a14a38ce` | `8e32b4d5b87b08f00a9b37b34dc988add2d931e2` |
| `7852017ec90cdb19c1ef106a67526c6e82e90184` | `49123b677f16ddd48c224ebb9ef936a8a0e3e295` |
| `66a5b2cf6b422905ffc017563d136ea00505a7a9` | `851ae2555171957df6447ca046928be0ec90517a` |
| `a7ad214594d3e38a10ef5dc0685de1e58a59f6b1` | `4e45ff78d1fda5974e0f67f3c9a87b499ca42388` |
| `21bf993011835e2cfb9c5b898b946827c191e9a1` | `fdf7433728c6110f8dbf69a9ab1b705ebe6cef06` |
| `77f0127a10e9bff216a3d8a6333b91260a1406b7` | `ced05667603d07715fc80ee9cbd5d2ed1f00fa81` |
| `13df42c07b0c5ccffdcc56365dfc8230e0880529` | `9ad020b08029d89aa5d9485da228188c54cee8a9` |
| `5107d85129987f4729160026aa46cbafcf4a63f3` | `a2177dfbb75e15aba15f665080d78e6cc07a3fd4` |
| `ebadcdea61d3376231d0a2e70ddef3def8012d5e` | `ffb26e4eb366277b82fe0780f8a410ca59ea985b` |
| `a45d0947508ae03b3772afe78c2d604147dc37f4` | `7855ca77a28b16140e1ee466ea10a361169a7e62` |
| `fd8941263fee4e20843b730d9e5d9bcba86e9556` | `18e27075b8df1136c90afefde03b463b2023c91d` |
| `5072047376a1948631f4433643edde506c59a4e6` | `6c268823347e0504afb4677cfe26d3fdce46b8fc` |
| `22b767247cc13b245ac2822cb1e971bfbd0f85dc` | `349116d8d73096d5d85a07916df5e0431e4a67cf` |
| `e54be378e0578b643a1d2f5d2e1ef7cf134ecff2` | `cd6ad448d6f61b05788f1114da773af3c114b80c` |
| `8a482bff37ca208832fc4a9128ad562e396c4dae` | `ffa9ae74df489a8a3efa3dbb0ee19723c2aa5cc8` |
| `39827bee12c37eca4b1380c01dcb91988071d646` | `ca481571f53000f509dd483d119d9d825c6fb985` |
| `6f2020a77fcc6c6d698d5e94f1e09791b87adb43` | `8941d513432c4b50085cd77905b1a50566790131` |
| `24a845c1e40c098a00d0e90634165b4c30dae52c` | `c3ed6e9810e6321bf09eedc8719f663bb714bd38` |
| `da782d17df40ca56ae79814468b3167158d35992` | `cb2c41a1c67e9e3b37af4374fd9bad59cb7384e0` |
| `4a5ed4a0320361b928a26ea8776d586c847a0475` | `c2d19286fca514efe319358a297989bf83b0ea8f` |
| `3bb7862d87fd75d73b14dea0effabe7360ec698e` | `1eeeb2f2658814ee557a607bfb1600b18494f1c6` |
| `32c4121c24cad099a5ea5199f10daf948ed476fb` | `2523b47945e86d0e42bbb21f617ca4da919a4f16` |
| `0d8112588ef641bb4c69f5009d9189c6242fed0c` | `05feecbdb9db745afc5a9b2d612dd60baa724d49` |
| `2edc2f118045b9fe8a8e88c6a0e81cf26048c45f` | `9d9bfdac8c3b48cf1a22f588b78d36778b6ebb39` |
| `b1c38ee985efc41f474f70d406704ecd178ada74` | `f58c76101838d432c3fd3b8d31e498e378f60fb5` |
| `3da7068ef8964608c1233b8311c7360cf5720aae` | `0940cb727b52f34eaa8d785f008fb5ea1950f09a` |
| `be392e705fa7b12a9235431928d5d5ed72c69e71` | `163f6b365d2bb6b568b221289c3153afb1dafa12` |
| `fd1906c066691c26a472cddc1601432ccc22cef5` | `a7e5034ddd864be63af1303556dc6dcc3f32e0e5` |
| `115a05c4954f156137ea68dff80f105481be6ee8` | `acf6efbf8644267a8a6b09788ffe32342369e338` |
| `b64cda22cd01f24af1aa5e364cc5c5799f70b062` | `6a67b34cc8b13c917f20925892ee6493e985b4da` |
| `bb416158e44b93e2fc59bae25754fc57722b2692` | `0deb1a52237a5c119c8be285c96ef43e686531e5` |
| `99610556015a9fb66bd76c44305d0429437a1a0f` | `15e5e299cd26a916f7984eea55304f8d99627958` |
| `b752e67c17fb2c4dc61cac9d527d483c0c5098f5` | `26c38879b008ad055d4fd719f8b5832a9995dd3a` |
| `3cf139934e4a8c7ca99f24620a9adabb372c6df1` | `c06a9659cf92e911aa4bf164452ba7f9cfd84d25` |
| `036e96e0d584895271e05f104a09de44ab83f502` | `0f3e9b57742559e5bc88bb84482c06b0e12c2825` |
| `aa18863e3e735328fa65051dc5bb123821841ba7` | `61b1b453ac74a15aa91cd1c90917d6c6360a330e` |
| `f5f4913d854895322e00e611ae13cd150484a71b` | `dbf11809ac975afc68fac912e9676d374fa9e360` |
| `21f6be0ec54cb6e751f4e360240e8090c97f013c` | `ed149bc45b047659ab1b8c8451bf841fde8e49a6` |
| `0b4b4dcb505ab4d50d3a1d4cf078d4b74ffa9a43` | `47bc8183938e28611380710fa418a41a2e3f8ea8` |
| `97ad91c09245f35edca30e5b39fab4651eded87b` | `c7af5a6fc46ba3beb74d8b450bbd23cad351a8f8` |
| `3fdebf9ee666f13c6c3b9f0d1e9e6ddc9e61e72c` | `975695e25d199513e5446d907edcb53a0cfc3626` |
| `2691079b014ff51257545353c96233b02dbe701f` | `0a34d167695a3d9035dcf68f5d89b17d0f248aed` |

# Citelith

**Local-first AI Document Intelligence**

Search intelligently. Verify everything.

Citelith helps you find and compare passages across private documents. Upload a TXT, Markdown, PDF or DOCX file to a workspace, extract its text and index it. Search results link back to the source so you can check the wording and context yourself.

## Find evidence

- **Lexical** search uses PostgreSQL full-text search. It puts strict matches first, then adds partial matches. This is the default and works without a model.
- **Semantic** search uses a local multilingual E5 model to find related passages, including across languages. A separate asynchronous CPU worker prepares document embeddings. Owners and admins can queue work, follow progress and cancel it.
- **Hybrid** search combines lexical and semantic rankings. Check indexing coverage before interpreting missing results.
- **Evidence Discovery** lets you compare excerpts side by side. The service verifies passages against the authorized source span and exposes source locations. Open the preview or original to check context. A matching excerpt does not establish that a claim is true.

Workspace membership checks, PostgreSQL row-level security and restricted database roles isolate workspaces. Private files stay outside the web root. See [workspace isolation](docs/tenant-isolation.md), [document storage](docs/documents.md) and [retrieval](docs/retrieval.md).

## Run locally

Start with the [verified setup guide](docs/setup.md). It covers the Python writer, locked dependencies, PostgreSQL with pgvector, restricted roles, local accounts and frontend. Use the [CPU worker guide](docs/embedding-worker.md) for semantic search and Evidence Discovery. Model weights and runtime binaries are separate prerequisites.

The Python distribution is `citelith` 0.1.0. Existing module names, configuration keys and storage paths remain compatible. Follow the commands in the setup guide exactly.

## Research limits

PDF and DOCX extraction supports a [defined text profile](docs/binary-sources.md). There is no OCR. Lexical processing uses English settings. Multilingual retrieval can miss relevant passages, especially across languages. The [fictional benchmark](evals/p3_2_e/README.md) and [held-out results](docs/reports/P3.2-E-held-out-report.md) document these limitations. The [lexical correction](docs/reports/P3.3b-lexical-correction-report.md) is a development result. Previously exposed queries cannot provide a fresh blind evaluation.

Experimental generative QA is disabled. Citelith displays retrieved passages without synthesizing answers.

## Verification and licensing

This is a local research project. Full [release verification](docs/release-verification.md) for this revision and hosted CI remain pending. Public hosting is blocked. See [publication notes](docs/publication-notes.md), [project state](PROJECT_STATE.md) and [engineering decisions](DECISIONS.md).

Eligible original source, documentation and evaluation data are available under the [MIT License](LICENSE). Development and fictional evaluation work included AI assistance. See [third-party notices](THIRD_PARTY_NOTICES.md) for exclusions and component terms.

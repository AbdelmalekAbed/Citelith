# How Citelith verifies a passage

[Project overview](../../README.md) · [Fictional walkthrough](demo.md)

A search result has to answer two questions before it reaches the browser. Can this user still read the source? Does the excerpt still match the text extracted from that version?

```mermaid
flowchart TD
    UI[React and TypeScript] <-->|Same-origin API| API[FastAPI]
    API <-->|Authorized originals| Files[Private file storage]
    API -->|Checked PDF or DOCX bytes| Parser[Isolated parser]
    Parser -->|Text and locations| API
    API -->|Versions, spans, chunks and jobs| DB[(PostgreSQL and pgvector)]
    DB -->|Leased batches| Worker[CPU worker supervisor]
    Worker <-->|Private pipes| Model[Isolated multilingual E5 child]
    Worker -->|Atomic vector publication| DB
    API <-->|Semantic query over local IPC| Worker
    API --> Rank[Lexical, semantic or hybrid ranking]
    Rank <-->|Eligible sources only| DB
    Rank --> Check[Recheck access, span and digest]
    DB --> Check
    Check -->|Verified excerpts and locations| API
```

## From file to index

1. **Upload.** FastAPI checks the session and workspace role. Private storage holds the original outside the web root. Restricted database roles, forced row-level security and composite foreign keys keep versions and derived records tied to their workspace.
2. **Extract.** TXT and Markdown preserve line locations. An isolated child parses supported PDF and DOCX content under Linux seccomp restrictions. PDF locations use physical pages and DOCX locations use document structure. Scanned images require a separate OCR workflow outside Citelith.
3. **Index.** Deterministic chunks retain their ranges in the extracted text. PostgreSQL can search the published lexical index immediately, even with the model offline.
4. **Embed on request.** An Owner or Admin queues a durable job. The supervisor claims work using a database-timed lease and feeds bounded batches to the CPU child. Inference runs outside the database transaction. Publication checks the lease, cancellation, initiating session, source generation and complete coverage before committing all vectors and success together.

See [workspace isolation](../tenant-isolation.md) and the [worker lifecycle](../embedding-worker.md#claims-authorization-and-deletion).

## From query to source

| Mode | Ranking rule | What to watch |
| --- | --- | --- |
| Lexical | English full-text search ranks strict matches before partial matches. | A partial match can mention the topic without answering the question. |
| Semantic | The worker embeds the query locally. Each chunk takes the smallest exact cosine distance across its representations. | More subwindows give a chunk more chances to match. |
| Hybrid | Reciprocal rank fusion adds `1 / (60 + rank)` for each appearance in the top ten of either channel. | With partial coverage, only the lexical channel can find documents still awaiting vectors. |

Evidence Discovery uses Semantic and returns up to five passages. Coverage counts **indexed** documents. An upload that has yet to be indexed falls outside that denominator. If inference is unavailable, select Lexical explicitly.

Before delivery the service checks the current session, membership and source again. It compares the excerpt to the canonical Unicode range and verifies its UTF-8 SHA-256 digest. A mismatch stops delivery. **Open source** checks access again and starts the preview at the cited passage. These checks establish where the words came from. The reader decides what they support.

[Ranking and error behavior](../retrieval.md#exact-ranking) · [Citation checks](../retrieval.md#citation-contract)

## Trust boundary

The operator controls the host, database and supervisor. The isolated model child loses file and network access before it receives document text. Keep database statement parameters out of external logs. Logical deletion blocks access and cancels work. Manual cleanup removes derived data and originals later. Backups and PostgreSQL write-ahead logs can retain earlier bytes.

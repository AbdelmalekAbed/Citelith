# PDF and DOCX source extraction

P2.2b extends the [private originals contract](documents.md) and the [TXT/Markdown extraction contract](extraction.md). The user approved P2.2a for local development. PDF and DOCX share the existing version-scoped extraction routes, authorization, storage and deletion lifecycle.

## Supported originals and coverage

| Selection | Upload validation | Extraction |
| --- | --- | --- |
| `.pdf`, `application/pdf` | PDF signature after at most 1,024 blank bytes, strict structure, 1–128 accessible physical pages, no encryption | pypdf plain text in physical page order. Reject the whole run if any page has no non-whitespace text. |
| `.docx`, WordprocessingML MIME | ZIP signature and OPC main-document relationship/type, unique permitted names, bounded ZIP and XML, no encryption/DTDs/macros | Main document body paragraphs, built-in Heading1–Heading9 style markers, simple tables/cells and hyperlinks' visible text. |
| `.txt` and `.md` | Existing strict UTF-8 contract | Existing line and original-byte provenance. |

Unsupported extensions or declared profiles fail HTTP 415. Malformed packages, encrypted PDF and archive/processing limits are rejected with safe error codes. A structurally valid PDF with unavailable page text, or a DOCX with material structures outside the extraction profile, can remain available as an authorized original. Inspect its failed extraction status for the reason. Downloads preserve exact bytes, SHA-256 and attachment disposition. Files are never served directly from private storage. Original size remains 2 MiB and the original aggregate limit remains 64 MiB.

Some websites send blank lines or a byte order mark before a PDF, and sometimes cut off the same number of bytes at the end. The child ignores those leading bytes and accepts a missing end marker if the cross-reference offset before it is complete. Strict parsing still checks the offsets. Text before the signature, more than 1,024 blank bytes, and offsets that count the leading blank bytes are refused. A PDF whose last saved revision is cut off is also refused, because reading its previous revision would return outdated text.

These are structural checks. They do not prove that a document is complete: a file cut exactly at the end of an older revision is a valid PDF of that revision. This input policy is separate from the [extraction profile identity](#binary-profile-compatibility-0011_binary_profiles), which describes how accepted content becomes text.

The stored original and its SHA-256 keep the exact uploaded bytes. DOCX validation is unchanged.

PDF page numbering is physical and one-based. The service deliberately omits printed labels because layout text and labels are not independently verified. Plain extraction can misorder multi-column text and tables. Fonts, unknown encodings, ligatures and rotation can affect the text. Repeated headers and footers remain when returned by the parser. Figures and visual layout are outside the text profile. A text layer can contain hidden, OCR-derived or incorrect text. Even with non-whitespace text on every page, the result covers only this extraction profile. Empty text can have several causes. No OCR, action execution, linked resource fetching or attachment extraction occurs.

Word coordinates are rooted in `word/document.xml`. Blocks use one-based direct body order. The paragraph index counts top-level paragraphs. Cells use table ordinal and one-based row, cell and paragraph within the cell. Runs preserve Unicode; tabs and ordinary breaks become tab and LF. Heading labels reflect the recognized style ID. Hyperlink display text is extracted without resolving its relationship. Formatting, numbering labels, visual layout and page breaks are outside the profile. The profile fails when it encounters material unsupported content, including nested or merged tables, drawings/text boxes, fields and tracked changes. Header/footer/footnote/endnote/comment parts cause extraction refusal. Styles, settings, metadata, relationships and compatible image parts may be retained as inert package data. The service never renders or follows them. A DOCX result has no physical page numbers.

## Isolation and bounds

Before installing seccomp or reading document bytes, the child preloads a fixed list of standard-library codecs. It includes `charmap` for single-byte PDF ToUnicode mappings. Documents cannot select additional imports. Two bilingual LibreOffice Writer 26.2.7.3 samples (one-page tagged PDF 1.7 and two-page PDF/A-2b) preserved the expected text and physical page locations. Broader Office PDF compatibility remains unproven. Public hosting remains blocked pending Python/Expat patch verification and pypdf security maintenance.

A dedicated Linux Python subprocess uses trusted local imports before reading source bytes. It receives a pipe containing only the checked source buffer, an empty environment and no application/db/session credentials or inherited file/storage descriptors. It runs with `cwd=/`, separate process group, stdin/stdout pipes and stderr to a null sink. The system `libseccomp.so.2` installs an allowlist of kernel calls for memory, pipe I/O, signals and exit. Unlisted syscalls fail with EPERM, including filesystem opens, sockets, fork/clone, exec, ptrace and io_uring. The filter is irreversible for the parser and active before input consumption. It protects the rest of the filesystem without relying on a Python file API restriction. Inert probe modes are accessible only from the local Python child entry point, never by a client route.

| Resource | Limit |
| --- | --- |
| Input | Existing 2 MiB original |
| PDF | 128 physical pages |
| DOCX archive | 128 members, 4 MiB per expanded entry, 8 MiB aggregate |
| DOCX XML | 48 levels, 50,000 elements per XML part, 64 attributes per element |
| Canonical text | 1,048,576 code points and 2 MiB UTF-8 |
| Locators | 128 PDF pages or 1,024 DOCX locations, stored in one bounded JSON array |
| Parser child | 256 MiB virtual address space, 3 CPU seconds and 5 seconds parent wall time |
| IPC | 4 MiB output, bounded reads and writes |
| Concurrency | Existing nonblocking private root mutation lock, one parser per storage root |
| Global derived quota | Existing 32 MiB logical accounting and 256 nonpurged runs |
| Preview | 4,096 code points and at most 20 location fragments per response |

ZIP members are streamed into bounded memory, checked after decoding and never given extracted filesystem paths. ZIP filename, archive methods, size, CRC, duplicate names and XML package structure are checked. XML callbacks reject document type and entity declarations. The parser has no filesystem writes or temporary workdir. The parent rejects oversize output and kills/reaps the child on timeout or server-side cancellation. The child cannot create descendants. Client transport failure can leave the outcome uncertain, as with other mutations. Use status or a deliberate same-key retry.

The historical writer used Python 3.13.9 (bundled Expat 2.6.3) and pypdf 7.3.1 (BSD-3-Clause, no extras or Python 3.13 runtime dependencies). python-docx was considered but would add lxml while still requiring separate ZIP policy and coverage rules. defusedxml would still rely on the interpreter's Expat. This narrow profile explicitly rejects DTDs and does not invoke Expat stop/resume. Expat has subsequent security releases, including fixes outside those paths. Resource limits and syscall isolation remain necessary even with reviewed parser versions. Include patched interpreter/system libraries and renewed isolation verification in any deployment review. [pypdf release](https://pypi.org/project/pypdf/7.3.1/) · [pypdf advisories](https://github.com/py-pdf/pypdf/security/advisories) · [Expat release changes](https://github.com/libexpat/libexpat/blob/master/expat/Changes).

## Canonical coordinates and lifecycle

The parent validates the untrusted child's schema and typed ordered locations, bounds offsets, normalizes CRLF/CR to LF, preserves other Unicode, and checks character and UTF-8 budgets. Each segment except the last carries a joining LF in its canonical range. A PDF containing `A` and `B` results in `A\nB` with page 1 range [0,2) and page 2 range [2,3). DOCX ranges bind ordered paragraphs/headings/cell paragraphs, including the same joining rule. Locations are zero-based Unicode code-point ranges with exclusive ends. An API fragment carries the full location range and its clipped preview range. No byte positions or page coordinates are fabricated in either binary profile.

Migration `0006_binary_sources` adds a nullable JSONB locator column to the existing compact span. Binary extraction has distinct fixed `evidoc-pdf` and `evidoc-docx` profiles at version 1.0.0, bound to the stored MIME and source checksum. Existing text descriptors and line/byte arrays remain. Binary status reports `location_count` and binary preview returns `locations` and `coverage: supported_profile_only`. PostgreSQL checks type-specific keys, counts, order, contiguity, range endpoints and canonical checksum before completing a run. Source IDs, workspace, generation and run remain composite-bound. Locator bytes also count toward the global logical quota. The quota does not represent PostgreSQL disk/WAL/backup use.

Owner/Admin request an extraction and Members read permitted published results. Existing FORCE RLS, fresh final authorization, source generation and attempt-token checks apply. Processing occurs outside the final transaction and the child cannot publish. Preview is always inert React text under the existing identity and stale-response controls. No PDF or Office viewer is embedded.

Logical deletion immediately hides run metadata, text and locators through APIs and restricted SQL. Offline reconciliation redacts the locator array and all existing derived fields before original purge. The cleanup role can redact locators but cannot read them. Retrying cleanup preserves unrelated results. Manual physical purge remains a 24-hour operational target. Backup deletion/replay and future chunks, retrieval and answer history remain outside this increment.

## Binary profile compatibility (0011_binary_profiles)

The extractor contract stays at 1.0.0. Each configuration hash is SHA-256 of
`evidoc-{format}/1.0.0:{dependency};unicode=none;lf;strict-profile;128p-1024loc`
encoded as UTF-8. The historical descriptor spelling is intentional.

| Format | Legacy dependency (read only) | Current dependency (read and write) |
| --- | --- | --- |
| pdf | `pypdf7.3.1-expaths` | `pypdf7.4.2-cpython3.13.18` |
| docx | `pypdf7.3.1-expaths` | `expat2.7.4-1ubuntu0.5-cpython3.13.18` |

| Format | Historical read SHA-256 | Current read and write SHA-256 |
| --- | --- | --- |
| PDF | `2c89da8ee92a795a218c7acaf891046c70b4b9c0fa713b6b466a32ff6fcb0efa` | `41b83a4b9d03b8a36de1af14e6b6bc35bfb6c5593da9c291e08909a4ee8197c6` |
| DOCX | `58a7e52d2275c159bcf65b1a86d6bd346c8008dcab8ab530afcf767365ffbe2b` | `149f0440146fef610dabd12e9c21e53fe3c52b3781a61f062ab1cb6261531514` |

Drain writers before switching. Follow [verified installation](setup.md#verified-binary-writer)
and run `python -IB scripts/check_parser_runtime.py` with the selected environment.
Only CPython 3.13.18, pypdf 7.4.2 and Ubuntu amd64 libexpat1 2.7.4 at security
revision `2.7.4-1ubuntu0.6` or later can originate new binary attempts. Before
each new attempt the guard

- resolves a pyexpat symbol to its live file mapping and checks device and inode,
- requires that file to belong to `libexpat1:amd64` and match the checksum the
  package manager recorded for it,
- requires a completely installed `2.7.4-1ubuntu0.N` revision with N of 6 or more,
- compares the parent's facts, including the library's SHA-256, with a clean child,
- requires that child, after isolation, to pass the access probe and reproduce
  the exact result of the fixed [samples](../backend/src/evidoc/parsing/samples.py).

The samples include a plain PDF, a PDF with a single-byte ToUnicode map, a DOCX
and refused DOCX files with a DTD or malformed XML. The ToUnicode sample fails if
the `charmap` codec is not loaded before isolation. The samples are a quick
compatibility check and do not replace the release tests. The child receives no
document. The checker also parses a known PDF through the ordinary
isolated runner. Unverified runtimes block new binary claims with HTTP 503 and
the code `parser_unavailable`, which the interface explains. Authorized reads
and successful replay remain available.

Ubuntu security revisions of Expat 2.7.4 are therefore accepted without a new
review. This applies fixes at once and refuses unpatched systems. It also trusts
Ubuntu's signed updates: a faulty revision that still reproduces the samples
would be accepted, limited by the sandbox. The recorded checksum is MD5. It
detects a corrupt or replaced file, not a hostile administrator. Another
upstream Expat version still needs a review.

The current identities describe extraction behaviour. The installed libexpat1
revision is a separate fact, shown by `scripts/check_parser_runtime.py`. The
DOCX descriptor keeps the revision it was first verified with, `0.5`. Revision
`0.6` gave the same text and locations for all 37 repository files and 26
synthetic cases, so the identity and stored rows are unchanged. The database
does not record which revision produced a run. A change in extracted output
needs a new identity and migration.
Text configuration stays independent. No profile relabeling, automatic
re-extraction, reindexing or embedding refresh occurs.

Status, preview, citation and indexing lookups require the current authorized
source generation, matching original digest and a recognized format tuple.
One running or successful run is allowed per workspace and version. A success
is replayed with its stored identity. Conflicting live runs fail closed.
A lone failure remains visible. If both profiles failed, status shows the active
writer's failure. Attempts are recorded per profile but the three-attempt limit
is shared. Only an explicit authorized request can retry. Changing identity
requires a new intent key. A running claim blocks another until stale. A stale
claim on the other profile is marked interrupted before a new claim.
At exhaustion, authorized stale recovery commits an interrupted failure and clears the token before returning 409.
No migration re-extracts, reindexes or changes stored content.

The existing 22-case gate stays separate. With the same guarded PostgreSQL
fixture and binary, document and tenant test flags, run
`python -m pytest backend/tests/binary_integration/test_profile_compatibility.py`
sequentially. The tests migrate only the recorded disposable database.
A downgrade validates the original profile allowlist against all stored rows
before removing the live-run index. Candidate rows, including purged records,
prevent rollback. Keep the compatible reader and schema in that case.

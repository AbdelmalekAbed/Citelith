"""Index profile frozen before held-out execution; query profile versioned separately."""

import hashlib

NAME = "evidoc-lexical"
VERSION = "2.1.0"
# Stored index identity: chunking and the generated English tsvector. Eligible indexes match on
# CONFIG. After a change to these bytes, documents indexed before it must be indexed again, and
# the API reports them as outdated until then. The steps are in docs/indexing.md. The historical
# query terms in POLICY do not describe the current query semantics, which LEXICAL_PROFILE
# versions. Version 1.0.0 was fixed windows of 1000 code points with an overlap of 150. Version
# 2.0.0 left some short headings at the end of the passage before their text.
POLICY = (
    b"paragraph-sentence-headings-codepoints400-max1000-overlap0;"
    b"english;plainto_tsquery;ts_rank_cd32;v3"
)
CONFIG = hashlib.sha256(POLICY).hexdigest()
# P3.3b query profile v2. Strict plainto_tsquery matches come first, in the exact v1 order and
# with v1 scores. Chunks matching any distinct normalized query lexeme follow, ranked by matched
# lexeme count, then ts_rank_cd32, then document, ordinal and id. v1 was
# "english-plain-ts_rank_cd32" at checkpoint 3da7068.
LEXICAL_PROFILE = "english-coverage-ts_rank_cd32"
LEXICAL_VERSION = "2.0.0"
MAX_BYTES = 64 * 1024 * 1024
MAX_RUNS = 256
QUERY_CHARS = 256
QUERY_TERMS = 32
TOP_K = 10

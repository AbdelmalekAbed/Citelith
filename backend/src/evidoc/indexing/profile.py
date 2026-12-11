"""Profile frozen from development-only comparison before held-out execution."""

import hashlib

NAME = "evidoc-lexical"
VERSION = "1.0.0"
POLICY = b"fixed-codepoints1000-overlap150;english;plainto_tsquery;ts_rank_cd32;v1"
CONFIG = hashlib.sha256(POLICY).hexdigest()
MAX_BYTES = 64 * 1024 * 1024
MAX_RUNS = 256
QUERY_CHARS = 256
QUERY_TERMS = 32
TOP_K = 10

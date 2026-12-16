from hashlib import sha256

from evidoc.indexing.citations import exact_excerpt


def test_exact_unicode_reconstruction_preserves_code_points() -> None:
    body = "🧭e\u0301\n"
    digest = sha256(body.encode()).hexdigest()
    assert exact_excerpt(body, body, digest, 4)
    assert not exact_excerpt(body, "🧭é\n", digest, 4)
    assert not exact_excerpt(body, body, digest, len(body.encode()))
    assert not exact_excerpt(body, "🧭a\u0301\n", digest, 4)
    assert not exact_excerpt(body, body, "0" * 64, 4)


def test_citation_lengths_fail_closed() -> None:
    for length in (0, 1001):
        body = "x" * length
        assert not exact_excerpt(body, body, sha256(body.encode()).hexdigest(), length)

"""Validation shared with the dependency-free native model child entry point."""


def valid_query(value: str) -> bool:
    return (
        1 <= len(value) <= 256
        and bool(value.strip())
        and not any(ord(c) < 32 or ord(c) == 127 or 0xD800 <= ord(c) <= 0xDFFF for c in value)
    )

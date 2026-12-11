"""Shared binary parsing bounds and public failure classifications."""

MAX_INPUT = 2 * 1024 * 1024
MAX_OUTPUT = 4 * 1024 * 1024
MAX_CHARS = 1024 * 1024
MAX_LOCATORS = 1024
MAX_PAGES = 128
MAX_EXPANDED = 8 * 1024 * 1024
MAX_ENTRY = 4 * 1024 * 1024
MAX_ENTRIES = 128
MEMORY = 256 * 1024 * 1024
CPU_SECONDS = 3
WALL_SECONDS = 5.0


class ParseFailure(Exception):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)

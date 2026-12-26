"""Exact source slices that end where paragraphs and sentences end.

The source text is never changed. Lines are grouped into blocks, blocks into sentences, and
whole sentences into passages. When the layout is ambiguous, two lines count as one sentence:
a passage that is a little too long is better than one cut in the middle of a sentence.
"""

import hashlib
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from evidoc.indexing.chunking import MAX_CHARACTERS, MAX_CHUNKS, IndexFailure, Window

LIMIT = 1000
TARGET = 400
SHORT = 150
UNWRAPPED = 200

MARKDOWN_HEADING = re.compile(r"#{1,6}\s+\S")
ITEM = re.compile(r"(?:[-*+•–]|\d{1,3}[.)]|[A-Za-z][.)])\s+\S|\|")
TAGS = re.compile(r"(?:#\w+\s*)+")
FENCE = re.compile(r"```|~~~")
STOP = re.compile(r"[.!?…]+(?:[\"'”’)\]]+|[ \u00a0\u202f]?»)*(?=\s)|[。！？]+[」』”]*")
CLOSED = re.compile(r"[.!?…。！？][\"'”’)\]»」』*_ \u00a0\u202f]*")
NUMBERED = re.compile(r"\s*(?:\d{1,3}|[A-Za-z])")
WORD = re.compile(r"[\w.\-°]+\Z")
LONE = re.compile(r"[^\W\d_]{3,}")
DOTTED = re.compile(r"(?:\w\.)+\w")
# A full stop after one of these does not end a sentence. The second group counts only before a
# number, because "no" and "art" are also words. A missing entry can only cause an early end.
ABBREVIATION = re.compile(
    r"MM|Mmes?|Mlles?|Drs?|Pr|Mrs?|Ms|Prof|Ste?|Jr|Sr|Inc|Ltd|Corp|[Dd]ept|[Cc]f|al|ex|env|av|bd|"
    r"vs|[Aa]pprox"
)
BEFORE_NUMBER = re.compile(
    r"figs?|pp?|arts?|nos?|n°|vols?|chap|ch|sec|réf|ref|éds?|eds?|tél|tel|jan|janv|feb|févr|mar|"
    r"apr|avr|jun|jul|juil|aug|sept?|oct|nov|dec|déc",
    re.IGNORECASE,
)


@dataclass
class Block:
    """One paragraph, heading, list item or table cell."""

    start: int
    end: int
    kind: str = "text"
    sentences: list[tuple[int, int]] = field(default_factory=list)


@dataclass(frozen=True)
class Piece:
    """Whole sentences. `opens` marks a heading, `weight` ignores text without content."""

    start: int
    end: int
    weight: int
    opens: bool = False


def _lines(text: str, starts: Mapping[int, str]) -> list[Block | None]:
    """Non-blank lines without their outer spaces. None marks a blank line."""
    result: list[Block | None] = []
    fenced = False
    for match in re.finditer(r"[^\n]+|\n(?=\n)", text):
        body = match.group()
        stripped = body.strip()
        if not stripped:
            result.append(None)
            continue
        start = match.start() + len(body) - len(body.lstrip())
        kind = starts.get(match.start(), "text")
        if FENCE.match(stripped):
            fenced = not fenced
            kind = "item"
        elif fenced:
            kind = "item"
        elif kind in ("text", "paragraph"):
            if not re.search(r"\w", stripped) or TAGS.fullmatch(stripped):
                kind = "noise"
            elif MARKDOWN_HEADING.match(stripped):
                kind = "heading"
            elif ITEM.match(stripped):
                kind = "item"
        result.append(Block(start, start + len(stripped), kind))
    return result


def _continues(text: str, last: Block, line: Block, width: int) -> bool:
    """Whether a line break is only layout, as in PDF text and hard-wrapped notes."""
    if line.kind != "text" or last.kind not in ("text", "item"):
        return False
    if text[line.start].islower():
        return True
    length = last.end - last.start
    if length > UNWRAPPED:
        return False
    closed = CLOSED.search(text, max(last.start, last.end - 8), last.end)
    if closed is None or closed.end() != last.end:
        return length >= 0.6 * width
    # A short line without a final mark, after a finished sentence, is a title.
    title = (
        text[line.start].isupper()
        and line.end - line.start < 0.6 * width
        and not CLOSED.fullmatch(text, line.end - 1, line.end)
    )
    return not title and length >= 0.75 * width


def _heads(text: str, run: Sequence[Block], index: int, width: int) -> bool:
    """Whether the next line shows that this one is a title, as often in a CV."""
    line, last = run[index], run[index - 1]
    if index + 1 == len(run) or line.kind != "text" or not text[line.start].isupper():
        return False
    if CLOSED.fullmatch(text, line.end - 1, line.end):
        return False
    following = run[index + 1]
    if following.kind == "item":
        # It starts after a finished sentence and introduces a list.
        closed = CLOSED.search(text, max(last.start, last.end - 8), last.end)
        if closed is not None and closed.end() == last.end:
            return True
    # One word alone on its line. As the end of a sentence it would have a final mark.
    return (
        width >= 40
        and line.end - line.start < 0.35 * width
        and LONE.fullmatch(text, line.start, line.end) is not None
        and not text[following.start].islower()
    )


def _blocks(text: str, starts: Mapping[int, str], check: Callable[[], None]) -> list[Block]:
    result: list[Block] = []
    run: list[Block] = []

    def close() -> None:
        if not run:
            return
        check()
        lengths = sorted(line.end - line.start for line in run)
        width = lengths[int(0.8 * len(lengths))]
        current = last = run[0]
        result.append(current)
        for index, line in enumerate(run[1:], 1):
            if not _heads(text, run, index, width) and _continues(text, last, line, width):
                current.end = line.end
            else:
                result.append(line)
                current = line
            # Compare the next line with this one, not with the whole block.
            last = Block(line.start, line.end, current.kind)
        run.clear()

    for line in _lines(text, starts):
        if line is None:
            close()
            continue
        if line.kind == "paragraph":
            close()
            line.kind = "text"
        run.append(line)
    close()
    return result


def _ends_sentence(text: str, start: int, match: re.Match[str]) -> bool:
    after = match.end()
    while after < len(text) and text[after].isspace():
        after += 1
    if after < len(text) and text[after].islower():
        return False
    if match.group() != ".":
        return True
    line = max(start, text.rfind("\n", start, match.start()) + 1)
    if NUMBERED.fullmatch(text, line, match.start()):
        return False
    word = WORD.search(text, max(start, match.start() - 24), match.start())
    if word is None:
        return True
    value = word.group()
    return not (
        (len(value) == 1 and value.isupper())
        or ABBREVIATION.fullmatch(value)
        or DOTTED.fullmatch(value)
        or (after < len(text) and text[after].isdigit() and BEFORE_NUMBER.fullmatch(value))
    )


def _cut(text: str, start: int, end: int) -> list[tuple[int, int]]:
    """Divide a sentence that is longer than the limit at the best place available."""
    result = []
    while end - start > LIMIT:
        low, high = start + 6 * LIMIT // 10, start + LIMIT
        for mark in ("\n", "; ", ", ", " "):
            found = text.rfind(mark, low, high)
            if found >= 0:
                high = found + len(mark)
                break
        result.append((start, high))
        start = high
    result.append((start, end))
    return result


def _sentences(text: str, block: Block) -> list[tuple[int, int]]:
    result = []
    start = block.start
    # Lines of code, tags and table cells have no sentences to look for.
    if block.kind in ("text", "item"):
        for match in STOP.finditer(text, block.start, block.end):
            if match.end() < block.end and _ends_sentence(text, start, match):
                result.append((start, match.end()))
                start = match.end()
                while start < block.end and text[start].isspace():
                    start += 1
    if start < block.end:
        result.append((start, block.end))
    return [part for sentence in result for part in _cut(text, *sentence)]


def _title(text: str, blocks: Sequence[Block], index: int) -> bool:
    """Whether a block introduces the next one.

    A row of short lines is a table, not titles, unless one is much shorter than the next.
    """

    def candidate(block: Block) -> bool:
        return (
            block.kind == "text"
            and block.end - block.start <= 100
            and text[block.end - 1] not in ".!?…;,"
        )

    block = blocks[index]
    if index + 1 == len(blocks) or blocks[index + 1].kind == "noise":
        return False
    if block.kind == "heading":
        return True
    following = blocks[index + 1]
    length = block.end - block.start
    return candidate(block) and (
        not candidate(following)
        or (
            length <= 40
            and text[block.start].isupper()
            and following.end - following.start >= 2 * length
        )
    )


def _pieces(text: str, blocks: Sequence[Block], size: int) -> list[Piece]:
    """Divide long blocks between sentences and attach each heading to the text below it."""
    result: list[Piece] = []
    lead: int | None = None
    for index, block in enumerate(blocks):
        if _title(text, blocks, index):
            lead = block.start if lead is None else lead
            continue
        opens = lead is not None
        sentences = list(block.sentences)
        if lead is not None and sentences[0][1] - lead <= LIMIT:
            sentences[0] = (lead, sentences[0][1])
        elif lead is not None:
            result.append(Piece(lead, blocks[index - 1].end, blocks[index - 1].end - lead, True))
            opens = False
        lead = None
        start = sentences[0][0]
        total = block.end - start
        goal = total / -(-total // size)
        end = start
        for left, right in sentences:
            if end > start and (end - start >= goal or right - start > size):
                result.append(Piece(start, end, end - start, opens))
                start, opens = left, False
            end = right
        result.append(Piece(start, end, 0 if block.kind == "noise" else end - start, opens))
    return result


def _merge(pieces: Sequence[Piece], size: int) -> list[Piece]:
    result: list[Piece] = []
    for piece in pieces:
        if result:
            last = result[-1]
            span = piece.end - last.start
            if last.weight < SHORT or (piece.weight < SHORT and not piece.opens):
                join = span <= min(size + SHORT, LIMIT)
            else:
                join = not piece.opens and last.weight < size // 2 and span <= size
            if join:
                result[-1] = Piece(last.start, piece.end, last.weight + piece.weight, last.opens)
                continue
        result.append(piece)
    # What is still very short joins a neighbour, up to the hard limit.
    settled: list[Piece] = []
    for piece in result:
        if settled:
            last = settled[-1]
            if min(last.weight, piece.weight) < SHORT and piece.end - last.start <= LIMIT:
                settled[-1] = Piece(last.start, piece.end, last.weight + piece.weight, last.opens)
                continue
        settled.append(piece)
    return settled


def _fill(blocks: Sequence[Block]) -> list[Piece]:
    """Use as few passages as possible for a very long document.

    Two neighbours never fit in one passage, so there are at most 2 * MAX_CHARACTERS / LIMIT.
    """
    result: list[Piece] = []
    for block in blocks:
        for start, end in block.sentences:
            if result and end - result[-1].start <= LIMIT:
                start = result.pop().start
            result.append(Piece(start, end, end - start))
    return result


def passages(
    canonical: str,
    locators: Sequence[Mapping[str, Any]] | None = None,
    check: Callable[[], None] = lambda: None,
    *,
    size: int = TARGET,
) -> list[Window]:
    if len(canonical) > MAX_CHARACTERS:
        raise IndexFailure(422, "resource_limit")
    # Word paragraphs and cells are real boundaries. A PDF page is not: sentences cross pages.
    starts = {
        int(item["start"]): str(item["kind"]) for item in locators or () if item["kind"] != "page"
    }
    blocks = _blocks(canonical, starts, check)
    for block in blocks:
        check()
        block.sentences = _sentences(canonical, block)
    if not blocks:
        return []
    # Only very long documents need more than the first size.
    for target in (size, 600, 900):
        chosen = _merge(_pieces(canonical, blocks, target), target)
        if len(chosen) <= MAX_CHUNKS:
            break
    else:
        chosen = _fill(blocks)
    if len(chosen) > MAX_CHUNKS:
        raise IndexFailure(422, "resource_limit")
    result: list[Window] = []
    for piece in chosen:
        check()
        # Only a divided sentence can still have white space at its ends, or nothing else.
        body = canonical[piece.start : piece.end]
        start = piece.start + len(body) - len(body.lstrip())
        body = body.strip()
        if body:
            digest = hashlib.sha256(body.encode("utf-8")).hexdigest()
            result.append(Window(len(result) + 1, start, start + len(body), body, digest))
    return result

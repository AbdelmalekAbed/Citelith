"""Passages end where sentences end, in every format, and stay within the index limits."""

import json
import re
from collections.abc import Sequence
from hashlib import sha256
from itertools import pairwise
from typing import Any

import pytest
from evidoc.extraction.canonical import WorkBudget, extract_text
from evidoc.indexing.chunking import MAX_CHARACTERS, MAX_CHUNKS, IndexFailure, Window
from evidoc.indexing.passages import LIMIT, SHORT, TARGET, passages
from evidoc.parsing.contract import validate_parts
from evidoc.parsing.formats import extract_parts
from passage_samples import build, load, pdf, sentences

DOCUMENTS = {item["id"]: item for item in load()}
# The announcement has emoji, which the simple PDF font of the samples cannot show.
CASES = [
    (name, fmt)
    for name in DOCUMENTS
    for fmt in ("txt", "md", "pdf", "docx")
    if (name, fmt) != ("annonce", "pdf")
]


def read(raw: bytes, fmt: str) -> tuple[str, Sequence[Any] | None]:
    """The canonical text and locators. The samples are trusted, so no parser child is needed."""
    if fmt == "pdf" or fmt == "docx":
        message = json.dumps(extract_parts("parse-" + fmt, raw)).encode()
        parsed = validate_parts(fmt, message)  # type: ignore[arg-type]
        return parsed.text, parsed.locations
    return extract_text(raw, WorkBudget(float("inf"))).text, None


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def verify(text: str, result: Sequence[Window]) -> None:
    """Exact, ordered, bounded slices that leave out nothing but white space."""
    position = 0
    assert len(result) <= MAX_CHUNKS
    for ordinal, item in enumerate(result, 1):
        assert item.ordinal == ordinal and position <= item.start < item.end <= len(text)
        assert item.text == text[item.start : item.end] == item.text.strip()
        assert item.end - item.start <= LIMIT
        assert item.sha256 == sha256(item.text.encode()).hexdigest()
        assert not text[position : item.start].strip()
        position = item.end
    assert not text[position:].strip()


def split(text: str, size: int = TARGET) -> list[str]:
    result = passages(text, size=size)
    verify(text, result)
    return [item.text for item in result]


@pytest.mark.parametrize(("name", "fmt"), CASES)
@pytest.mark.parametrize("size", [TARGET, 900])
def test_no_passage_cuts_a_known_sentence(name: str, fmt: str, size: int) -> None:
    document = DOCUMENTS[name]
    text, locators = read(build(document, fmt), fmt)
    result = passages(text, locators, size=size)
    verify(text, result)
    known = [flat(item) for item in sentences(document)]
    assert max(map(len, known)) <= LIMIT and len(result) > 1
    for item in result:
        body = flat(item.text)
        assert any(body.lstrip("#- ").startswith(sentence) for sentence in known), body[:80]
        assert any(body.endswith(sentence) for sentence in known), body[-80:]


@pytest.mark.parametrize(("name", "fmt"), CASES)
def test_a_heading_stays_with_the_text_it_introduces(name: str, fmt: str) -> None:
    document = DOCUMENTS[name]
    text, locators = read(build(document, fmt), fmt)
    bodies = [flat(item.text) for item in passages(text, locators)]
    blocks = document["blocks"]
    checked = 0
    for block, following in pairwise(blocks):
        if "h" not in block or "h" in following or "table" in following:
            continue
        first = flat((following.get("p") or following["li"])[0])
        assert any(flat(block["h"]) in body and first in body for body in bodies), block["h"]
        checked += 1
    assert checked or not any("h" in block for block in blocks)


CV = """Nora Vidal
Port-Lune, 12 quai des Tisserands /phone 00 00 00 00 00 nora@example.test /code Nora
Profile
Instrument maker specialised in river sensors, acoustic measurement and small workshops, with ten
years of experience building gauges for locks, bridges and public gardens.
Education
Technical Institute of Port-Lune
– Diploma in measurement techniques 2011–2014
Professional Experience
Workshop lead — Atelier du Canal, Port-Lune March 2019 - June 2025
• Built forty water gauges for the locks of the northern canal and trained four people.
Projects
Listening to hives — microphones, field notes and a small web page 2024
• Recorded twelve hives during one season and described the sounds that come before a swarm,
with the help of the teaching apiary. The recordings are used in two schools of the valley.
Lock level display — pressure sensor, radio link and a solar panel for the northern lock 2023
• Designed a display that shows the water level to boats before they enter the lock.
Skills
Workshop: soldering, turning, calibration, enclosure design, technical drawing
Teaching: evening classes, workshop safety, writing of short manuals, school visits, apprentices
Certifications
Regional workshop safety certificate, first aid, work near water and electrical installations
Languages
French: native • English: fluent • Dutch: basic, enough to read a manual and to order parts
"""


def test_the_titles_of_a_cv_stay_with_their_text() -> None:
    titles = ["Profile", "Education", "Projects", "Skills", "Certifications", "Languages"]
    titles += ["Professional Experience", "Listening to hives", "Lock level display"]
    result = passages(CV)
    assert len(result) > 5
    for item in result:
        assert not item.text.split("\n")[-1].startswith(tuple(titles)), item.text
    for title in titles[2:]:
        assert any(f"\n{title}" in "\n" + item.text for item in result)


@pytest.mark.parametrize(
    "lines",
    [
        # One capitalised word that ends a sentence has a final mark. One in the middle of a
        # sentence is followed by a lower-case letter.
        ("The keeper wrote every reading in the old notebook that is kept in", "Valbrune."),
        ("The keeper sent every reading of the week to the workshop that is in", "Valbrune", "so"),
    ],
)
def test_a_word_alone_on_its_line_can_belong_to_a_sentence(lines: tuple[str, ...]) -> None:
    prefix = "The canal office checks the level of the water twice a day in summer.\n" * 6
    sentence = "\n".join(lines) + (" that it is checked twice." if len(lines) == 3 else "")
    text = prefix + sentence + "\nThe office answers by letter before the end of the month.\n"
    assert any(sentence in item.text for item in passages(text))


def test_short_lines_and_tags_join_a_neighbour() -> None:
    document = DOCUMENTS["annonce"]
    text, _ = read(build(document), "md")
    bodies = split(text)
    assert all(len(body) >= SHORT for body in bodies)
    for line in ("English version below", "#Résidence", "———"):
        assert [line in body for body in bodies].count(True) == 1


@pytest.mark.parametrize(
    "sentence",
    [
        "Le contrat a été relu par Mme. Ferrand et M. Abadie avant la signature du registre.",
        "Dr. Lenoir and Prof. J. Caron reviewed the U.S. draft with Batelia Inc. in the spring.",
        "La règle (cf. art. 12 et p. 4) fixe le seuil à 3.5 mètres, soit 1.250 litres au total.",
        "Version 2.0.1 of the tool, e.g. the one on example.org, reads the file notes.v2.txt.",
        "« Est-ce prêt ? » demande la gardienne avant de fermer la porte de la réserve.",
        "The clerk asked “Is it ready?” and then closed the door of the reading room.",
        "On attend… puis la vanne se ferme et le niveau remonte de deux centimètres.",
    ],
)
def test_dots_inside_a_sentence_do_not_end_it(sentence: str) -> None:
    text = " ".join([sentence] * 30)
    bodies = split(text)
    assert len(bodies) > 3
    for body in bodies:
        assert body.startswith(sentence) and body.endswith(sentence)


def test_words_that_are_also_abbreviations_end_a_sentence() -> None:
    text = " ".join(["The answer given by the council was no."] * 30)
    assert all(body.endswith("was no.") for body in split(text)) and len(split(text)) > 1


@pytest.mark.parametrize("mark", ["; ", ", ", " ", ""])
def test_only_a_sentence_over_the_limit_is_divided(mark: str) -> None:
    long = mark.join(["mesure"] * 400) + "."
    before, after = "Une phrase courte ouvre la note.", "Une autre phrase courte la ferme."
    bodies = split(f"{before}\n\n{long}\n\n{after}")
    assert bodies[0].startswith(before) and bodies[-1].endswith(after)
    for body in bodies[1:-1]:
        if mark:
            assert body.endswith(("mesure" + mark).rstrip())


def test_pdf_lines_and_pages_do_not_end_a_sentence() -> None:
    sentence = (
        "The keeper of the lower lock records the water level, the wind and the number of boats "
        "every morning, and sends the sheet to the harbour office before the first opening."
    )
    words = " ".join([sentence] * 24).split()
    lines = [" ".join(words[i : i + 14]) for i in range(0, len(words), 14)]
    text, locators = read(pdf([lines[:17], lines[17:34], lines[34:]]), "pdf")
    result = passages(text, locators)
    verify(text, result)
    assert locators is not None and len(locators) == 3
    for item in result:
        assert flat(item.text).startswith("The keeper") and item.text.endswith("opening.")
    assert any(item.start < locators[1]["start"] < item.end for item in result)


def test_word_paragraphs_and_cells_are_boundaries() -> None:
    text, locators = read(build(DOCUMENTS["handbook"], "docx"), "docx")
    assert locators is not None
    starts = {int(item["start"]) for item in locators}
    # Without the locators these lines read as one wrapped paragraph.
    first = "alpha " * 30 + "\n" + "beta " * 36 + "\n" + "gamma " * 30
    cells = []
    position = 0
    for line in first.splitlines(keepends=True):
        cells.append({"kind": "paragraph", "start": position, "end": position + len(line)})
        position += len(line)
    assert len(passages(first, size=600)) == 1
    result = passages(first, cells, size=160)
    verify(first, result)
    assert [item.text.split()[0] for item in result] == ["alpha", "beta", "gamma"]
    assert {item.start for item in passages(text, locators)} & starts


def test_other_scripts_and_layouts() -> None:
    japanese = "水門の水位は毎朝記録されます。" * 60
    assert all(body.endswith("。") for body in split(japanese))
    code = "```\n" + "value = read(sensor)\n" * 60 + "```\n"
    for body in split(code):
        assert body.startswith(("```", "value")) and body.endswith(("```", ")"))
    assert split("") == split(" \n\t\n ") == []
    assert split("One line without a full stop") == ["One line without a full stop"]


@pytest.mark.parametrize(
    "unit",
    [
        "x",
        "ab\n",
        "a. B",
        "Ab cd. ",
        "# T\n\nThe text below is short.\n\n",
        "- item one\n",
        "#tag ",
        "é e\u0301 😀.\n",
        ("word " * 100).strip() + "ing. ",
        ("word " * 101).strip() + ".\n\n",
        "Title here\nThe text of this one is short.\n\n",
    ],
    ids=[f"shape{i}" for i in range(11)],
)
def test_the_largest_texts_stay_within_the_passage_limit(unit: str) -> None:
    text = (unit * (MAX_CHARACTERS // len(unit) + 1))[:MAX_CHARACTERS]
    result = passages(text)
    verify(text, result)
    assert result == passages(text)


def test_too_much_text_and_cancellation_stop_the_work() -> None:
    with pytest.raises(IndexFailure):
        passages("x" * (MAX_CHARACTERS + 1))
    calls = 0

    def cancel() -> None:
        nonlocal calls
        calls += 1
        if calls == 3:
            raise InterruptedError

    with pytest.raises(InterruptedError):
        passages("One sentence. " * 500, check=cancel)

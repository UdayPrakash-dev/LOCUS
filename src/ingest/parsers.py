from dataclasses import dataclass
from pathlib import Path

import pymupdf


@dataclass
class Section:
    """A titled piece of a doc's text"""

    title: str | None
    text: str


# Normal text extraction, plus joining words split by a hyphen at a line end.
PDF_FLAGS = pymupdf.TEXTFLAGS_TEXT | pymupdf.TEXT_DEHYPHENATE


def parse_pdf(path: Path) -> list[Section]:
    """Return one section per page that has text"""
    sections = []

    with pymupdf.open(path) as pdf:
        for page_no, page in enumerate(pdf, start=1):
            contents = page.get_text(flags=PDF_FLAGS).strip()
            if contents:
                # save contents with exact page no and text
                section = Section(title=f"Page {page_no}", text=contents)
                sections.append(section)
    # if nothing is there
    if not sections:
        raise ValueError("No extractable text")
    return sections


def parse_markdown(path: Path) -> list[Section]:
    """Return one section per heading that has text under it"""
    sections = []
    title = None
    collected = []
    in_code = False

    # for md files use read_text function directly
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            in_code = not in_code
        if line.startswith("#") and not in_code:
            # A new heading starts, so save the section we just finished.
            text = "\n".join(collected).strip()
            if text:
                sections.append(Section(title=title, text=text))
            title = line.lstrip("#").strip()
            collected = []
        else:
            collected.append(line)

    # important edge case;
    # No heading comes after the last section, so save it here.
    text = "\n".join(collected).strip()
    if text:
        sections.append(Section(title=title, text=text))

    # if nothing is there
    if not sections:
        raise ValueError("No extractable text")
    return sections

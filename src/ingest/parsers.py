from dataclasses import dataclass
from pathlib import Path

import pymupdf


@dataclass
class Section:
    """A titled piece of a doc's text"""

    title: str | None
    text: str


def parse_pdf(path: Path) -> list[Section]:
    """Return one section per page that has text"""
    sections = []

    with pymupdf.open(path) as pdf:
        for page_no, page in enumerate(pdf, start=1):
            contents = page.get_text().strip()
            if contents:
                section = Section(title=f"Page {page_no}", text=contents)
                sections.append(section)
    if not sections:
        raise ValueError("No extractable text")
    return sections

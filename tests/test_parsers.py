import pymupdf
import pytest

from src.ingest.parsers import parse_pdf


def make_pdf(path, pages: list[str]):
    pdf = pymupdf.open()
    for text in pages:
        pdf.new_page().insert_text((72, 72), text)
    pdf.save(path)
    return path


def test_one_section_per_page(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Hello", "Second Page", "Third Page"])
    sections = parse_pdf(path)
    assert len(sections) == 3
    assert sections[1].title == "Page 2"
    assert sections[1].text == "Second Page"


def test_pdf_without_text_is_an_error(tmp_path):
    path = make_pdf(tmp_path / "scan.pdf", [""])
    with pytest.raises(ValueError):
        parse_pdf(path)


def test_blank_page_keeps_real_page_numbers(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["Hello", "", "Goodbye"])
    sections = parse_pdf(path)
    assert len(sections) == 2
    assert sections[1].title == "Page 3"
    assert sections[1].text == "Goodbye"

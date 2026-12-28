import pymupdf
import pytest

from src.ingest.parsers import parse_markdown, parse_pdf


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


def test_markdown_is_split_by_headings(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("Intro\n# Setup\nInstall Docker.\n## Testing\nRun pytest.")
    sections = parse_markdown(path)
    assert len(sections) == 3
    assert sections[0].title is None
    assert sections[2].title == "Testing"
    assert sections[2].text == "Run pytest."


def test_empty_markdown_is_an_error(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("# Title")
    with pytest.raises(ValueError):
        parse_markdown(path)


def test_comment_in_code_block_is_not_a_heading(tmp_path):
    path = tmp_path / "a.md"
    path.write_text("# Setup\nRun this:\n```bash\n# install packages\nuv sync\n```")
    sections = parse_markdown(path)
    assert [s.title for s in sections] == ["Setup"]
    assert "# install packages" in sections[0].text


def test_word_split_across_lines_is_joined(tmp_path):
    path = make_pdf(tmp_path / "a.pdf", ["computa-\ntional cost"])
    assert parse_pdf(path)[0].text == "computational cost"

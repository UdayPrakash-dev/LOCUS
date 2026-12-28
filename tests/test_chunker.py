import pytest

from src.ingest.chunker import chunk_sections, split_words
from src.ingest.parsers import Section


def test_10_words_3_chunks():
    words = "Learn: what a transaction guarantees (all-or-nothing); Alembic migrations (schema versioned)."
    res = split_words(text=words, size=4, overlap=1)
    assert len(res) == 3


def test_3_words_size_4():
    words = "only three words"
    res = split_words(words, 4, 1)
    assert len(res) == 1
    assert res[0] == words


def test_empty_text_gives_empty_list():
    assert split_words("", 4, 1) == []


def test_overlap_size_value():
    words = "only three words"
    with pytest.raises(ValueError):
        split_words(words, 4, 4)


def test_no_repeated_chunk_at_the_end():
    assert split_words("a b c", 4, 2) == ["a b c"]


def test_sections_are_chunked_in_order():
    sections = [Section("Setup", "a b c d e f"), Section("Testing", "x y")]
    chunks = chunk_sections(sections, size=4, overlap=1)
    assert [c.position for c in chunks] == [0, 1, 2]
    assert [c.section for c in chunks] == ["Setup", "Setup", "Testing"]
    # Exact texts also prove that no chunk mixes two sections.
    assert [c.text for c in chunks] == ["a b c d", "d e f", "x y"]


def test_section_without_title_keeps_none():
    chunks = chunk_sections([Section(None, "a b")], size=4, overlap=1)
    assert len(chunks) == 1
    assert chunks[0].section is None


def test_no_sections_gives_no_chunks():
    assert chunk_sections([]) == []

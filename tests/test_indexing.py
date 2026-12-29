import pytest

from src.database.models import Chunk
from src.services.indexing import create_chunk_index, index_chunks
from src.services.opensearch import client
from src.services.search import bm25_search

INDEX = "test_chunks"


@pytest.fixture
def chunk_index():
    """Make an empty index for one test, then remove it."""
    client.indices.delete(index=INDEX, ignore_unavailable=True)
    create_chunk_index(client, INDEX)
    yield INDEX
    client.indices.delete(index=INDEX)


def make_chunks() -> list[Chunk]:
    rows = [("Setup", "Install Docker."), (None, "Run pytest.")]
    return [
        Chunk(id=f"1:1:{i}", doc_id=1, doc_version=1, position=i, section=s, text=t)
        for i, (s, t) in enumerate(rows)
    ]


def search_ids(query: str) -> list[str]:
    client.indices.refresh(index=INDEX)  # make new chunks visible now
    return [result.id for result in bm25_search(client, INDEX, query, 5)]


def test_chunks_are_found_by_text_and_section(chunk_index):
    index_chunks(client, INDEX, "guide.md", make_chunks())
    assert search_ids("docker") == ["1:1:0"]
    assert search_ids("setup") == ["1:1:0"]  # only in the section name


def test_indexing_twice_gives_no_duplicates(chunk_index):
    index_chunks(client, INDEX, "guide.md", make_chunks())
    index_chunks(client, INDEX, "guide.md", make_chunks())
    client.indices.refresh(index=INDEX)
    assert client.count(index=INDEX)["count"] == 2


def test_chunk_without_section_uses_the_file_name(chunk_index):
    index_chunks(client, INDEX, "guide.md", make_chunks())
    client.indices.refresh(index=INDEX)
    result = bm25_search(client, INDEX, "pytest", 5)[0]
    assert result.title == "guide.md"

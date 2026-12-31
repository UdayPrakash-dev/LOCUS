import pytest
from sqlalchemy import delete

from scripts import rebuild_index
from src.config import settings
from src.database.connection import SessionLocal
from src.database.models import Chunk, Document
from src.services.indexing import create_chunk_index, index_chunks
from src.services.opensearch import client
from src.services.search import bm25_search

INDEX = "test_rebuild"
WORD = "zebracorn"  # a word no real upload contains


def make_chunk(doc_id: int, text: str) -> Chunk:
    return Chunk(
        id=f"{doc_id}:1:0", doc_id=doc_id, doc_version=1, position=0, text=text
    )


def search_ids() -> list[str]:
    return [result.id for result in bm25_search(client, INDEX, WORD, 5)]


def remove_test_indexes() -> None:
    for index in client.indices.get(index=f"{INDEX}*"):
        client.indices.delete(index=index)


@pytest.fixture
def saved_document(monkeypatch):
    """Save one document in Postgres, and fill the index with an outdated chunk."""
    monkeypatch.setattr(settings, "CHUNK_INDEX", INDEX)
    remove_test_indexes()
    with SessionLocal.begin() as session:
        doc = Document(title="a.md", file_path="/tmp/a.md", file_type="md")
        session.add(doc)
        session.flush()
        doc_id = doc.id
        session.add(make_chunk(doc_id, f"The {WORD} lives here."))

    create_chunk_index(client, INDEX)
    index_chunks(client, INDEX, "old.md", [make_chunk(999999999, f"Old {WORD}.")])
    client.indices.refresh(index=INDEX)
    yield doc_id

    remove_test_indexes()
    with SessionLocal.begin() as session:
        session.execute(delete(Chunk).where(Chunk.doc_id == doc_id))
        session.execute(delete(Document).where(Document.id == doc_id))


def test_rebuilt_index_matches_postgres(saved_document):
    assert search_ids() == ["999999999:1:0"]
    rebuild_index.rebuild()
    assert search_ids() == [f"{saved_document}:1:0"]


def test_rebuilding_again_leaves_one_index(saved_document):
    rebuild_index.rebuild()
    rebuild_index.rebuild()
    assert search_ids() == [f"{saved_document}:1:0"]
    assert len(client.indices.get(index=f"{INDEX}*")) == 1


def test_failed_rebuild_keeps_the_old_index(saved_document, monkeypatch):
    def fail(index_name: str) -> int:
        raise RuntimeError("Postgres went away")

    monkeypatch.setattr(rebuild_index, "fill_index", fail)
    with pytest.raises(RuntimeError):
        rebuild_index.rebuild()
    assert search_ids() == ["999999999:1:0"]
    assert len(client.indices.get(index=f"{INDEX}*")) == 1

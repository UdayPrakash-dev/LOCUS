"""Rebuild the search index from Postgres, then switch search to it.

Stop the worker first. Changes it makes during a rebuild would be missed.
"""

from datetime import datetime

from sqlalchemy import select

from src.config import settings
from src.database.connection import SessionLocal
from src.database.models import Chunk, Document, IndexJob
from src.services.indexing import create_chunk_index, index_chunks, switch_index
from src.services.opensearch import client


def fill_index(index_name: str) -> int:
    """Copy every document's chunks from Postgres. Return how many."""
    total = 0
    with SessionLocal() as session:
        documents = session.scalars(select(Document).where(~Document.deleted)).all()
        for doc in documents:
            query = select(Chunk).where(Chunk.doc_id == doc.id).order_by(Chunk.position)
            chunks = list(session.scalars(query))
            index_chunks(client, index_name, doc.title, chunks)
            total += len(chunks)
    return total


def rebuild() -> int:
    """Build a new index beside the old one and switch to it if it's complete."""
    with SessionLocal() as session:
        if session.scalar(select(IndexJob).where(IndexJob.status == "running")):
            raise SystemExit("A job is running. Stop the worker and try again.")

    new_index = f"{settings.CHUNK_INDEX}_{datetime.now():%Y%m%d_%H%M%S_%f}"
    create_chunk_index(client, new_index)
    try:
        expected = fill_index(new_index)
        client.indices.refresh(index=new_index)
        found = client.count(index=new_index)["count"]
        if found != expected:
            raise RuntimeError(f"Expected {expected} chunks but found {found}")
    except Exception:
        client.indices.delete(index=new_index)  # the old index stays in use
        raise

    switch_index(client, settings.CHUNK_INDEX, new_index)
    print(f"OK: '{settings.CHUNK_INDEX}' now uses {new_index} ({found} chunks)")
    return found


if __name__ == "__main__":
    rebuild()

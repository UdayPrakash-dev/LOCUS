from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.models import Document, IndexJob


def create_document(
    session: Session,
    title: str,
    file_path: str,
    file_type: str,
    content_hash: str | None = None,
) -> IndexJob:
    """Add a document and its indexing job. The caller commits"""
    # id,title,file_path,file_type, and other defaults
    doc = Document(
        title=title, file_path=file_path, file_type=file_type, content_hash=content_hash
    )
    session.add(doc)
    session.flush()

    # id, doc_id, doc_version,status, attempts, last_error
    job = IndexJob(doc_id=doc.id, doc_version=doc.version)
    session.add(job)
    session.flush()
    return job


def delete_document(session: Session, doc_id: int) -> IndexJob | None:
    """Mark a document as deleted and add a job. None if it doesn't exist."""
    # Get the doc, if its None / already deleted, return None
    doc = session.get(Document, doc_id)
    if doc is None or doc.deleted == True:
        return None
    doc.deleted = True
    job = IndexJob(doc_id=doc.id, doc_version=doc.version)
    session.add(job)
    session.flush()
    return job


def update_document(
    session: Session,
    doc_id: int,
    title: str,
    file_path: str,
    file_type: str,
    content_hash: str | None = None,
) -> IndexJob | None:
    """Give a document a new file and version, and add a job. None if not found."""
    doc = session.get(Document, doc_id, with_for_update=True)
    # with_for_update locks the row, without this , two PUTs at the same moment could both read version 1 and save version 2
    if doc is None or doc.deleted:
        return None
    doc.title = title
    doc.file_path = file_path
    doc.file_type = file_type
    doc.version += 1
    doc.status = "pending"
    doc.content_hash = content_hash
    job = IndexJob(
        doc_id=doc.id,
        doc_version=doc.version,
    )
    session.add(job)
    session.flush()
    return job


def find_duplicate(session: Session, content_hash: str) -> Document | None:
    """Return a live document with the same content, or None"""
    query = (
        select(Document)
        .where(
            Document.content_hash == content_hash,
            Document.deleted.is_(False),
            Document.status != "failed",
        )
        .limit(1)
    )
    return session.scalar(query)

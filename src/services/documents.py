from sqlalchemy.orm import Session

from src.database.models import Document, IndexJob


def create_document(
    session: Session, title: str, file_path: str, file_type: str
) -> IndexJob:
    """Add a document and its indexing job. The caller commits"""
    # id,title,file_path,file_type, and other defaults
    doc = Document(title=title, file_path=file_path, file_type=file_type)
    session.add(doc)
    session.flush()

    # id, doc_id, doc_version,status, attempts, last_error
    job = IndexJob(doc_id=doc.id, doc_version=doc.version)
    session.add(job)
    session.flush()
    return job

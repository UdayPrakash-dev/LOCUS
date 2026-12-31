from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile

from src.config import settings
from src.database.connection import SessionLocal
from src.services.documents import (
    create_document,
    delete_document,
    find_duplicate,
    update_document,
)
from src.services.storage import hash_file, save_upload

router = APIRouter()

ALLOWED_TYPES = {"pdf", "md"}
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB


def validate_upload(file: UploadFile) -> str:
    """Return the file type, or raise an HTTP error if the file isn't allowed."""
    file_type: str = Path(file.filename).suffix.lower().lstrip(".")
    if file_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=415, detail="File Type isnt supported")
    if file.size > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File Size too large")
    if file_type == "pdf":
        line = file.file.read(5)
        file.file.seek(0)
        if line != b"%PDF-":
            raise HTTPException(status_code=415, detail="Not a valid PDF")

    return file_type


@router.post("/documents", status_code=202)
def upload_document(file: UploadFile) -> dict[str, int]:
    """Save an uploaded file and queue it for indexing."""
    file_type = validate_upload(file)
    content_hash = hash_file(file.file)
    reject_duplicate(content_hash)
    file_path = save_upload(
        file.file, file_type=file_type, upload_dir=Path(settings.UPLOAD_DIR)
    )
    with SessionLocal.begin() as session:
        job = create_document(
            session,
            title=file.filename,
            file_path=str(file_path),
            file_type=file_type,
            content_hash=content_hash,
        )
        doc_id = job.doc_id
        job_id = job.id
    return {"document_id": doc_id, "job_id": job_id}


@router.delete("/documents/{doc_id}", status_code=202)
def remove_document(doc_id: int) -> dict[str, int]:
    """Queue a doc for deletion"""
    with SessionLocal.begin() as session:
        job = delete_document(session, doc_id)
        if job is None:
            raise HTTPException(404, detail="File Not Found/Already Deleted")
        return {"document_id": doc_id, "job_id": job.id}


@router.put("/documents/{doc_id}", status_code=202)
def replace_document(doc_id: int, file: UploadFile) -> dict[str, int]:
    """Save a new version of a document and queue it for indexing."""
    file_type = validate_upload(file)
    content_hash = hash_file(file.file)
    reject_duplicate(content_hash)
    file_path = save_upload(
        file.file, file_type=file_type, upload_dir=Path(settings.UPLOAD_DIR)
    )
    with SessionLocal.begin() as session:
        job = update_document(
            session, doc_id, file.filename, str(file_path), file_type, content_hash
        )
        if job is None:
            file_path.unlink()
            raise HTTPException(404, detail="Document not found")
        return {"document_id": doc_id, "job_id": job.id}


def reject_duplicate(content_hash: str) -> None:
    """Raise a 409 if this file is already stored"""
    with SessionLocal() as session:
        doc = find_duplicate(session, content_hash)
        if doc is not None:
            raise HTTPException(
                409, detail=f"This file is already uploaded document : {doc.id}"
            )

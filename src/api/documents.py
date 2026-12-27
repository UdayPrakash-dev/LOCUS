from io import BytesIO
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile

from src.config import settings
from src.database.connection import SessionLocal
from src.services.documents import create_document
from src.services.storage import save_upload

router = APIRouter()

ALLOWED_TYPES = {"pdf", "md"}
MAX_UPLOAD_BYTES = 50 * 1024 * 1024  # 50 MB


def validate_upload(file: UploadFile) -> str:
    """Return the file type, or raise an HTTP error if the file isn't allowed."""
    # if file is None:
    #     raise HTTPException(status_code=415, detail="Not a file")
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
    file_path = save_upload(
        file.file, file_type=file_type, upload_dir=Path(settings.UPLOAD_DIR)
    )
    with SessionLocal.begin() as session:
        job = create_document(
            session, title=file.filename, file_path=str(file_path), file_type=file_type
        )
        doc_id = job.doc_id
        job_id = job.id
    return {"document_id": doc_id, "job_id": job_id}

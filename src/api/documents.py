from pathlib import Path

from fastapi import APIRouter, UploadFile

from src.config import settings
from src.database.connection import SessionLocal
from src.services.documents import create_document
from src.services.storage import save_upload

router = APIRouter()


@router.post("/documents", status_code=202)
def upload_document(file: UploadFile) -> dict[str, int]:
    """Save an uploaded file and queue it for indexing."""
    file_type: str = Path(file.filename).suffix.lower().lstrip(".")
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

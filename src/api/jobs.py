from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from src.database.connection import SessionLocal
from src.database.models import IndexJob


class JobStatus(BaseModel):
    id: int
    document_id: int
    attempts: int
    status: str
    last_error: str | None


router = APIRouter()


@router.get("/jobs/{job_id}")
def get_job(job_id: int) -> JobStatus:
    """Return the status of an indexing job"""
    with SessionLocal() as session:
        job = session.get(IndexJob, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return JobStatus(
            id=job.id,
            document_id=job.doc_id,
            attempts=job.attempts,
            status=job.status,
            last_error=job.last_error,
        )

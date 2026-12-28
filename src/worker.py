from sqlalchemy import select
from sqlalchemy.orm import Session

from src.database.models import IndexJob


def claim_job(session: Session) -> IndexJob | None:
    """Claim the oldest pending job, or return None. The caller commits."""
    query = (
        select(IndexJob)
        .where(IndexJob.status == "pending")
        .order_by(IndexJob.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    job = session.scalar(query)

    if job is None:
        return None
    job.status = "Running"
    job.attempts += 1
    return job

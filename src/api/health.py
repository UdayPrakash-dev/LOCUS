from fastapi import APIRouter
from starlette.responses import JSONResponse

from src.database.connection import check_postgres
from src.services.opensearch import check_opensearch

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok"}


@router.get("/ready")
def ready():
    postgres = check_postgres()
    opensearch = check_opensearch()
    body = {"postgres": postgres, "opensearch": opensearch}

    if not (postgres and opensearch):
        return JSONResponse(status_code=503, content={"status": "not ready", **body})

    return {"status": "ready", **body}

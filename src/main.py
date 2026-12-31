from fastapi import FastAPI

from src.api.documents import router as documents_router
from src.api.health import router as health_router
from src.api.jobs import router as job_router
from src.api.search import router as search_router

app = FastAPI()

app.include_router(health_router)
app.include_router(search_router)
app.include_router(documents_router)
app.include_router(job_router)


@app.get("/")
def hello():
    return {"message": "Vannakkam"}

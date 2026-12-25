from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from src.config import settings
from src.services.opensearch import client
from src.services.search import SearchResult, bm25_search


class SearchRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=10, ge=1, le=100)


router = APIRouter()


@router.post(
    "/search",
)
def search(request: SearchRequest) -> list[SearchResult]:
    return bm25_search(
        client=client,
        index_name=settings.SEARCH_INDEX,
        query=request.query,
        top_k=request.top_k,
    )

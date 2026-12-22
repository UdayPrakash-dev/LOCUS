from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from src.services.opensearch import client


class SearchRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    query: str = Field(min_length=1, max_length=500)
    top_k: int = Field(default=10, ge=1, le=100)


class SearchResult(BaseModel):
    id: str
    title: str
    score: float


router = APIRouter()


@router.post(
    "/search",
)
def search(request: SearchRequest) -> list[SearchResult]:
    response = client.search(
        index="test_docs",
        body={
            "size": request.top_k,
            "query": {
                "multi_match": {"query": request.query, "fields": ["title^2", "body"]}
            },
        },
    )

    hits = response["hits"]["hits"]

    return [
        SearchResult(
            id=hit["_id"],
            title=hit["_source"]["title"],
            score=hit["_score"],
        )
        for hit in hits
    ]

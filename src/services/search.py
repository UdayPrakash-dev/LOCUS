from opensearchpy import OpenSearch
from pydantic import BaseModel


class SearchResult(BaseModel):
    id: str
    title: str
    text: str
    score: float


def bm25_search(
    client: OpenSearch, index_name: str, query: str, top_k: int
) -> list[SearchResult]:
    response = client.search(
        index=index_name,
        body={
            "size": top_k,
            "query": {
                "multi_match": {
                    "query": query,
                    "fields": ["title^2", "body"],
                    "tie_breaker": 0.5,
                }
            },
        },
    )

    hits = response["hits"]["hits"]

    return [
        SearchResult(
            id=hit["_id"],
            title=hit["_source"]["title"],
            text=hit["_source"]["body"],
            score=hit["_score"],
        )
        for hit in hits
    ]

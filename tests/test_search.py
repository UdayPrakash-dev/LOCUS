import pytest
from fastapi.testclient import TestClient  # testclinet talks to fastapi

from src.main import app
from src.services.opensearch import (
    client as opensearch_client,  # opensearchclient talks to opensearch lib
)


@pytest.fixture
def test_client() -> TestClient:
    return TestClient(app)


def test_distillation_search_returns_doc_01(test_client: TestClient):
    response = test_client.post(
        "/search",
        json={"query": "distillation", "top_k": 5},
    )

    assert response.status_code == 200

    results = response.json()
    assert results[0]["id"] == "doc-01"
    assert "distillation" in results[0]["text"]


def test_search_with_no_matches_return_empty_list(test_client: TestClient):
    response = test_client.post("/search", json={"query": "xyzabc123"})

    assert response.status_code == 200
    assert response.json() == []


def test_return_total_doc_count(test_client: TestClient):
    response = opensearch_client.count(index="test_docs")

    assert response["count"] == 10

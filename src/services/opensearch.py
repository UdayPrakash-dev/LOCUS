from opensearchpy import OpenSearch

from src.config import settings

client = OpenSearch(
    hosts=[settings.OPENSEARCH_URL],  # list of opensearch endpoints
    timeout=3,
    max_retries=0,  # I am preventing retries from delaying readiness checks
)


def check_opensearch() -> bool:
    try:
        return client.cluster.health()["status"] != "red"
    except Exception:
        return False

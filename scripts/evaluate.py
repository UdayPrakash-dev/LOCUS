import csv
import json
import os
from pathlib import Path

from opensearchpy import OpenSearch

from src.evaluation.metrics import ndcg_at_k, recall_at_k, reciprocal_rank
from src.services.search import bm25_search

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
OPENSEARCH_URL = os.environ.get("OPENSEARCH_URL") or "http://localhost:9200"


def load_queries(path: Path) -> dict[str, str]:
    """Return {query_id:query_text} extracted from queries.jsonl"""
    queries = {}
    with path.open(mode="r", encoding="utf-8") as file:
        for line in file:
            row = json.loads(line)
            queries[row["_id"]] = row["text"]

    return queries


def load_qrels(path: Path) -> dict[str, dict[str, int]]:
    """
    Return {query_id:{doc_id:relevance}} from qrels
    """

    qrels = {}

    with path.open(encoding="utf-8") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            query_id = row["query-id"]
            doc_id = row["corpus-id"]
            if query_id not in qrels:
                qrels[query_id] = {}
            qrels[query_id][doc_id] = int(row["score"])

    return qrels


def evaluate_query(
    client: OpenSearch, index_name: str, query: str, correct_docs: dict[str, int]
) -> dict[str, float]:
    """Search with one query and return its three scores."""
    results = bm25_search(client, index_name, query, top_k=100)
    ranked_ids = [result.id for result in results]

    return {
        "ndcg@10": ndcg_at_k(ranked_ids, correct_docs, k=10),
        "recall@100": recall_at_k(ranked_ids, correct_docs, k=100),
        "mrr@10": reciprocal_rank(ranked_ids, correct_docs, k=10),
    }


if __name__ == "__main__":
    queries = load_queries(DATA_DIR / "nfcorpus" / "queries.jsonl")
    qrels = load_qrels(DATA_DIR / "nfcorpus" / "qrels" / "test.tsv")
    print("queries:", len(queries))
    print("queries with answers", len(qrels))
    print("PLAIN-2 answers:", len(qrels["PLAIN-2"]))

    client = OpenSearch(hosts=[OPENSEARCH_URL], timeout=30)

    query_id = "PLAIN-2"
    scores = evaluate_query(client, "nfcorpus", queries[query_id], qrels[query_id])
    print(queries[query_id])
    print(scores)

    client.close()

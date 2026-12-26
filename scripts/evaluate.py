import argparse
import csv
import json
import os
from datetime import date
from pathlib import Path

from opensearchpy import OpenSearch

from src.evaluation.metrics import ndcg_at_k, recall_at_k, reciprocal_rank
from src.services.search import bm25_search

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
OPENSEARCH_URL = os.environ.get("OPENSEARCH_URL") or "http://localhost:9200"
RESULTS_DIR = Path(__file__).resolve().parent.parent / "results"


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


def evaluate_all(
    client: OpenSearch,
    index_name: str,
    queries: dict[str, str],
    qrels: dict[str, dict[str, int]],
) -> dict[str, float]:
    """Return the average of each metric over all queries that have answers"""
    scores = []
    # qrels format: {"query-id":{"corpus-id":score}}
    # queries format: {"query-id":"text"}
    for query_id, correct_docs in qrels.items():
        result = evaluate_query(client, index_name, queries[query_id], correct_docs)
        scores.append(result)

    # scores is a list of dict which has {"ndcg","recall","mrr"}

    averages = {}
    if not scores:
        raise ValueError("No queries to evaluate")
    for metric in scores[0]:
        val = 0
        for j in range(len(scores)):
            val += scores[j][metric]
        val = val / len(scores)
        averages[metric] = val
    return averages


def save_results(
    dataset: str, split: str, num_queries: int, metrics: dict[str, float]
) -> Path:
    "Save one evaluation run as JSON and return the file's path"
    folder = RESULTS_DIR / "reports"
    folder.mkdir(parents=True, exist_ok=True)

    file = folder / f"BM25_{dataset}_{split}.json"

    today_str = date.today().strftime("%d-%m-%Y")

    res = {
        "method": "bm25",
        "dataset": dataset,
        "split": split,
        "num_queries": num_queries,
        "metrics": metrics,
        "date": today_str,
    }

    with file.open("w", encoding="utf-8") as f:
        json.dump(res, f, indent=2)

    return file


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="choose dataset")
    parser.add_argument("--dataset", choices=["fiqa", "nfcorpus"], default="nfcorpus")
    parser.add_argument("--split", choices=["train", "dev", "test"], default="dev")
    args = parser.parse_args()

    print(f"Selected Dataset is : {args.dataset}")
    print(f"Selected split is : {args.split}")

    return args


if __name__ == "__main__":
    args = parse_args()
    queries = load_queries(DATA_DIR / args.dataset / "queries.jsonl")
    qrels = load_qrels(DATA_DIR / args.dataset / "qrels" / f"{args.split}.tsv")
    print("queries:", len(queries))
    print("queries with answers", len(qrels))

    client = OpenSearch(hosts=[OPENSEARCH_URL], timeout=30)

    # query_id = "PLAIN-2"
    # scores = evaluate_query(client, "nfcorpus", queries[query_id], qrels[query_id])
    # print(queries[query_id])
    # print(scores)
    results = evaluate_all(client, args.dataset, queries, qrels)
    path_saved = save_results(args.dataset, args.split, len(qrels), results)
    print(f"Results of the run are saved in {path_saved}")
    print(results)

    client.close()

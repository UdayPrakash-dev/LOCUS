import csv
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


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


if __name__ == "__main__":
    queries = load_queries(DATA_DIR / "nfcorpus" / "queries.jsonl")
    qrels = load_qrels(DATA_DIR / "nfcorpus" / "qrels" / "test.tsv")
    print("queries:", len(queries))
    print("queries with answers", len(qrels))
    print("PLAIN-2 answers:", len(qrels["PLAIN-2"]))

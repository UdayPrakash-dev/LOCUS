import math


def reciprocal_rank(ranked_ids: list[str], qrels: dict[str, int], k: int) -> float:
    for position, doc_id in enumerate(ranked_ids[:k], start=1):
        if doc_id in qrels:
            return 1 / position
    return 0


def recall_at_k(ranked_ids: list[str], qrels: dict[str, int], k: int) -> float:
    found = 0

    for doc_id in ranked_ids[:k]:
        if doc_id in qrels:
            found += 1

    if len(qrels) != 0:
        return found / len(qrels)
    else:
        return 0


def dcg(relevances: list[int]) -> float:
    total = 0.0
    for position, relevance in enumerate(relevances, start=1):
        if relevance:
            total += relevance / math.log2(position + 1)
    return total


def ndcg_at_k(ranked_ids: list[str], qrels: dict[str, int], k: int) -> float:
    actual = [qrels.get(doc_id, 0) for doc_id in ranked_ids[:k]]
    ideal = sorted(qrels.values(), reverse=True)[:k]

    IDCG = dcg(ideal)
    if IDCG == 0:
        return 0.0
    return dcg(actual) / IDCG

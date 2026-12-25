def reciprocal_rank(ranked_ids: list[str], qrels: dict[str, int], k: int) -> float:
    for position, doc_id in enumerate(ranked_ids[:k], start=1):
        if doc_id in qrels:
            return 1 / position
    return 0

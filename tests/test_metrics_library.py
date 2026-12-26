import random

import pytest
import pytrec_eval

from src.evaluation.metrics import ndcg_at_k, recall_at_k, reciprocal_rank


def test_metrics_match_pytrec_eval():
    random.seed(0)
    docs = [f"d{i}" for i in range(200)]

    for _ in range(100):
        # Fake search results, best first, and fake correct answers.
        ranked = random.sample(docs, 100)
        correct = {doc_id: random.choice([1, 2]) for doc_id in random.sample(docs, 20)}

        # The library sorts by score, so earlier results get bigger scores.
        scores = {doc_id: 100 - i for i, doc_id in enumerate(ranked)}

        evaluator = pytrec_eval.RelevanceEvaluator(
            {"q1": correct}, {"ndcg_cut.10", "recall.100", "recip_rank"}
        )
        expected = evaluator.evaluate({"q1": scores})["q1"]

        assert ndcg_at_k(ranked, correct, k=10) == pytest.approx(
            expected["ndcg_cut_10"]
        )
        assert recall_at_k(ranked, correct, k=100) == pytest.approx(
            expected["recall_100"]
        )
        # recip_rank has no top-10 limit, so compare over the full list.
        assert reciprocal_rank(ranked, correct, k=100) == pytest.approx(
            expected["recip_rank"]
        )

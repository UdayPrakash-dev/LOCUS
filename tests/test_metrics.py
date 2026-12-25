import pytest

from src.evaluation.metrics import dcg, ndcg_at_k, recall_at_k, reciprocal_rank


def test_no_correct_result_scores_zero():
    assert reciprocal_rank(["d5", "d8"], {"d2": 1}, k=10) == 0


def test_first_correct_result_at_position_3():
    score = reciprocal_rank(["d5", "d1", "d3", "d8"], {"d3": 1, "d6": 1}, k=10)
    assert score == pytest.approx(1 / 3)


def test_ignores_results_after_k():
    assert reciprocal_rank(["d5", "d1", "d3", "d8"], {"d3": 1, "d6": 1}, k=2) == 0


def test_recall_finds_one_of_two():
    assert recall_at_k(["d5", "d1", "d3", "d8"], {"d3": 1, "d6": 1}, k=10) == 1 / 2


def test_recall_finds_nothing():
    assert recall_at_k(["d5", "d8"], {"d2": 1}, k=10) == 0


def test_dcg_two_correct_at_top():
    assert dcg([1, 1, 0, 0]) == pytest.approx(1.631, abs=0.001)


def test_dcg_one_correct_at_position_3():
    assert dcg([0, 0, 1, 0]) == pytest.approx(0.5)


def test_ndcg_perfect_order_is_one():
    assert ndcg_at_k(["d1", "d4", "d7"], {"d1": 1, "d4": 1}, k=10) == pytest.approx(1)


def test_ndcg_counts_missing_documents():
    score = ndcg_at_k(["d5", "d1", "d3", "d8"], {"d3": 1, "d6": 1}, k=10)
    assert score == pytest.approx(0.307, abs=0.001)

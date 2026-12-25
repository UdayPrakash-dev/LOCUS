import pytest

from src.evaluation.metrics import recall_at_k, reciprocal_rank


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

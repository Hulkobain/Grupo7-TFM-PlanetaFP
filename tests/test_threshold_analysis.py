import numpy as np
import pandas as pd
import pytest

from src.ml.threshold_analysis import analyze_splits, threshold_metrics


class StubModel:
    def __init__(self, probabilities: list[float]) -> None:
        self.probabilities = np.asarray(probabilities, dtype=float)

    def predict_proba(self, features: pd.DataFrame) -> np.ndarray:
        if len(features) != len(self.probabilities):
            raise AssertionError("Número de filas inesperado en la matriz de features")
        return np.column_stack([1 - self.probabilities, self.probabilities])


def test_threshold_metrics_counts_rates_and_cost() -> None:
    metrics = threshold_metrics(
        [0, 0, 1, 1],
        [0.1, 0.6, 0.4, 0.9],
        thresholds=[0.5],
        false_negative_cost=5.0,
        false_positive_cost=1.0,
    )

    assert len(metrics) == 1
    row = metrics[0]
    assert row["threshold"] == 0.5
    assert row["true_positives"] == 1
    assert row["false_positives"] == 1
    assert row["false_negatives"] == 1
    assert row["true_negatives"] == 1
    assert row["recall"] == pytest.approx(0.5)
    assert row["precision"] == pytest.approx(0.5)
    assert row["f1"] == pytest.approx(0.5)
    assert row["expected_cost"] == pytest.approx(6.0)
    assert row["cost_per_1000_orders"] == pytest.approx(1500.0)


def test_threshold_metrics_activates_at_the_threshold_inclusive() -> None:
    metrics = threshold_metrics([0, 1], [0.5, 0.5], thresholds=[0.5])

    row = metrics[0]
    assert row["true_positives"] == 1
    assert row["false_positives"] == 1
    assert row["false_negatives"] == 0


@pytest.mark.parametrize(
    ("y_true", "y_prob", "thresholds", "fn_cost", "fp_cost", "message"),
    [
        ([0, 2], [0.2, 0.8], [0.5], 5.0, 1.0, "únicamente 0 o 1"),
        ([0, 1], [0.2], [0.5], 5.0, 1.0, "mismo tamaño"),
        ([0, 1], [0.2, float("nan")], [0.5], 5.0, 1.0, "probabilidades finitas"),
        ([0, 1], [0.2, 1.1], [0.5], 5.0, 1.0, "probabilidades finitas"),
        ([0, 1], [0.2, 0.8], [], 5.0, 1.0, "secuencia no vacía"),
        ([0, 1], [0.2, 0.8], [1.1], 5.0, 1.0, "finitos entre 0 y 1"),
        ([0, 1], [0.2, 0.8], [0.5], -1.0, 1.0, "coste finito no negativo"),
        ([0, 1], [0.2, 0.8], [0.5], 5.0, float("inf"), "coste finito no negativo"),
    ],
)
def test_threshold_metrics_rejects_invalid_inputs(
    y_true: list[int],
    y_prob: list[float],
    thresholds: list[float],
    fn_cost: float,
    fp_cost: float,
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        threshold_metrics(y_true, y_prob, thresholds, fn_cost, fp_cost)


def test_analyze_splits_returns_metrics_and_recommends_lowest_cost() -> None:
    X_test = pd.DataFrame({"feature": [0.0, 1.0, 2.0, 3.0]})
    y_test = np.array([0, 0, 1, 1])
    model = StubModel([0.1, 0.6, 0.4, 0.9])

    result = analyze_splits(
        model,
        X_test,
        y_test,
        ["feature"],
        thresholds=[0.4, 0.6],
        false_negative_cost=5.0,
        false_positive_cost=1.0,
    )

    assert result["n_test"] == 4
    assert result["positive_rate"] == pytest.approx(0.5)
    rows = {row["threshold"]: row for row in result["metrics"]}
    assert rows[0.4]["expected_cost"] == pytest.approx(1.0)
    assert rows[0.4]["false_negatives"] == 0
    assert rows[0.6]["expected_cost"] == pytest.approx(6.0)
    assert result["recommended"]["threshold"] == 0.4


def test_analyze_splits_rejects_missing_features() -> None:
    X_test = pd.DataFrame({"feature": [0.0, 1.0]})
    model = StubModel([0.2, 0.8])

    with pytest.raises(ValueError, match="Faltan features"):
        analyze_splits(model, X_test, [0, 1], ["missing"])

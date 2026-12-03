from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score

from .config import load_config
from .pipeline import prepare_data

DEFAULT_CONFIG_PATH = Path("src/ml/config.yaml")
DEFAULT_OUTPUT = Path("src/ml/artifacts/threshold_analysis.json")
DEFAULT_THRESHOLDS = (0.3, 0.4, 0.5, 0.6, 0.7)
DEFAULT_FALSE_NEGATIVE_COST = 5.0
DEFAULT_FALSE_POSITIVE_COST = 1.0


def _as_binary_vector(values: Sequence[float], name: str) -> np.ndarray:
    array = np.asarray(values)
    if array.ndim != 1:
        raise ValueError(f"{name} debe ser un vector unidimensional")
    if array.size == 0:
        raise ValueError(f"{name} no puede estar vacío")
    if not np.isin(array, [0, 1]).all():
        raise ValueError(f"{name} debe contener únicamente 0 o 1")
    return array.astype(int)


def _as_probability_vector(values: Sequence[float]) -> np.ndarray:
    array = np.asarray(values, dtype=float)
    if array.ndim != 1:
        raise ValueError("y_prob debe ser un vector unidimensional")
    if array.size == 0:
        raise ValueError("y_prob no puede estar vacío")
    if not np.isfinite(array).all() or ((array < 0) | (array > 1)).any():
        raise ValueError("y_prob debe contener probabilidades finitas entre 0 y 1")
    return array


def _as_thresholds(thresholds: Sequence[float]) -> np.ndarray:
    array = np.asarray(thresholds, dtype=float)
    if array.ndim != 1 or array.size == 0:
        raise ValueError("thresholds debe ser una secuencia no vacía de umbrales")
    if not np.isfinite(array).all() or ((array < 0) | (array > 1)).any():
        raise ValueError("Los umbrales deben ser valores finitos entre 0 y 1")
    return array


def _as_cost(value: float, name: str) -> float:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not np.isfinite(value)
        or value < 0
    ):
        raise ValueError(f"{name} debe ser un coste finito no negativo")
    return float(value)


def threshold_metrics(
    y_true: Sequence[int],
    y_prob: Sequence[float],
    thresholds: Sequence[float] = DEFAULT_THRESHOLDS,
    false_negative_cost: float = DEFAULT_FALSE_NEGATIVE_COST,
    false_positive_cost: float = DEFAULT_FALSE_POSITIVE_COST,
) -> list[dict[str, float | int]]:
    """Calcula métricas y coste esperado para cada umbral de decisión.

    Se evalúa sobre el conjunto de test temporal: el umbral no participa en el
    entrenamiento ni en el *early stopping*. El coste es ilustrativo y
    configurable (por defecto, un falso negativo cuesta cinco veces más que un
    falso positivo).
    """

    targets = _as_binary_vector(y_true, "y_true")
    probabilities = _as_probability_vector(y_prob)
    if targets.shape != probabilities.shape:
        raise ValueError("y_true e y_prob deben tener el mismo tamaño")

    threshold_values = _as_thresholds(thresholds)
    fn_cost = _as_cost(false_negative_cost, "false_negative_cost")
    fp_cost = _as_cost(false_positive_cost, "false_positive_cost")

    rows: list[dict[str, float | int]] = []
    for threshold in threshold_values:
        predictions = (probabilities >= threshold).astype(int)
        matrix = confusion_matrix(targets, predictions, labels=[0, 1])
        true_negatives, false_positives, false_negatives, true_positives = (
            int(value) for value in matrix.ravel()
        )

        recall = float(recall_score(targets, predictions, zero_division=0))
        precision = float(precision_score(targets, predictions, zero_division=0))
        f1 = float(f1_score(targets, predictions, zero_division=0))
        expected_cost = false_negatives * fn_cost + false_positives * fp_cost

        rows.append(
            {
                "threshold": float(threshold),
                "true_positives": true_positives,
                "false_positives": false_positives,
                "false_negatives": false_negatives,
                "true_negatives": true_negatives,
                "recall": float(recall),
                "precision": float(precision),
                "f1": float(f1),
                "expected_cost": float(expected_cost),
                "cost_per_1000_orders": float(expected_cost / targets.size * 1000),
            }
        )
    return rows


def analyze_splits(
    model: Any,
    X_test: pd.DataFrame,
    y_test: Sequence[int],
    feature_names: Sequence[str],
    thresholds: Sequence[float] = DEFAULT_THRESHOLDS,
    false_negative_cost: float = DEFAULT_FALSE_NEGATIVE_COST,
    false_positive_cost: float = DEFAULT_FALSE_POSITIVE_COST,
) -> dict[str, Any]:
    """Evalúa un modelo ya entrenado sobre el segmento de test temporal."""

    ordered_features = list(feature_names)
    if not ordered_features:
        raise ValueError("feature_names no puede estar vacío")
    missing = sorted(set(ordered_features) - set(X_test.columns))
    if missing:
        raise ValueError(f"Faltan features en el conjunto de test: {missing}")

    probabilities = np.asarray(
        model.predict_proba(X_test[ordered_features]),
        dtype=float,
    )
    if probabilities.ndim != 2 or probabilities.shape[1] != 2:
        raise ValueError("El modelo debe devolver probabilidades para dos clases")
    if probabilities.shape[0] != len(X_test):
        raise ValueError("El modelo devolvió un número inesperado de predicciones")

    targets = _as_binary_vector(y_test, "y_test")
    if targets.size != len(X_test):
        raise ValueError("y_test debe tener el mismo tamaño que X_test")

    rows = threshold_metrics(
        targets,
        probabilities[:, 1],
        thresholds,
        false_negative_cost,
        false_positive_cost,
    )
    recommended = min(
        rows,
        key=lambda row: (row["expected_cost"], -row["recall"]),
    )
    return {
        "n_test": int(targets.size),
        "positive_rate": float(targets.mean()),
        "metrics": rows,
        "recommended": recommended,
    }


def load_model(artifact_dir: Path) -> tuple[xgb.XGBClassifier, dict[str, Any]]:
    metadata_path = artifact_dir / "model_metadata.json"
    if not metadata_path.is_file():
        raise FileNotFoundError(f"No se encuentra el metadata del modelo en {metadata_path}")

    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict):
        raise ValueError("El metadata del modelo debe ser un objeto JSON")

    model_file = metadata.get("model_file")
    if not isinstance(model_file, str) or not model_file:
        raise ValueError("El metadata debe incluir model_file")
    model_path = artifact_dir / model_file
    if not model_path.is_file():
        raise FileNotFoundError(f"No se encuentra el artefacto del modelo en {model_path}")

    model = xgb.XGBClassifier()
    model.load_model(str(model_path))
    return model, metadata


def run_analysis(
    config_path: Path = DEFAULT_CONFIG_PATH,
    data_path: Path | None = None,
    output_path: Path = DEFAULT_OUTPUT,
    thresholds: Sequence[float] = DEFAULT_THRESHOLDS,
    false_negative_cost: float = DEFAULT_FALSE_NEGATIVE_COST,
    false_positive_cost: float = DEFAULT_FALSE_POSITIVE_COST,
) -> dict[str, Any]:
    config = load_config(Path(config_path))
    artifact_dir = Path(config["output"]["model_dir"])
    model, metadata = load_model(artifact_dir)

    feature_names = metadata.get("features")
    if (
        not isinstance(feature_names, list)
        or not feature_names
        or not all(isinstance(name, str) for name in feature_names)
    ):
        raise ValueError("El metadata debe incluir una lista válida de features")

    splits = prepare_data(config, Path(data_path) if data_path is not None else None)
    result = analyze_splits(
        model,
        splits.X_test,
        splits.y_test,
        feature_names,
        thresholds,
        false_negative_cost,
        false_positive_cost,
    )
    result.update(
        {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "model_file": str(artifact_dir / metadata["model_file"]),
            "production_threshold": metadata.get("threshold"),
            "false_negative_cost": float(false_negative_cost),
            "false_positive_cost": float(false_positive_cost),
            "split": (
                "test temporal (segmento más reciente, sin participación en "
                "entrenamiento ni early stopping)"
            ),
            "config_path": str(config_path),
        }
    )

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Mide recall, precisión y coste esperado de distintos umbrales "
            "sobre el segmento de test temporal."
        )
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--data", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--thresholds",
        type=float,
        nargs="+",
        default=list(DEFAULT_THRESHOLDS),
    )
    parser.add_argument("--fn-cost", type=float, default=DEFAULT_FALSE_NEGATIVE_COST)
    parser.add_argument("--fp-cost", type=float, default=DEFAULT_FALSE_POSITIVE_COST)
    args = parser.parse_args()

    result = run_analysis(
        config_path=args.config,
        data_path=args.data,
        output_path=args.output,
        thresholds=args.thresholds,
        false_negative_cost=args.fn_cost,
        false_positive_cost=args.fp_cost,
    )

    print(
        f"Test temporal: {result['n_test']} pedidos | "
        f"positivos: {result['positive_rate']:.1%} | "
        f"coste FN/FP: {result['false_negative_cost']:g}/{result['false_positive_cost']:g}"
    )
    print("Umbral  Recall  Precisión  F1      FN    FP    Coste")
    for row in result["metrics"]:
        print(
            f"{row['threshold']:>6.2f}  {row['recall']:>6.1%}  "
            f"{row['precision']:>9.1%}  {row['f1']:>5.3f}  "
            f"{row['false_negatives']:>4d}  {row['false_positives']:>4d}  "
            f"{row['expected_cost']:>8.1f}"
        )

    recommended = result["recommended"]
    print(
        f"Umbral recomendado por coste esperado: {recommended['threshold']:.2f} "
        f"(recall {recommended['recall']:.1%}, coste {recommended['expected_cost']:.1f})"
    )
    print(f"Informe: {args.output}")


if __name__ == "__main__":
    main()

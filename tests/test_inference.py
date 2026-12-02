import json

import numpy as np
import pandas as pd
import pytest
import xgboost as xgb
from fastapi.testclient import TestClient

from src.api.inference import InferenceService, load_inference_service
from src.api.main import app
from src.api.schemas import FeatureContribution
from src.data.clean import ORDER_LEVEL_FEATURES

SHIPMENT = {
    "order_date": "2026-10-16T10:30:00+00:00",
    "shipping_mode": "Standard Class",
    "customer_segment": "Consumer",
    "market": "Europe",
    "order_region": "Western Europe",
    "order_items": [
        {
            "product_category_id": 12,
            "product_price": 49.99,
            "order_item_quantity": 2,
            "order_item_discount": 5.0,
        },
        {
            "product_category_id": 24,
            "product_price": 19.99,
            "order_item_quantity": 1,
            "order_item_discount": 0.0,
        },
    ],
}


class FixedProbabilityModel:
    def __init__(self) -> None:
        self.features: pd.DataFrame | None = None

    def predict_proba(self, features: pd.DataFrame) -> np.ndarray:
        self.features = features
        return np.array([[0.25, 0.75]])

    def get_booster(self):
        if self.features is None:
            raise RuntimeError("predict_proba debe ejecutarse antes")
        return FixedProbabilityBooster(len(self.features.columns))


class FixedProbabilityBooster:
    def __init__(self, feature_count: int) -> None:
        self.feature_count = feature_count

    def predict(self, features: xgb.DMatrix, pred_contribs: bool) -> np.ndarray:
        assert pred_contribs
        assert features.num_col() == self.feature_count
        contributions = np.zeros((1, self.feature_count + 1))
        contributions[0, 0] = 0.2
        contributions[0, -2] = -0.3
        return contributions


def test_inference_transforms_shipment_and_applies_model_threshold() -> None:
    feature_names = [
        *ORDER_LEVEL_FEATURES,
        "category_12_items",
        "category_24_items",
        "Shipping Mode_Standard Class",
        "Customer Segment_Consumer",
        "Market_Europe",
        "Order Region_Western Europe",
    ]
    model = FixedProbabilityModel()
    service = InferenceService(model, feature_names, threshold=0.7)

    prediction = service.predict(SHIPMENT)

    assert prediction.delay_risk is True
    assert prediction.delay_probability == 0.75
    assert prediction.threshold == 0.7
    assert prediction.feature_contributions is not None
    assert prediction.feature_contributions[0] == FeatureContribution(
        feature="Order Region_Western Europe",
        contribution=-0.3,
    )
    assert prediction.feature_contributions[1] == FeatureContribution(
        feature="order_timestamp",
        contribution=0.2,
    )
    assert model.features is not None
    assert model.features.columns.tolist() == feature_names
    assert model.features.loc[0, "num_items"] == 2
    assert model.features.loc[0, "total_quantity"] == 3
    assert model.features.loc[0, "category_12_items"] == 1
    assert model.features.loc[0, "category_24_items"] == 1


def test_api_predicts_with_native_xgboost_artifact(
    tmp_path,
    monkeypatch,
    postgres_engine,
) -> None:
    feature_names = [
        *ORDER_LEVEL_FEATURES,
        "category_12_items",
        "category_24_items",
        "Shipping Mode_Standard Class",
        "Customer Segment_Consumer",
        "Market_Europe",
        "Order Region_Western Europe",
    ]
    training_features = pd.DataFrame(
        [np.zeros(len(feature_names)), np.ones(len(feature_names))],
        columns=feature_names,
    )
    model = xgb.XGBClassifier(
        n_estimators=2,
        max_depth=1,
        n_jobs=1,
        eval_metric="logloss",
    )
    model.fit(training_features, [0, 1])
    model_path = tmp_path / "delay_risk_xgb.json"
    # Igual que src/ml/model.py: el artefacto nativo se guarda desde el booster,
    # no desde el wrapper de sklearn (incompatible con scikit-learn >= 1.9).
    model.get_booster().save_model(str(model_path))
    (tmp_path / "model_metadata.json").write_text(
        json.dumps(
            {
                "model_file": model_path.name,
                "features": feature_names,
                "threshold": 0.5,
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setenv("MODEL_ARTIFACT_DIR", str(tmp_path))
    monkeypatch.setenv(
        "DATABASE_URL",
        postgres_engine.url.render_as_string(hide_password=False),
    )

    with TestClient(app) as client:
        response = client.post("/predict", json=SHIPMENT)

    assert response.status_code == 200
    prediction = response.json()
    assert 0 <= prediction["delay_probability"] <= 1
    assert prediction["threshold"] == 0.5
    assert prediction["delay_risk"] == (
        prediction["delay_probability"] >= prediction["threshold"]
    )
    assert "no confirmación" in prediction["interpretation"]
    assert len(prediction["feature_contributions"]) == 5
    assert all(
        set(contribution) == {"feature", "contribution"}
        for contribution in prediction["feature_contributions"]
    )


def test_load_inference_service_reports_missing_artifacts(tmp_path) -> None:
    assert load_inference_service(tmp_path) is None


def test_load_inference_service_rejects_invalid_metadata(tmp_path) -> None:
    (tmp_path / "model_metadata.json").write_text("[]", encoding="utf-8")

    with pytest.raises(ValueError, match="objeto JSON"):
        load_inference_service(tmp_path)

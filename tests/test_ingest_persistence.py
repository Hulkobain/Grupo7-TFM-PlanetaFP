import json
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

import src.api.main as api_main
from src.api.main import app
from src.api.schemas import PredictionResponse
from src.db.client import (
    normalize_order_date,
    record_shipment,
    risk_level_from_probability,
)
from tests.db_support import metadata

SHIPMENT = {
    "order_date": "2026-10-16T10:30:00Z",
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

PREDICTION = PredictionResponse(
    delay_risk=True,
    delay_probability=0.72,
    threshold=0.5,
)


class StubInferenceService:
    def __init__(self, prediction: PredictionResponse | None = None) -> None:
        self.prediction = prediction or PREDICTION

    def predict(self, shipment: dict) -> PredictionResponse:
        return self.prediction


def configure_api(monkeypatch, db_engine=None) -> None:
    monkeypatch.setattr(
        api_main,
        "load_inference_service",
        lambda: StubInferenceService(),
    )
    if db_engine is not None:
        monkeypatch.setattr(api_main, "create_db_engine", lambda url: db_engine)
        monkeypatch.setenv(
            "DATABASE_URL",
            db_engine.url.render_as_string(hide_password=False),
        )
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)


@pytest.fixture
def db_engine(postgres_engine):
    metadata.create_all(postgres_engine)
    return postgres_engine


@pytest.fixture
def client(monkeypatch, db_engine) -> TestClient:
    configure_api(monkeypatch, db_engine)
    with TestClient(app) as test_client:
        yield test_client


def shipment_rows(engine):
    with engine.connect() as connection:
        return connection.execute(
            text(
                "SELECT shipment_id, order_date, delay_risk, prediction_threshold, "
                "risk_level, status, source, payload, late_delivery_risk "
                "FROM shipments"
            )
        ).mappings().all()


def item_rows(engine):
    with engine.connect() as connection:
        return connection.execute(
            text(
                "SELECT item_id, shipment_id, product_category_id, "
                "order_item_quantity FROM order_items ORDER BY item_id"
            )
        ).mappings().all()


def test_ingest_persists_shipment_prediction_and_items(client, db_engine) -> None:
    response = client.post("/ingest", json=SHIPMENT)

    assert response.status_code == 200
    shipment_id = response.json()["shipment_id"]
    assert shipment_id is not None
    assert shipment_id.startswith("ENV-")

    rows = shipment_rows(db_engine)
    assert len(rows) == 1
    row = rows[0]
    assert row["shipment_id"] == shipment_id
    assert row["order_date"] == datetime(2026, 10, 16, 10, 30)
    assert bool(row["delay_risk"]) is True
    assert row["prediction_threshold"] == 0.5
    assert row["risk_level"] == "Alto"
    assert row["status"] == "Estimado"
    assert row["source"] == "ingest"
    assert row["late_delivery_risk"] is None

    payload = json.loads(row["payload"])
    assert payload["shipment"]["shipping_mode"] == "Standard Class"
    assert payload["prediction"]["delay_probability"] == 0.72

    items = item_rows(db_engine)
    assert len(items) == 2
    assert all(item["shipment_id"] == shipment_id for item in items)
    assert all(item["item_id"] < 0 for item in items)
    assert sorted(item["product_category_id"] for item in items) == [12, 24]


def test_predict_does_not_persist_anything(client, db_engine) -> None:
    response = client.post("/predict", json=SHIPMENT)

    assert response.status_code == 200
    assert shipment_rows(db_engine) == []
    assert item_rows(db_engine) == []


def test_api_startup_requires_postgresql_database(monkeypatch) -> None:
    configure_api(monkeypatch)

    with pytest.raises(ValueError, match="DATABASE_URL"):
        with TestClient(app):
            pass


def test_ingest_reports_database_failure(monkeypatch, db_engine) -> None:
    configure_api(monkeypatch, db_engine)

    def fail(*args, **kwargs):
        raise SQLAlchemyError("fallo simulado")

    monkeypatch.setattr(api_main, "record_shipment", fail)
    with TestClient(app) as client:
        response = client.post("/ingest", json=SHIPMENT)

    assert response.status_code == 503
    assert response.json()["detail"] == "No se pudo registrar el pedido."
    assert shipment_rows(db_engine) == []


def test_risk_level_buckets_are_independent_from_model_threshold() -> None:
    assert risk_level_from_probability(0.65) == "Alto"
    assert risk_level_from_probability(0.4) == "Medio"
    assert risk_level_from_probability(0.39) == "Bajo"


def test_normalize_order_date_accepts_utc_and_naive_values() -> None:
    assert normalize_order_date("2026-10-16T10:30:00Z") == datetime(2026, 10, 16, 10, 30)
    naive = datetime(2026, 10, 16, 10, 30)
    assert normalize_order_date(naive) == naive


def test_record_shipment_generates_unique_ids_for_repeated_orders(db_engine) -> None:
    prediction = PREDICTION.model_dump(mode="json")
    first = record_shipment(db_engine, SHIPMENT, prediction)
    second = record_shipment(db_engine, SHIPMENT, prediction)

    assert first != second
    items = item_rows(db_engine)
    assert len(items) == 4
    for shipment_id in (first, second):
        own_items = [item for item in items if item["shipment_id"] == shipment_id]
        assert len(own_items) == 2
        assert len({item["item_id"] for item in own_items}) == 2
        assert all(item["item_id"] < 0 for item in own_items)

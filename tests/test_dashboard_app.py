from datetime import date, datetime
import os
from pathlib import Path
from collections.abc import Iterator

import pytest
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError
from streamlit.testing.v1 import AppTest

from src.dashboard import api_client
from src.db.client import create_db_engine
from src.dashboard import storage
from src.dashboard.storage import (
    get_alert_history,
    get_alert_records,
    list_filter_presets,
)

APP_FILE = Path(__file__).resolve().parents[1] / "src" / "dashboard" / "app.py"


@pytest.fixture(autouse=True)
def isolate_dashboard_store(monkeypatch, postgres_engine) -> Iterator[None]:
    monkeypatch.setenv(
        "DATABASE_URL",
        postgres_engine.url.render_as_string(hide_password=False),
    )
    yield
    st.cache_resource.clear()


def test_dashboard_reports_unreachable_store(monkeypatch) -> None:
    def fail_initialize(engine) -> None:
        raise SQLAlchemyError("conexión no disponible")

    monkeypatch.setattr(storage, "initialize_store", fail_initialize)

    app = AppTest.from_file(str(APP_FILE)).run()

    assert not app.exception
    assert any(
        "No se pudo inicializar el almacenamiento" in error.value
        for error in app.error
    )


def _mock_dashboard_api(monkeypatch) -> list[tuple[str, dict[str, object]]]:
    requests: list[tuple[str, dict[str, object]]] = []

    def fake_health(base_url: str) -> api_client.ApiHealth:
        return api_client.ApiHealth(True, "API disponible.")

    def fake_prediction(
        base_url: str,
        payload: dict[str, object],
    ) -> api_client.ApiPrediction:
        requests.append((base_url, payload))
        return api_client.ApiPrediction(
            True,
            "Predicción obtenida correctamente.",
            {
                "delay_risk": True,
                "delay_probability": 0.72,
                "threshold": 0.5,
                "interpretation": (
                    "Aviso preventivo, no confirmación de que el pedido vaya a retrasarse."
                ),
                "feature_contributions": [
                    {"feature": "order_month", "contribution": 0.18}
                ],
            },
        )

    monkeypatch.setattr(api_client, "check_api_health", fake_health)
    monkeypatch.setattr(api_client, "predict_shipment", fake_prediction)
    return requests


def test_prediction_workflow_preserves_edits_and_last_result(monkeypatch) -> None:
    requests = _mock_dashboard_api(monkeypatch)
    monkeypatch.setenv("API_BASE_URL", "http://mock-api:8000")

    app = AppTest.from_file(str(APP_FILE)).run()
    assert not app.exception

    next(widget for widget in app.selectbox if widget.key == "prediction_market").select(
        "Europe"
    )
    next(widget for widget in app.number_input if widget.key == "category_0").set_value(
        42
    )
    next(
        widget for widget in app.slider if widget.key == "prediction_item_count"
    ).set_value(4).run()

    assert sum(widget.key.startswith("category_") for widget in app.number_input) == 4
    assert next(
        widget for widget in app.selectbox if widget.key == "prediction_market"
    ).value == "Europe"
    assert next(
        widget for widget in app.number_input if widget.key == "category_0"
    ).value == 42

    next(widget for widget in app.button if widget.key == "submit_prediction").click().run()

    base_url, payload = requests[0]
    assert base_url == "http://mock-api:8000"
    assert payload["market"] == "Europe"
    assert payload["order_items"][0]["product_category_id"] == 42
    assert len(payload["order_items"]) == 4
    assert app.session_state["dashboard_last_prediction"]["available"]
    assert any("Mes del pedido" in item.value for item in app.markdown)

    next(
        widget for widget in app.selectbox if widget.key == "dashboard_filter_region"
    ).select("Norte").run()
    assert app.session_state["dashboard_last_prediction"]["data"][
        "delay_probability"
    ] == 0.72

    next(widget for widget in app.button if widget.key == "clear_last_prediction").click().run()
    assert "dashboard_last_prediction" not in app.session_state


def test_empty_state_can_reset_dashboard_filters(monkeypatch) -> None:
    _mock_dashboard_api(monkeypatch)
    app = AppTest.from_file(str(APP_FILE)).run()

    next(widget for widget in app.date_input if widget.key == "dashboard_filter_dates").set_value(
        (date(2026, 10, 1), date(2026, 10, 20))
    )
    next(widget for widget in app.selectbox if widget.key == "dashboard_filter_risk").select(
        "Bajo"
    )
    next(
        widget for widget in app.selectbox if widget.key == "dashboard_filter_region"
    ).select("Norte").run()
    assert any(button.key == "empty_state_reset_filters" for button in app.button)

    next(
        button for button in app.button if button.key == "empty_state_reset_filters"
    ).click().run()

    assert app.session_state["dashboard_filter_risk"] == "Todos"
    assert app.session_state["dashboard_filter_region"] == "Todas"
    assert app.session_state["dashboard_filter_dates"] == (
        date(2026, 11, 1),
        date(2026, 11, 30),
    )


def test_search_updates_summary_and_filtered_export(monkeypatch) -> None:
    _mock_dashboard_api(monkeypatch)
    app = AppTest.from_file(str(APP_FILE)).run()

    next(
        widget for widget in app.date_input if widget.key == "dashboard_filter_dates"
    ).set_value((date(2026, 10, 1), date(2026, 11, 30))).run()
    next(widget for widget in app.text_input if widget.key == "dashboard_filter_search").set_value(
        "env-1063"
    ).run()

    assert not app.exception
    assert app.metric[0].value == "1"
    assert app.dataframe[0].value["ID"].tolist() == ["ENV-1063"]
    assert any(
        heading.value == "ENV-1063 · Latam"
        for heading in app.subheader
    )
    assert app.get_by_key("download_filtered_shipments") is not None
    assert app.get_by_key("download_operational_report") is not None


def test_map_uses_selected_dashboard_region(monkeypatch) -> None:
    _mock_dashboard_api(monkeypatch)
    app = AppTest.from_file(str(APP_FILE)).run()

    next(
        widget for widget in app.date_input if widget.key == "dashboard_filter_dates"
    ).set_value((date(2026, 10, 1), date(2026, 10, 31))).run()
    next(
        widget
        for widget in app.selectbox
        if widget.key == "dashboard_filter_region"
    ).select("Latam").run()

    assert not app.exception
    assert any(
        caption.value.startswith("Vista: Latam · 6 pedidos en 1 región.")
        for caption in app.caption
    )


def test_alerts_can_be_assigned_acknowledged_and_resolved(monkeypatch) -> None:
    _mock_dashboard_api(monkeypatch)
    app = AppTest.from_file(str(APP_FILE)).run()

    assert app.get_by_key("acknowledge_alert_ENV-1091") is not None
    assert not any(
        button.key == "acknowledge_alert_ENV-1081" for button in app.button
    )

    next(
        widget
        for widget in app.text_input
        if widget.key == "alert_assignee_ENV-1080"
    ).set_value("Equipo Norte").run()
    next(
        widget
        for widget in app.button
        if widget.key == "assign_alert_ENV-1080"
    ).click().run()

    database_engine = create_db_engine(os.environ["DATABASE_URL"])
    alert = get_alert_records(["ENV-1080"], database_engine)["ENV-1080"]
    assert alert.assignee == "Equipo Norte"
    assert alert.status == "Asignada"

    next(
        widget for widget in app.text_area if widget.key == "alert_note_ENV-1080"
    ).set_value("Contactar al equipo").run()
    next(
        widget for widget in app.button if widget.key == "save_alert_note_ENV-1080"
    ).click().run()
    assert any(
        event.note == "Contactar al equipo"
        for event in get_alert_history("ENV-1080", database_engine)
    )

    next(
        widget
        for widget in app.button
        if widget.key == "acknowledge_alert_ENV-1080"
    ).click().run()

    alert = get_alert_records(["ENV-1080"], database_engine)["ENV-1080"]
    assert alert.status == "En curso"
    assert alert.acknowledged_at is not None
    assert datetime.fromisoformat(alert.acknowledged_at).tzinfo is not None

    next(
        widget for widget in app.button if widget.key == "resolve_alert_ENV-1080"
    ).click().run()
    alert = get_alert_records(["ENV-1080"], database_engine)["ENV-1080"]
    assert alert.status == "Resuelta"
    assert alert.resolved_at is not None

    next(
        widget for widget in app.button if widget.key == "reopen_alert_ENV-1080"
    ).click().run()
    alert = get_alert_records(["ENV-1080"], database_engine)["ENV-1080"]
    assert alert.status == "En curso"
    assert alert.resolved_at is None
    database_engine.dispose()


def test_filter_presets_can_be_saved_and_reapplied(monkeypatch) -> None:
    _mock_dashboard_api(monkeypatch)
    app = AppTest.from_file(str(APP_FILE)).run()
    next(
        widget for widget in app.date_input if widget.key == "dashboard_filter_dates"
    ).set_value((date(2026, 10, 1), date(2026, 10, 31)))
    next(
        widget for widget in app.selectbox if widget.key == "dashboard_filter_risk"
    ).select("Alto")
    next(
        widget for widget in app.selectbox if widget.key == "dashboard_filter_region"
    ).select("Latam").run()

    next(
        widget for widget in app.text_input if widget.key == "new_filter_preset_name"
    ).set_value("Riesgo Latam")
    next(
        widget for widget in app.button if widget.key == "save_filter_preset"
    ).click().run()

    database_engine = create_db_engine(os.environ["DATABASE_URL"])
    presets = list_filter_presets(database_engine)
    assert len(presets) == 1
    assert presets[0].filters["risk"] == "Alto"
    assert presets[0].filters["region"] == "Latam"
    database_engine.dispose()

    next(
        widget for widget in app.selectbox if widget.key == "dashboard_filter_risk"
    ).select("Todos").run()
    next(
        widget for widget in app.button if widget.key == "apply_filter_preset"
    ).click().run()
    assert app.session_state["dashboard_filter_risk"] == "Alto"
    assert app.session_state["dashboard_filter_region"] == "Latam"

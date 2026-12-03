from datetime import date

import pytest
from sqlalchemy import create_engine

from src.dashboard.filters import DEMO_SHIPMENTS
from src.dashboard.storage import (
    add_alert_note,
    delete_filter_preset,
    get_alert_history,
    get_alert_records,
    initialize_store,
    list_filter_presets,
    save_filter_preset,
    sync_alerts,
    transition_alert,
    update_alert_assignee,
)


@pytest.fixture
def store_engine(postgres_engine):
    initialize_store(postgres_engine)
    return postgres_engine


def _shipment(shipment_id: str = "ENV-1080"):
    return next(
        shipment
        for shipment in DEMO_SHIPMENTS
        if shipment["shipment_id"] == shipment_id
    )


def _filters() -> dict[str, str]:
    return {
        "start_date": date(2026, 10, 1).isoformat(),
        "end_date": date(2026, 10, 31).isoformat(),
        "risk": "Alto",
        "region": "Norte",
        "search": "ENV-10",
    }


def test_alert_lifecycle_and_audit_history_persist_across_store_reopens(
    store_engine,
) -> None:
    database_url = store_engine.url
    shipment = _shipment()
    sync_alerts([shipment], 0.6, store_engine)

    update_alert_assignee("ENV-1080", "Equipo Norte", store_engine)
    add_alert_note("ENV-1080", "Revisar el pedido hoy", store_engine)
    transition_alert("ENV-1080", "acknowledge", "", store_engine)
    transition_alert("ENV-1080", "resolve", "Seguimiento completado", store_engine)
    transition_alert("ENV-1080", "reopen", "Se requiere nueva revisión", store_engine)

    record = get_alert_records(["ENV-1080"], store_engine)["ENV-1080"]
    history = get_alert_history("ENV-1080", store_engine)
    assert record.status == "En curso"
    assert record.assignee == "Equipo Norte"
    assert record.acknowledged_at is not None
    assert record.resolved_at is None
    assert [event.action for event in history[:3]] == [
        "Alerta reabierta",
        "Alerta resuelta",
        "Alerta reconocida",
    ]
    assert any(event.note == "Revisar el pedido hoy" for event in history)

    transition_alert("ENV-1080", "resolve", "", store_engine)
    store_engine.dispose()
    reopened_engine = create_engine(database_url)
    initialize_store(reopened_engine)
    sync_alerts([shipment], 0.6, reopened_engine)
    persisted_record = get_alert_records(["ENV-1080"], reopened_engine)["ENV-1080"]
    assert persisted_record.status == "Resuelta"
    assert persisted_record.assignee == "Equipo Norte"
    assert get_alert_records(["ENV-1081"], reopened_engine) == {}
    reopened_engine.dispose()


def test_alert_store_rejects_invalid_transitions_and_thresholds(store_engine) -> None:
    with pytest.raises(ValueError, match="umbral"):
        sync_alerts(DEMO_SHIPMENTS, 1.1, store_engine)
    with pytest.raises(KeyError, match="No existe la alerta"):
        transition_alert("ENV-missing", "acknowledge", "", store_engine)


def test_saved_filter_presets_round_trip_update_and_delete(store_engine) -> None:
    filters = _filters()

    save_filter_preset("Alertas norte", filters, store_engine)
    saved = list_filter_presets(store_engine)
    assert len(saved) == 1
    assert saved[0].name == "Alertas norte"
    assert saved[0].filters == filters

    updated_filters = {**filters, "risk": "Medio"}
    save_filter_preset("Alertas norte", updated_filters, store_engine)
    assert list_filter_presets(store_engine)[0].filters == updated_filters

    delete_filter_preset("Alertas norte", store_engine)
    assert list_filter_presets(store_engine) == []


def test_saved_filter_presets_reject_invalid_dates_and_names(store_engine) -> None:
    filters = {
        "start_date": "2026-11-30",
        "end_date": "2026-11-01",
        "risk": "Alto",
        "region": "Norte",
        "search": "",
    }

    with pytest.raises(ValueError, match="fecha inicial"):
        save_filter_preset("Vista inválida", filters, store_engine)
    with pytest.raises(ValueError, match="nombre"):
        save_filter_preset(" ", filters, store_engine)


def test_postgresql_store_initialization_is_idempotent(store_engine) -> None:
    initialize_store(store_engine)
    initialize_store(store_engine)

    sync_alerts([_shipment()], 0.6, store_engine)
    record = get_alert_records(["ENV-1080"], store_engine)["ENV-1080"]
    assert record.shipment_id == "ENV-1080"

from datetime import date

import pytest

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


def test_alert_lifecycle_and_audit_history_persist_across_store_reopens(
    tmp_path,
) -> None:
    database_path = tmp_path / "dashboard.sqlite3"
    shipment = next(
        shipment
        for shipment in DEMO_SHIPMENTS
        if shipment["shipment_id"] == "ENV-1080"
    )
    initialize_store(database_path)
    sync_alerts([shipment], 0.6, database_path)

    update_alert_assignee("ENV-1080", "Equipo Norte", database_path)
    add_alert_note("ENV-1080", "Revisar el pedido hoy", database_path)
    transition_alert("ENV-1080", "acknowledge", "", database_path)
    transition_alert("ENV-1080", "resolve", "Seguimiento completado", database_path)
    transition_alert("ENV-1080", "reopen", "Se requiere nueva revisión", database_path)

    record = get_alert_records(["ENV-1080"], database_path)["ENV-1080"]
    history = get_alert_history("ENV-1080", database_path)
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

    transition_alert("ENV-1080", "resolve", "", database_path)
    initialize_store(database_path)
    sync_alerts([shipment], 0.6, database_path)
    persisted_record = get_alert_records(["ENV-1080"], database_path)["ENV-1080"]
    assert persisted_record.status == "Resuelta"
    assert persisted_record.assignee == "Equipo Norte"
    assert get_alert_records(["ENV-1081"], database_path) == {}


def test_alert_store_rejects_invalid_transitions_and_thresholds(tmp_path) -> None:
    database_path = tmp_path / "dashboard.sqlite3"
    initialize_store(database_path)

    with pytest.raises(ValueError, match="umbral"):
        sync_alerts(DEMO_SHIPMENTS, 1.1, database_path)
    with pytest.raises(KeyError, match="No existe la alerta"):
        transition_alert("ENV-missing", "acknowledge", "", database_path)


def test_saved_filter_presets_round_trip_update_and_delete(tmp_path) -> None:
    database_path = tmp_path / "dashboard.sqlite3"
    initialize_store(database_path)
    filters = {
        "start_date": date(2026, 10, 1).isoformat(),
        "end_date": date(2026, 10, 31).isoformat(),
        "risk": "Alto",
        "region": "Norte",
        "search": "ENV-10",
    }

    save_filter_preset("Alertas norte", filters, database_path)
    saved = list_filter_presets(database_path)
    assert len(saved) == 1
    assert saved[0].name == "Alertas norte"
    assert saved[0].filters == filters

    updated_filters = {**filters, "risk": "Medio"}
    save_filter_preset("Alertas norte", updated_filters, database_path)
    assert list_filter_presets(database_path)[0].filters == updated_filters

    delete_filter_preset("Alertas norte", database_path)
    assert list_filter_presets(database_path) == []


def test_saved_filter_presets_reject_invalid_dates_and_names(tmp_path) -> None:
    database_path = tmp_path / "dashboard.sqlite3"
    initialize_store(database_path)
    filters = {
        "start_date": "2026-11-30",
        "end_date": "2026-11-01",
        "risk": "Alto",
        "region": "Norte",
        "search": "",
    }

    with pytest.raises(ValueError, match="fecha inicial"):
        save_filter_preset("Vista inválida", filters, database_path)
    with pytest.raises(ValueError, match="nombre"):
        save_filter_preset(" ", filters, database_path)

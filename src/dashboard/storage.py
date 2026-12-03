from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Literal

from sqlalchemy import (
    CheckConstraint,
    Column,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    insert,
    select,
    update,
)
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.engine import Connection, Engine
from src.dashboard.filters import DemoShipment

AlertStatus = Literal["Pendiente", "Asignada", "En curso", "Resuelta"]
FILTER_KEYS = {"start_date", "end_date", "risk", "region", "search"}
RISK_FILTERS = {"Todos", "Alto", "Medio", "Bajo"}
metadata = MetaData()

operational_alerts = Table(
    "operational_alerts",
    metadata,
    Column("shipment_id", String(50), primary_key=True),
    Column("region", String(100), nullable=False),
    Column("probability", Float, nullable=False),
    Column("status", String(20), nullable=False),
    Column("assignee", String(100), nullable=False, default=""),
    Column("created_at", String(40), nullable=False),
    Column("updated_at", String(40), nullable=False),
    Column("acknowledged_at", String(40)),
    Column("resolved_at", String(40)),
    CheckConstraint(
        "probability >= 0 AND probability <= 1",
        name="ck_alert_probability",
    ),
    CheckConstraint(
        "status IN ('Pendiente', 'Asignada', 'En curso', 'Resuelta')",
        name="ck_alert_status",
    ),
)
Index("idx_operational_alerts_status", operational_alerts.c.status)

alert_events = Table(
    "alert_events",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "shipment_id",
        String(50),
        ForeignKey("operational_alerts.shipment_id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("action", String(100), nullable=False),
    Column("actor", String(100), nullable=False),
    Column("note", Text, nullable=False, default=""),
    Column("created_at", String(40), nullable=False),
)
Index("idx_alert_events_by_shipment", alert_events.c.shipment_id, alert_events.c.id)

filter_presets = Table(
    "filter_presets",
    metadata,
    Column("name", String(50), primary_key=True),
    Column("filters_json", Text, nullable=False),
    Column("created_at", String(40), nullable=False),
    Column("updated_at", String(40), nullable=False),
)


@dataclass(frozen=True)
class AlertRecord:
    shipment_id: str
    region: str
    probability: float
    status: AlertStatus
    assignee: str
    created_at: str
    updated_at: str
    acknowledged_at: str | None
    resolved_at: str | None


@dataclass(frozen=True)
class AlertEvent:
    action: str
    actor: str
    note: str
    created_at: str


@dataclass(frozen=True)
class FilterPreset:
    name: str
    filters: dict[str, str]
    updated_at: str


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _require_postgresql(engine: Engine) -> None:
    if engine.dialect.name != "postgresql":
        raise ValueError("El almacenamiento del dashboard requiere PostgreSQL.")


def initialize_store(engine: Engine) -> None:
    _require_postgresql(engine)
    metadata.create_all(engine)


def sync_alerts(
    shipments: Sequence[DemoShipment],
    threshold: float,
    engine: Engine,
) -> None:
    _require_postgresql(engine)
    if not 0 <= threshold <= 1:
        raise ValueError("El umbral debe estar entre 0 y 1")
    timestamp = _timestamp()
    with engine.begin() as connection:
        for shipment in shipments:
            probability = float(shipment["probability"])
            if probability < threshold:
                continue
            values = {
                "shipment_id": shipment["shipment_id"],
                "region": shipment["region"],
                "probability": probability,
                "status": "Pendiente",
                "assignee": "",
                "created_at": timestamp,
                "updated_at": timestamp,
            }
            statement = postgresql_insert(operational_alerts).values(**values)
            statement = statement.on_conflict_do_update(
                index_elements=[operational_alerts.c.shipment_id],
                set_={
                    "region": statement.excluded.region,
                    "probability": statement.excluded.probability,
                },
            )
            connection.execute(statement)


def get_alert_records(
    shipment_ids: Sequence[str],
    engine: Engine,
) -> dict[str, AlertRecord]:
    if not shipment_ids:
        return {}
    with engine.connect() as connection:
        rows = connection.execute(
            select(operational_alerts).where(
                operational_alerts.c.shipment_id.in_(shipment_ids)
            )
        ).mappings()
        return {
            row["shipment_id"]: AlertRecord(
                shipment_id=row["shipment_id"],
                region=row["region"],
                probability=float(row["probability"]),
                status=row["status"],
                assignee=row["assignee"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                acknowledged_at=row["acknowledged_at"],
                resolved_at=row["resolved_at"],
            )
            for row in rows
        }


def get_alert_history(
    shipment_id: str,
    engine: Engine,
    limit: int = 20,
) -> list[AlertEvent]:
    if limit < 1:
        raise ValueError("El límite del historial debe ser al menos 1")
    with engine.connect() as connection:
        rows = connection.execute(
            select(
                alert_events.c.action,
                alert_events.c.actor,
                alert_events.c.note,
                alert_events.c.created_at,
            )
            .where(alert_events.c.shipment_id == shipment_id)
            .order_by(alert_events.c.id.desc())
            .limit(limit)
        ).mappings()
        return [
            AlertEvent(
                action=row["action"],
                actor=row["actor"],
                note=row["note"],
                created_at=row["created_at"],
            )
            for row in rows
        ]


def _record_event(
    connection: Connection,
    shipment_id: str,
    action: str,
    actor: str,
    note: str,
    timestamp: str,
) -> None:
    connection.execute(
        insert(alert_events).values(
            shipment_id=shipment_id,
            action=action,
            actor=actor,
            note=note,
            created_at=timestamp,
        )
    )


def update_alert_assignee(
    shipment_id: str,
    assignee: str,
    engine: Engine,
) -> None:
    assignee = assignee.strip()
    if not assignee or len(assignee) > 100:
        raise ValueError("El responsable debe tener entre 1 y 100 caracteres")
    timestamp = _timestamp()
    with engine.begin() as connection:
        row = connection.execute(
            select(operational_alerts.c.status).where(
                operational_alerts.c.shipment_id == shipment_id
            )
        ).first()
        if row is None:
            raise KeyError(f"No existe la alerta {shipment_id}")
        status = "Asignada" if row.status == "Pendiente" else row.status
        connection.execute(
            update(operational_alerts)
            .where(operational_alerts.c.shipment_id == shipment_id)
            .values(assignee=assignee, status=status, updated_at=timestamp)
        )
        _record_event(
            connection,
            shipment_id,
            "Responsable actualizado",
            "Operador",
            f"Responsable: {assignee}",
            timestamp,
        )


def add_alert_note(
    shipment_id: str,
    note: str,
    engine: Engine,
) -> None:
    note = note.strip()
    if not note or len(note) > 1000:
        raise ValueError("La nota debe tener entre 1 y 1000 caracteres")
    timestamp = _timestamp()
    with engine.begin() as connection:
        result = connection.execute(
            update(operational_alerts)
            .where(operational_alerts.c.shipment_id == shipment_id)
            .values(updated_at=timestamp)
        )
        if result.rowcount == 0:
            raise KeyError(f"No existe la alerta {shipment_id}")
        _record_event(
            connection,
            shipment_id,
            "Nota añadida",
            "Operador",
            note,
            timestamp,
        )


def transition_alert(
    shipment_id: str,
    action: Literal["acknowledge", "resolve", "reopen"],
    note: str,
    engine: Engine,
) -> None:
    note = note.strip()
    if len(note) > 1000:
        raise ValueError("La nota no puede superar los 1000 caracteres")
    timestamp = _timestamp()
    with engine.begin() as connection:
        row = connection.execute(
            select(
                operational_alerts.c.status,
                operational_alerts.c.assignee,
                operational_alerts.c.acknowledged_at,
            ).where(operational_alerts.c.shipment_id == shipment_id)
        ).first()
        if row is None:
            raise KeyError(f"No existe la alerta {shipment_id}")

        status = row.status
        acknowledged_at = row.acknowledged_at
        if action == "acknowledge":
            if status == "Resuelta":
                raise ValueError("Reabre la alerta antes de reconocerla")
            new_status: AlertStatus = "En curso"
            acknowledged_at = acknowledged_at or timestamp
            resolved_at = None
            event_action = "Alerta reconocida"
        elif action == "resolve":
            if status == "Resuelta":
                raise ValueError("La alerta ya está resuelta")
            new_status = "Resuelta"
            resolved_at = timestamp
            event_action = "Alerta resuelta"
        elif action == "reopen":
            if status != "Resuelta":
                raise ValueError("Solo se puede reabrir una alerta resuelta")
            new_status = "En curso" if acknowledged_at else (
                "Asignada" if row.assignee else "Pendiente"
            )
            resolved_at = None
            event_action = "Alerta reabierta"
        else:
            raise ValueError(f"Acción de alerta no admitida: {action}")

        connection.execute(
            update(operational_alerts)
            .where(operational_alerts.c.shipment_id == shipment_id)
            .values(
                status=new_status,
                updated_at=timestamp,
                acknowledged_at=acknowledged_at,
                resolved_at=resolved_at,
            )
        )
        _record_event(
            connection,
            shipment_id,
            event_action,
            "Operador",
            note,
            timestamp,
        )


def _validate_filter_payload(filters: Mapping[str, str]) -> dict[str, str]:
    if set(filters) != FILTER_KEYS:
        raise ValueError("La vista guardada no contiene todos los filtros requeridos")
    if not all(isinstance(value, str) for value in filters.values()):
        raise ValueError("Los filtros guardados deben ser texto")
    payload = {key: filters[key].strip() for key in FILTER_KEYS}
    try:
        start_date = date.fromisoformat(payload["start_date"])
        end_date = date.fromisoformat(payload["end_date"])
    except ValueError as exc:
        raise ValueError("Las fechas de la vista guardada no son válidas") from exc
    if start_date > end_date:
        raise ValueError("La fecha inicial de la vista supera la fecha final")
    if payload["risk"] not in RISK_FILTERS:
        raise ValueError("El filtro de riesgo guardado no es válido")
    if not payload["region"] or len(payload["region"]) > 100:
        raise ValueError("El filtro de región guardado no es válido")
    if len(payload["search"]) > 200:
        raise ValueError("La búsqueda guardada supera el límite de 200 caracteres")
    return payload


def save_filter_preset(
    name: str,
    filters: Mapping[str, str],
    engine: Engine,
) -> None:
    name = name.strip()
    if not name or len(name) > 50:
        raise ValueError("El nombre debe tener entre 1 y 50 caracteres")
    payload = _validate_filter_payload(filters)
    timestamp = _timestamp()
    with engine.begin() as connection:
        existing = connection.execute(
            select(filter_presets.c.name, filter_presets.c.created_at).where(
                filter_presets.c.name == name
            )
        ).first()
        values = {
            "filters_json": json.dumps(payload, ensure_ascii=False, sort_keys=True),
            "updated_at": timestamp,
        }
        if existing:
            connection.execute(
                update(filter_presets)
                .where(filter_presets.c.name == name)
                .values(**values)
            )
        else:
            connection.execute(
                insert(filter_presets).values(
                    name=name,
                    created_at=timestamp,
                    **values,
                )
            )


def list_filter_presets(engine: Engine) -> list[FilterPreset]:
    with engine.connect() as connection:
        rows = connection.execute(
            select(
                filter_presets.c.name,
                filter_presets.c.filters_json,
                filter_presets.c.updated_at,
            ).order_by(filter_presets.c.name)
        ).mappings()
        presets = []
        for row in rows:
            filters = json.loads(row["filters_json"])
            if not isinstance(filters, dict) or not all(
                isinstance(key, str) and isinstance(value, str)
                for key, value in filters.items()
            ):
                raise ValueError(
                    f"La vista guardada {row['name']} tiene un formato no válido"
                )
            presets.append(
                FilterPreset(
                    name=row["name"],
                    filters=_validate_filter_payload(filters),
                    updated_at=row["updated_at"],
                )
            )
        return presets


def delete_filter_preset(name: str, engine: Engine) -> None:
    with engine.begin() as connection:
        result = connection.execute(
            filter_presets.delete().where(filter_presets.c.name == name)
        )
        if result.rowcount == 0:
            raise KeyError(f"No existe la vista guardada {name}")

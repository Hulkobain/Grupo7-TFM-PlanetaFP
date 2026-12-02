from __future__ import annotations

import json
import sqlite3
from collections.abc import Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from src.dashboard.filters import DemoShipment

AlertStatus = Literal["Pendiente", "Asignada", "En curso", "Resuelta"]
FILTER_KEYS = {"start_date", "end_date", "risk", "region", "search"}
RISK_FILTERS = {"Todos", "Alto", "Medio", "Bajo"}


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


def _connect(database_path: Path) -> sqlite3.Connection:
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path, timeout=10)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def initialize_store(database_path: Path) -> None:
    with closing(_connect(database_path)) as connection, connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS operational_alerts (
                shipment_id TEXT PRIMARY KEY,
                region TEXT NOT NULL,
                probability REAL NOT NULL CHECK(probability >= 0 AND probability <= 1),
                status TEXT NOT NULL CHECK(
                    status IN ('Pendiente', 'Asignada', 'En curso', 'Resuelta')
                ),
                assignee TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                acknowledged_at TEXT,
                resolved_at TEXT
            );
            CREATE TABLE IF NOT EXISTS alert_events (
                id INTEGER PRIMARY KEY,
                shipment_id TEXT NOT NULL REFERENCES operational_alerts(shipment_id)
                    ON DELETE CASCADE,
                action TEXT NOT NULL,
                actor TEXT NOT NULL,
                note TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS alert_events_by_shipment
                ON alert_events(shipment_id, id DESC);
            CREATE TABLE IF NOT EXISTS filter_presets (
                name TEXT PRIMARY KEY,
                filters_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )


def sync_alerts(
    shipments: Sequence[DemoShipment],
    threshold: float,
    database_path: Path,
) -> None:
    if not 0 <= threshold <= 1:
        raise ValueError("El umbral debe estar entre 0 y 1")
    timestamp = _timestamp()
    with closing(_connect(database_path)) as connection, connection:
        for shipment in shipments:
            if shipment["probability"] < threshold:
                continue
            connection.execute(
                """
                INSERT INTO operational_alerts (
                    shipment_id, region, probability, status, created_at, updated_at
                ) VALUES (?, ?, ?, 'Pendiente', ?, ?)
                ON CONFLICT(shipment_id) DO UPDATE SET
                    region = excluded.region,
                    probability = excluded.probability
                """,
                (
                    shipment["shipment_id"],
                    shipment["region"],
                    shipment["probability"],
                    timestamp,
                    timestamp,
                ),
            )


def get_alert_records(
    shipment_ids: Sequence[str],
    database_path: Path,
) -> dict[str, AlertRecord]:
    if not shipment_ids:
        return {}
    placeholders = ", ".join("?" for _ in shipment_ids)
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            f"""
            SELECT shipment_id, region, probability, status, assignee, created_at,
                   updated_at, acknowledged_at, resolved_at
            FROM operational_alerts
            WHERE shipment_id IN ({placeholders})
            """,
            tuple(shipment_ids),
        ).fetchall()
    return {
        row["shipment_id"]: AlertRecord(
            shipment_id=row["shipment_id"],
            region=row["region"],
            probability=row["probability"],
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
    database_path: Path,
    limit: int = 20,
) -> list[AlertEvent]:
    if limit < 1:
        raise ValueError("El límite del historial debe ser al menos 1")
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            """
            SELECT action, actor, note, created_at
            FROM alert_events
            WHERE shipment_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (shipment_id, limit),
        ).fetchall()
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
    connection: sqlite3.Connection,
    shipment_id: str,
    action: str,
    actor: str,
    note: str,
    timestamp: str,
) -> None:
    connection.execute(
        """
        INSERT INTO alert_events (shipment_id, action, actor, note, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (shipment_id, action, actor, note, timestamp),
    )


def update_alert_assignee(
    shipment_id: str,
    assignee: str,
    database_path: Path,
) -> None:
    assignee = assignee.strip()
    if not assignee or len(assignee) > 100:
        raise ValueError("El responsable debe tener entre 1 y 100 caracteres")
    timestamp = _timestamp()
    with closing(_connect(database_path)) as connection, connection:
        row = connection.execute(
            "SELECT status FROM operational_alerts WHERE shipment_id = ?",
            (shipment_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"No existe la alerta {shipment_id}")
        status = "Asignada" if row["status"] == "Pendiente" else row["status"]
        connection.execute(
            """
            UPDATE operational_alerts
            SET assignee = ?, status = ?, updated_at = ?
            WHERE shipment_id = ?
            """,
            (assignee, status, timestamp, shipment_id),
        )
        _record_event(
            connection,
            shipment_id,
            "Responsable actualizado",
            "Operador local",
            f"Responsable: {assignee}",
            timestamp,
        )


def add_alert_note(
    shipment_id: str,
    note: str,
    database_path: Path,
) -> None:
    note = note.strip()
    if not note or len(note) > 1000:
        raise ValueError("La nota debe tener entre 1 y 1000 caracteres")
    timestamp = _timestamp()
    with closing(_connect(database_path)) as connection, connection:
        cursor = connection.execute(
            """
            UPDATE operational_alerts
            SET updated_at = ?
            WHERE shipment_id = ?
            """,
            (timestamp, shipment_id),
        )
        if cursor.rowcount == 0:
            raise KeyError(f"No existe la alerta {shipment_id}")
        _record_event(
            connection,
            shipment_id,
            "Nota añadida",
            "Operador local",
            note,
            timestamp,
        )


def transition_alert(
    shipment_id: str,
    action: Literal["acknowledge", "resolve", "reopen"],
    note: str,
    database_path: Path,
) -> None:
    note = note.strip()
    if len(note) > 1000:
        raise ValueError("La nota no puede superar los 1000 caracteres")
    timestamp = _timestamp()
    with closing(_connect(database_path)) as connection, connection:
        row = connection.execute(
            """
            SELECT status, assignee, acknowledged_at
            FROM operational_alerts
            WHERE shipment_id = ?
            """,
            (shipment_id,),
        ).fetchone()
        if row is None:
            raise KeyError(f"No existe la alerta {shipment_id}")

        status = row["status"]
        acknowledged_at = row["acknowledged_at"]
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
                "Asignada" if row["assignee"] else "Pendiente"
            )
            resolved_at = None
            event_action = "Alerta reabierta"
        else:
            raise ValueError(f"Acción de alerta no admitida: {action}")

        connection.execute(
            """
            UPDATE operational_alerts
            SET status = ?, updated_at = ?, acknowledged_at = ?, resolved_at = ?
            WHERE shipment_id = ?
            """,
            (new_status, timestamp, acknowledged_at, resolved_at, shipment_id),
        )
        _record_event(
            connection,
            shipment_id,
            event_action,
            "Operador local",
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
    database_path: Path,
) -> None:
    name = name.strip()
    if not name or len(name) > 50:
        raise ValueError("El nombre debe tener entre 1 y 50 caracteres")
    payload = _validate_filter_payload(filters)
    timestamp = _timestamp()
    with closing(_connect(database_path)) as connection, connection:
        connection.execute(
            """
            INSERT INTO filter_presets (name, filters_json, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(name) DO UPDATE SET
                filters_json = excluded.filters_json,
                updated_at = excluded.updated_at
            """,
            (
                name,
                json.dumps(payload, ensure_ascii=False, sort_keys=True),
                timestamp,
                timestamp,
            ),
        )


def list_filter_presets(database_path: Path) -> list[FilterPreset]:
    with closing(_connect(database_path)) as connection:
        rows = connection.execute(
            "SELECT name, filters_json, updated_at FROM filter_presets ORDER BY name"
        ).fetchall()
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


def delete_filter_preset(name: str, database_path: Path) -> None:
    with closing(_connect(database_path)) as connection, connection:
        cursor = connection.execute(
            "DELETE FROM filter_presets WHERE name = ?",
            (name,),
        )
        if cursor.rowcount == 0:
            raise KeyError(f"No existe la vista guardada {name}")

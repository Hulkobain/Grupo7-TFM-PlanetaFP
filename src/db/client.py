"""Acceso compartido a la base de datos de pedidos.

El dashboard solo lee; la API escribe en ``/ingest``. Las consultas son SQL
genérico (SQLAlchemy Core) para poder probarlas con SQLite en memoria.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError

HIGH_RISK_CUTOFF = 0.65
MEDIUM_RISK_CUTOFF = 0.4

SHIPMENTS_QUERY = text(
    """
    SELECT shipment_id, order_date, order_region, risk_level,
           delay_probability, status
    FROM shipments
    WHERE order_date >= :start
      AND order_date < :end
      AND (:risk = 'Todos' OR risk_level = :risk)
      AND (:region = 'Todas' OR order_region = :region)
    ORDER BY order_date DESC, shipment_id
    """
)
REGIONS_QUERY = text("SELECT DISTINCT order_region FROM shipments ORDER BY order_region")
COORDINATES_QUERY = text("SELECT order_region, latitude, longitude FROM regions")
SUMMARY_QUERY = text(
    "SELECT COUNT(*), MIN(order_date), MAX(order_date) FROM shipments"
)
INSERT_SHIPMENT_QUERY = text(
    """
    INSERT INTO shipments (
        shipment_id, order_date, shipping_mode, customer_segment, market,
        order_region, delay_probability, delay_risk, prediction_threshold,
        risk_level, status, source, payload
    ) VALUES (
        :shipment_id, :order_date, :shipping_mode, :customer_segment, :market,
        :order_region, :delay_probability, :delay_risk, :threshold,
        :risk_level, :status, :source, :payload
    )
    """
)
INSERT_ITEM_QUERY = text(
    """
    INSERT INTO order_items (
        item_id, shipment_id, product_category_id, product_price,
        order_item_quantity, order_item_discount
    ) VALUES (
        :item_id, :shipment_id, :product_category_id, :product_price,
        :order_item_quantity, :order_item_discount
    )
    """
)


@dataclass(frozen=True)
class DatabaseInfo:
    available: bool
    detail: str
    shipments: int = 0
    start_date: date | None = None
    end_date: date | None = None


def create_db_engine(database_url: str) -> Engine:
    """Crea el engine a partir de una URL SQLAlchemy (psycopg en Compose)."""
    if not database_url.strip():
        raise ValueError("DATABASE_URL no está configurada.")
    return create_engine(database_url, pool_pre_ping=True)


def as_date(value: object) -> date | None:
    """Normaliza fechas devueltas por PostgreSQL o SQLite."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value[:10])
    return None


def risk_level_from_probability(probability: float) -> str:
    """Cubos visuales del dashboard, distintos del umbral del modelo (0,5)."""
    if probability >= HIGH_RISK_CUTOFF:
        return "Alto"
    if probability >= MEDIUM_RISK_CUTOFF:
        return "Medio"
    return "Bajo"


def inspect_database(engine: Engine) -> DatabaseInfo:
    """Comprueba la conexión y devuelve el número y rango de pedidos."""
    try:
        with engine.connect() as connection:
            row = connection.execute(SUMMARY_QUERY).one()
    except SQLAlchemyError:
        # No exponemos la URL (puede contener credenciales) ni errores técnicos.
        return DatabaseInfo(False, "No se pudieron cargar los pedidos.")

    count = int(row[0])
    if count == 0:
        return DatabaseInfo(True, "No hay pedidos registrados.", 0, None, None)
    return DatabaseInfo(
        True,
        f"{count} pedidos cargados.",
        count,
        as_date(row[1]),
        as_date(row[2]),
    )


def fetch_shipments(
    engine: Engine,
    start_date: date,
    end_date: date,
    risk: str = "Todos",
    region: str = "Todas",
) -> list[dict[str, Any]]:
    """Devuelve pedidos filtrados; ``end_date`` se incluye completo."""
    params = {
        "start": datetime.combine(start_date, time.min),
        "end": datetime.combine(end_date + timedelta(days=1), time.min),
        "risk": risk,
        "region": region,
    }
    with engine.connect() as connection:
        rows = connection.execute(SHIPMENTS_QUERY, params).mappings().all()
    return [
        {
            "shipment_id": str(row["shipment_id"]),
            "order_date": as_date(row["order_date"]) or start_date,
            "region": str(row["order_region"]),
            "risk": str(row["risk_level"]),
            "probability": float(row["delay_probability"]),
            "status": str(row["status"]),
        }
        for row in rows
    ]


def fetch_regions(engine: Engine) -> list[str]:
    with engine.connect() as connection:
        rows = connection.execute(REGIONS_QUERY).scalars().all()
    return [str(region) for region in rows]


def fetch_region_coordinates(engine: Engine) -> dict[str, tuple[float, float]]:
    with engine.connect() as connection:
        rows = connection.execute(COORDINATES_QUERY).mappings().all()
    return {
        str(row["order_region"]): (
            float(row["latitude"]),
            float(row["longitude"]),
        )
        for row in rows
    }


def normalize_order_date(value: Any) -> datetime:
    """Convierte fechas ISO (con o sin Z) a naive UTC para TIMESTAMP."""
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(
        str(value).replace("Z", "+00:00")
    )
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc).replace(tzinfo=None)
    return parsed


def item_id_for(shipment_id: str, index: int) -> int:
    """ID numérico estable para las líneas de un pedido registrado por la API."""
    digest = hashlib.sha256(f"{shipment_id}:{index}".encode("utf-8")).digest()
    return -int.from_bytes(digest[:6], "big")


def record_shipment(
    engine: Engine,
    shipment: Mapping[str, Any],
    prediction: Mapping[str, Any],
) -> str:
    """Guarda un pedido validado y su predicción; devuelve su identificador."""
    shipment_id = f"ENV-{uuid.uuid4().hex[:10].upper()}"
    probability = float(prediction["delay_probability"])
    params: dict[str, Any] = {
        "shipment_id": shipment_id,
        "order_date": normalize_order_date(shipment["order_date"]),
        "shipping_mode": shipment["shipping_mode"],
        "customer_segment": shipment["customer_segment"],
        "market": shipment["market"],
        "order_region": shipment["order_region"],
        "delay_probability": probability,
        "delay_risk": bool(prediction["delay_risk"]),
        "threshold": float(prediction["threshold"]),
        "risk_level": risk_level_from_probability(probability),
        "status": "Estimado",
        "source": "ingest",
        "payload": json.dumps(
            {"shipment": dict(shipment), "prediction": dict(prediction)},
            ensure_ascii=False,
        ),
    }
    shipment_items = [dict(item) for item in shipment["order_items"]]
    with engine.begin() as connection:
        connection.execute(INSERT_SHIPMENT_QUERY, params)
        for index, item in enumerate(shipment_items):
            connection.execute(
                INSERT_ITEM_QUERY,
                {
                    "item_id": item_id_for(shipment_id, index),
                    "shipment_id": shipment_id,
                    "product_category_id": item["product_category_id"],
                    "product_price": item["product_price"],
                    "order_item_quantity": item["order_item_quantity"],
                    "order_item_discount": item["order_item_discount"],
                },
            )
    return shipment_id

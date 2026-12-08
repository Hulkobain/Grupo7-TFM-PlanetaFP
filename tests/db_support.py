"""Esquema de prueba para las tablas operativas de PostgreSQL."""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    BigInteger,
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    Numeric,
    String,
    Table,
    Text,
)

metadata = MetaData()

shipments = Table(
    "shipments",
    metadata,
    Column("shipment_id", String(50), primary_key=True),
    Column("order_date", DateTime, nullable=False),
    Column("shipping_mode", String(50), nullable=False),
    Column("customer_segment", String(50), nullable=False),
    Column("market", String(50), nullable=False),
    Column("order_region", String(100), nullable=False),
    Column("late_delivery_risk", Boolean, nullable=True),
    Column("delay_probability", Float, nullable=False),
    Column("delay_risk", Boolean, nullable=True),
    Column("prediction_threshold", Float, nullable=True),
    Column("risk_level", String(10), nullable=False),
    Column("status", String(30), nullable=False),
    Column("source", String(20), nullable=False, default="seed"),
    Column("payload", Text, nullable=True),
)

order_items = Table(
    "order_items",
    metadata,
    Column("item_id", BigInteger, primary_key=True),
    Column("shipment_id", String(50), nullable=False),
    Column("product_category_id", Integer, nullable=False),
    Column("product_price", Numeric(12, 2), nullable=False),
    Column("order_item_quantity", Integer, nullable=False),
    Column("order_item_discount", Numeric(12, 2), nullable=False),
)

regions = Table(
    "regions",
    metadata,
    Column("order_region", String(100), primary_key=True),
    Column("latitude", Float, nullable=False),
    Column("longitude", Float, nullable=False),
)

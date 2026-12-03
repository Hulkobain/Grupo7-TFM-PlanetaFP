from datetime import date, datetime

import pytest

from src.db.client import (
    create_db_engine,
    fetch_region_coordinates,
    fetch_regions,
    fetch_shipments,
    inspect_database,
)
from tests.db_support import metadata, regions, shipments

SAMPLE_SHIPMENTS = [
    {
        "shipment_id": "ENV-1",
        "order_date": datetime(2018, 1, 2, 10, 30),
        "shipping_mode": "Standard Class",
        "customer_segment": "Consumer",
        "market": "Europe",
        "order_region": "Western Europe",
        "late_delivery_risk": True,
        "delay_probability": 0.72,
        "risk_level": "Alto",
        "status": "Retrasado",
    },
    {
        "shipment_id": "ENV-2",
        "order_date": datetime(2018, 1, 5, 9, 0),
        "shipping_mode": "First Class",
        "customer_segment": "Corporate",
        "market": "LATAM",
        "order_region": "South America",
        "late_delivery_risk": True,
        "delay_probability": 0.45,
        "risk_level": "Medio",
        "status": "Retrasado",
    },
    {
        "shipment_id": "ENV-3",
        "order_date": datetime(2018, 1, 20, 18, 0),
        "shipping_mode": "Same Day",
        "customer_segment": "Home Office",
        "market": "Europe",
        "order_region": "Northern Europe",
        "late_delivery_risk": False,
        "delay_probability": 0.22,
        "risk_level": "Bajo",
        "status": "A tiempo",
    },
    {
        "shipment_id": "ENV-4",
        "order_date": datetime(2018, 1, 10, 23, 15),
        "shipping_mode": "Second Class",
        "customer_segment": "Consumer",
        "market": "USCA",
        "order_region": "West of USA",
        "late_delivery_risk": False,
        "delay_probability": 0.3,
        "risk_level": "Bajo",
        "status": "A tiempo",
    },
]

SAMPLE_REGIONS = [
    {"order_region": "Western Europe", "latitude": 48.8566, "longitude": 2.3522},
    {"order_region": "South America", "latitude": -14.235, "longitude": -51.9253},
    {"order_region": "Northern Europe", "latitude": 55.0, "longitude": 15.0},
    {"order_region": "West of USA", "latitude": 37.7749, "longitude": -122.4194},
]


@pytest.fixture
def engine(postgres_engine):
    metadata.create_all(postgres_engine)
    with postgres_engine.begin() as connection:
        connection.execute(shipments.insert(), SAMPLE_SHIPMENTS)
        connection.execute(regions.insert(), SAMPLE_REGIONS)
    return postgres_engine


def test_inspect_database_reports_count_and_bounds(engine) -> None:
    info = inspect_database(engine)

    assert info.available
    assert info.shipments == 4
    assert info.start_date == date(2018, 1, 2)
    assert info.end_date == date(2018, 1, 20)
    assert "4 pedidos" in info.detail


def test_inspect_database_reports_unavailable_when_schema_is_missing(
    postgres_engine,
) -> None:
    info = inspect_database(postgres_engine)

    assert not info.available
    assert "No se pudieron cargar" in info.detail


def test_fetch_shipments_filters_by_date_risk_and_region(engine) -> None:
    result = fetch_shipments(
        engine,
        date(2018, 1, 1),
        date(2018, 1, 10),
        "Alto",
        "Western Europe",
    )

    assert result == [
        {
            "shipment_id": "ENV-1",
            "order_date": date(2018, 1, 2),
            "region": "Western Europe",
            "risk": "Alto",
            "probability": 0.72,
            "status": "Retrasado",
        }
    ]


def test_fetch_shipments_includes_the_whole_end_date(engine) -> None:
    result = fetch_shipments(engine, date(2018, 1, 10), date(2018, 1, 10))

    assert [shipment["shipment_id"] for shipment in result] == ["ENV-4"]


def test_fetch_shipments_returns_empty_for_no_matches(engine) -> None:
    result = fetch_shipments(
        engine,
        date(2018, 1, 1),
        date(2018, 1, 31),
        "Alto",
        "West of USA",
    )

    assert result == []


def test_fetch_regions_and_coordinates(engine) -> None:
    assert fetch_regions(engine) == [
        "Northern Europe",
        "South America",
        "West of USA",
        "Western Europe",
    ]
    assert fetch_region_coordinates(engine) == {
        "Western Europe": (48.8566, 2.3522),
        "South America": (-14.235, -51.9253),
        "Northern Europe": (55.0, 15.0),
        "West of USA": (37.7749, -122.4194),
    }


def test_create_db_engine_rejects_empty_url() -> None:
    with pytest.raises(ValueError, match="DATABASE_URL"):
        create_db_engine("  ")


def test_create_db_engine_rejects_non_postgresql_url() -> None:
    with pytest.raises(ValueError, match="PostgreSQL"):
        create_db_engine("mysql://user:password@localhost/database")

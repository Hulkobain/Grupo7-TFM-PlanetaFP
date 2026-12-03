from datetime import date

from src.db.client import risk_level_from_probability
from src.dashboard.filters import (
    DEMO_SHIPMENTS,
    assess_demo_data_quality,
    average_risk_by_region,
    compare_demo_groups,
    demo_map_points,
    demo_map_region_at,
    demo_operational_report,
    demo_shipments_csv,
    filter_demo_shipments,
    previous_period_range,
    reset_filter_state,
    shipment_origin,
    summarize_daily_risk,
    summarize_shipments,
)


def test_filters_shipments_by_date_risk_and_region() -> None:
    result = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 10, 1),
        date(2026, 10, 12),
        "Alto",
        "Latam",
    )

    assert [shipment["shipment_id"] for shipment in result] == ["ENV-1048"]


def test_added_demo_shipments_are_filterable_by_date_risk_and_region() -> None:
    added_shipments = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 10, 21),
        date(2026, 10, 31),
        "Todos",
        "Todas",
    )
    result = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 10, 21),
        date(2026, 10, 23),
        "Alto",
        "Latam",
    )

    assert len(added_shipments) == 20
    assert [shipment["shipment_id"] for shipment in result] == ["ENV-1063"]


def test_demo_risk_levels_match_probability_cutoffs() -> None:
    assert all(
        shipment["risk"]
        == risk_level_from_probability(shipment["probability"])
        for shipment in DEMO_SHIPMENTS
    )


def test_search_matches_without_case_or_accent_sensitivity() -> None:
    by_id = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 10, 1),
        date(2026, 10, 31),
        "Todos",
        "Todas",
        " env-1063 ",
    )
    by_status = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 10, 1),
        date(2026, 10, 31),
        "Todos",
        "Todas",
        "TRÁNSITO",
    )
    by_status_without_accent = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 10, 1),
        date(2026, 10, 31),
        "Todos",
        "Todas",
        "transito",
    )
    by_region_without_accent = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 10, 1),
        date(2026, 11, 30),
        "Todos",
        "Todas",
        "america",
    )

    assert [shipment["shipment_id"] for shipment in by_id] == ["ENV-1063"]
    assert {shipment["shipment_id"] for shipment in by_status} == {
        "ENV-1062",
        "ENV-1067",
        "ENV-1079",
    }
    assert {
        shipment["shipment_id"] for shipment in by_status_without_accent
    } == {
        "ENV-1062",
        "ENV-1067",
        "ENV-1079",
    }
    assert {
        shipment["shipment_id"] for shipment in by_region_without_accent
    } == {"ENV-1080", "ENV-1082"}


def test_daily_risk_groups_probabilities_by_order_date() -> None:
    daily_risk = summarize_daily_risk(
        filter_demo_shipments(
            DEMO_SHIPMENTS,
            date(2026, 10, 21),
            date(2026, 10, 21),
            "Todos",
            "Todas",
        )
    )

    assert daily_risk[0]["order_date"] == date(2026, 10, 21)
    assert round(daily_risk[0]["average_probability"], 3) == 0.555
    assert daily_risk[0]["shipments"] == 2


def test_csv_export_contains_filtered_sample_shipments() -> None:
    shipments = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 10, 22),
        date(2026, 10, 22),
        "Alto",
        "Latam",
    )

    csv_data = demo_shipments_csv(shipments)

    assert csv_data.splitlines() == [
        "ID,Fecha,Región,Riesgo,Probabilidad (0-1),Estado",
        "ENV-1063,2026-10-22,Latam,Alto,0.81,Pendiente",
    ]


def test_summary_and_region_risk_use_filtered_shipments() -> None:
    shipments = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 10, 1),
        date(2026, 10, 20),
        "Alto",
        "Todas",
    )

    assert summarize_shipments(shipments) == {
        "shipments": 2,
        "high_risk": 2,
        "average_probability": 0.7,
        "critical_regions": 2,
    }
    assert average_risk_by_region(shipments) == {"Norte": 0.72, "Latam": 0.68}


def test_demo_map_points_aggregate_shipments_by_reference_region() -> None:
    points = demo_map_points(DEMO_SHIPMENTS)
    latam_point = next(point for point in points if point["region"] == "Latam")

    assert len(points) == 16
    assert sum(point["shipment_count"] for point in points) == 36
    assert latam_point == {
        "lat": -34.6037,
        "lon": -58.3816,
        "region": "Latam",
        "city": "Buenos Aires",
        "shipment_count": 6,
        "high_risk_count": 3,
        "average_probability": 0.62,
        "shipment_ids": "ENV-1048, ENV-1063, ENV-1067, ENV-1071, ENV-1075, ENV-1079",
    }


def test_new_demo_shipments_use_distinct_additional_regions() -> None:
    new_shipments = [
        shipment
        for shipment in DEMO_SHIPMENTS
        if shipment["order_date"] >= date(2026, 11, 1)
    ]

    assert len(new_shipments) == 12
    assert len({shipment["region"] for shipment in new_shipments}) == 12
    assert not {
        shipment["region"] for shipment in new_shipments
    } & {"Norte", "Centro", "Sur", "Latam"}


def test_map_click_matches_reference_location_to_region() -> None:
    points = demo_map_points(DEMO_SHIPMENTS)

    assert demo_map_region_at(40.7128, -74.0060, points) == "Norteamérica"
    assert demo_map_region_at(0.0, 0.0, points) is None


def test_previous_period_has_the_same_inclusive_length() -> None:
    assert previous_period_range(
        date(2026, 11, 1),
        date(2026, 11, 30),
    ) == (date(2026, 10, 2), date(2026, 10, 31))


def test_no_matches_return_empty_summary() -> None:
    shipments = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 10, 1),
        date(2026, 10, 20),
        "Bajo",
        "Norte",
    )

    assert shipments == []
    assert summarize_shipments(shipments) == {
        "shipments": 0,
        "high_risk": 0,
        "average_probability": 0.0,
        "critical_regions": 0,
    }
    assert average_risk_by_region(shipments) == {}
    assert demo_map_points(shipments) == []


def test_period_breakdown_compares_counts_and_probabilities_by_status() -> None:
    current = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 11, 1),
        date(2026, 11, 30),
        "Todos",
        "Todas",
    )
    previous = filter_demo_shipments(
        DEMO_SHIPMENTS,
        date(2026, 10, 2),
        date(2026, 10, 31),
        "Todos",
        "Todas",
    )

    comparison = compare_demo_groups(current, previous, "status")
    pending = next(row for row in comparison if row["group"] == "Pendiente")

    assert pending["current_shipments"] == 2
    assert pending["previous_shipments"] == 3
    assert pending["shipment_delta"] == -1
    assert pending["current_high_risk"] == 2
    assert pending["previous_high_risk"] == 3
    assert pending["current_average_probability"] is not None
    assert pending["previous_average_probability"] is not None


def test_quality_report_and_operational_report_disclose_demo_data() -> None:
    invalid_shipment = {
        "shipment_id": "",
        "order_date": date(2026, 11, 1),
        "region": "Región desconocida",
        "risk": "Urgente",
        "probability": 1.2,
        "status": "Pendiente",
    }

    quality = assess_demo_data_quality([invalid_shipment, invalid_shipment])
    report = demo_operational_report(
        [DEMO_SHIPMENTS[0]],
        date(2026, 10, 1),
        date(2026, 10, 31),
        "Todos",
        "Todas",
        "",
    )

    assert quality == {
        "records": 2,
        "duplicate_ids": 1,
        "missing_fields": 2,
        "invalid_probabilities": 2,
        "invalid_risk_labels": 2,
        "unknown_regions": 2,
    }
    assert "> Datos demostrativos;" in report
    assert "ENV-1024" in report
    assert "Pedidos de riesgo alto" in report


def test_reset_filter_state_restores_default_values() -> None:
    state = {
        "dashboard_filter_dates": (date(2026, 10, 5), date(2026, 10, 12)),
        "dashboard_filter_risk": "Alto",
        "dashboard_filter_region": "Latam",
        "dashboard_filter_search": "ENV-10",
    }

    reset_filter_state(state, date(2026, 10, 1), date(2026, 10, 20))

    assert state == {
        "dashboard_filter_dates": (date(2026, 10, 1), date(2026, 10, 20)),
        "dashboard_filter_risk": "Todos",
        "dashboard_filter_region": "Todas",
        "dashboard_filter_search": "",
    }


def test_shipment_origin_distinguishes_api_records_from_seed_data() -> None:
    assert shipment_origin("Estimado") == "API (/ingest)"
    assert shipment_origin("Retrasado") == "Muestra histórica"
    assert shipment_origin("A tiempo") == "Muestra histórica"

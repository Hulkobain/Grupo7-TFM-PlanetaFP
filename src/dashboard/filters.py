import csv
import unicodedata
from collections import defaultdict
from collections.abc import Collection, Mapping, MutableMapping, Sequence
from datetime import date, timedelta
from io import StringIO
from math import isfinite
from typing import Literal, TypedDict


class ShipmentRecord(TypedDict):
    """Pedido tal y como lo devuelve ``src.db.client.fetch_shipments``."""
    shipment_id: str
    order_date: date
    region: str
    risk: str
    probability: float
    status: str


# Alias de compatibilidad: nombre usado por el código de develop.
DemoShipment = ShipmentRecord


class DailyRiskSummary(TypedDict):
    order_date: date
    average_probability: float
    shipments: int


class DemoMapPoint(TypedDict):
    lat: float
    lon: float
    region: str
    city: str
    shipment_count: int
    high_risk_count: int
    average_probability: float
    shipment_ids: str


class GroupComparison(TypedDict):
    group: str
    current_shipments: int
    previous_shipments: int
    shipment_delta: int
    current_high_risk: int
    previous_high_risk: int
    high_risk_delta: int
    current_average_probability: float | None
    previous_average_probability: float | None


class DemoDataQuality(TypedDict):
    records: int
    duplicate_ids: int
    missing_fields: int
    invalid_probabilities: int
    invalid_risk_labels: int
    unknown_regions: int


DATE_FILTER_KEY = "dashboard_filter_dates"
RISK_FILTER_KEY = "dashboard_filter_risk"
REGION_FILTER_KEY = "dashboard_filter_region"
SEARCH_FILTER_KEY = "dashboard_filter_search"
API_RECORDED_STATUS = "Estimado"


DEMO_SHIPMENTS: tuple[ShipmentRecord, ...] = (
    {
        "shipment_id": "ENV-1024",
        "order_date": date(2026, 10, 1),
        "region": "Norte",
        "risk": "Alto",
        "probability": 0.72,
        "status": "Pendiente",
    },
    {
        "shipment_id": "ENV-1030",
        "order_date": date(2026, 10, 5),
        "region": "Sur",
        "risk": "Medio",
        "probability": 0.54,
        "status": "Monitoreado",
    },
    {
        "shipment_id": "ENV-1048",
        "order_date": date(2026, 10, 12),
        "region": "Latam",
        "risk": "Alto",
        "probability": 0.68,
        "status": "Prioridad",
    },
    {
        "shipment_id": "ENV-1051",
        "order_date": date(2026, 10, 20),
        "region": "Centro",
        "risk": "Bajo",
        "probability": 0.22,
        "status": "OK",
    },
    {
        "shipment_id": "ENV-1060",
        "order_date": date(2026, 10, 21),
        "region": "Centro",
        "risk": "Medio",
        "probability": 0.64,
        "status": "Prioridad",
    },
    {
        "shipment_id": "ENV-1061",
        "order_date": date(2026, 10, 21),
        "region": "Norte",
        "risk": "Medio",
        "probability": 0.47,
        "status": "Monitoreado",
    },
    {
        "shipment_id": "ENV-1062",
        "order_date": date(2026, 10, 22),
        "region": "Sur",
        "risk": "Bajo",
        "probability": 0.18,
        "status": "En tránsito",
    },
    {
        "shipment_id": "ENV-1063",
        "order_date": date(2026, 10, 22),
        "region": "Latam",
        "risk": "Alto",
        "probability": 0.81,
        "status": "Pendiente",
    },
    {
        "shipment_id": "ENV-1064",
        "order_date": date(2026, 10, 23),
        "region": "Norte",
        "risk": "Bajo",
        "probability": 0.31,
        "status": "Entregado",
    },
    {
        "shipment_id": "ENV-1065",
        "order_date": date(2026, 10, 23),
        "region": "Centro",
        "risk": "Medio",
        "probability": 0.56,
        "status": "Monitoreado",
    },
    {
        "shipment_id": "ENV-1066",
        "order_date": date(2026, 10, 24),
        "region": "Sur",
        "risk": "Alto",
        "probability": 0.74,
        "status": "Prioridad",
    },
    {
        "shipment_id": "ENV-1067",
        "order_date": date(2026, 10, 24),
        "region": "Latam",
        "risk": "Medio",
        "probability": 0.53,
        "status": "En tránsito",
    },
    {
        "shipment_id": "ENV-1068",
        "order_date": date(2026, 10, 25),
        "region": "Centro",
        "risk": "Bajo",
        "probability": 0.27,
        "status": "Entregado",
    },
    {
        "shipment_id": "ENV-1069",
        "order_date": date(2026, 10, 25),
        "region": "Norte",
        "risk": "Alto",
        "probability": 0.69,
        "status": "Pendiente",
    },
    {
        "shipment_id": "ENV-1070",
        "order_date": date(2026, 10, 26),
        "region": "Sur",
        "risk": "Medio",
        "probability": 0.45,
        "status": "Monitoreado",
    },
    {
        "shipment_id": "ENV-1071",
        "order_date": date(2026, 10, 26),
        "region": "Latam",
        "risk": "Bajo",
        "probability": 0.33,
        "status": "Entregado",
    },
    {
        "shipment_id": "ENV-1072",
        "order_date": date(2026, 10, 27),
        "region": "Centro",
        "risk": "Alto",
        "probability": 0.77,
        "status": "Revisión",
    },
    {
        "shipment_id": "ENV-1073",
        "order_date": date(2026, 10, 27),
        "region": "Norte",
        "risk": "Medio",
        "probability": 0.58,
        "status": "Monitoreado",
    },
    {
        "shipment_id": "ENV-1074",
        "order_date": date(2026, 10, 28),
        "region": "Sur",
        "risk": "Bajo",
        "probability": 0.21,
        "status": "Entregado",
    },
    {
        "shipment_id": "ENV-1075",
        "order_date": date(2026, 10, 28),
        "region": "Latam",
        "risk": "Alto",
        "probability": 0.88,
        "status": "Prioridad",
    },
    {
        "shipment_id": "ENV-1076",
        "order_date": date(2026, 10, 29),
        "region": "Centro",
        "risk": "Medio",
        "probability": 0.51,
        "status": "Monitoreado",
    },
    {
        "shipment_id": "ENV-1077",
        "order_date": date(2026, 10, 29),
        "region": "Norte",
        "risk": "Bajo",
        "probability": 0.25,
        "status": "Entregado",
    },
    {
        "shipment_id": "ENV-1078",
        "order_date": date(2026, 10, 30),
        "region": "Sur",
        "risk": "Alto",
        "probability": 0.66,
        "status": "Pendiente",
    },
    {
        "shipment_id": "ENV-1079",
        "order_date": date(2026, 10, 31),
        "region": "Latam",
        "risk": "Medio",
        "probability": 0.49,
        "status": "En tránsito",
    },
    {
        "shipment_id": "ENV-1080",
        "order_date": date(2026, 11, 1),
        "region": "Norteamérica",
        "risk": "Alto",
        "probability": 0.82,
        "status": "Prioridad",
    },
    {
        "shipment_id": "ENV-1081",
        "order_date": date(2026, 11, 3),
        "region": "Canadá",
        "risk": "Bajo",
        "probability": 0.37,
        "status": "En tránsito",
    },
    {
        "shipment_id": "ENV-1082",
        "order_date": date(2026, 11, 5),
        "region": "Centroamérica",
        "risk": "Medio",
        "probability": 0.56,
        "status": "Monitoreado",
    },
    {
        "shipment_id": "ENV-1083",
        "order_date": date(2026, 11, 7),
        "region": "Brasil",
        "risk": "Alto",
        "probability": 0.71,
        "status": "Pendiente",
    },
    {
        "shipment_id": "ENV-1084",
        "order_date": date(2026, 11, 9),
        "region": "Europa occidental",
        "risk": "Medio",
        "probability": 0.44,
        "status": "En tránsito",
    },
    {
        "shipment_id": "ENV-1085",
        "order_date": date(2026, 11, 11),
        "region": "Europa central",
        "risk": "Medio",
        "probability": 0.63,
        "status": "Prioridad",
    },
    {
        "shipment_id": "ENV-1086",
        "order_date": date(2026, 11, 13),
        "region": "Europa del norte",
        "risk": "Bajo",
        "probability": 0.29,
        "status": "Entregado",
    },
    {
        "shipment_id": "ENV-1087",
        "order_date": date(2026, 11, 15),
        "region": "África austral",
        "risk": "Alto",
        "probability": 0.77,
        "status": "Revisión",
    },
    {
        "shipment_id": "ENV-1088",
        "order_date": date(2026, 11, 17),
        "region": "Oriente Medio",
        "risk": "Medio",
        "probability": 0.51,
        "status": "Monitoreado",
    },
    {
        "shipment_id": "ENV-1089",
        "order_date": date(2026, 11, 20),
        "region": "Asia meridional",
        "risk": "Alto",
        "probability": 0.68,
        "status": "Pendiente",
    },
    {
        "shipment_id": "ENV-1090",
        "order_date": date(2026, 11, 24),
        "region": "Asia oriental",
        "risk": "Bajo",
        "probability": 0.32,
        "status": "Entregado",
    },
    {
        "shipment_id": "ENV-1091",
        "order_date": date(2026, 11, 30),
        "region": "Oceanía",
        "risk": "Medio",
        "probability": 0.60,
        "status": "En tránsito",
    },
)

DEMO_REGION_COORDINATES = {
    "Norte": (41.3851, 2.1734),
    "Centro": (40.4168, -3.7038),
    "Sur": (36.7194, -4.4200),
    "Latam": (-34.6037, -58.3816),
    "Norteamérica": (40.7128, -74.0060),
    "Canadá": (43.6532, -79.3832),
    "Centroamérica": (8.9824, -79.5199),
    "Brasil": (-23.5505, -46.6333),
    "Europa occidental": (48.8566, 2.3522),
    "Europa central": (52.5200, 13.4050),
    "Europa del norte": (59.3293, 18.0686),
    "África austral": (-33.9249, 18.4241),
    "Oriente Medio": (25.2048, 55.2708),
    "Asia meridional": (19.0760, 72.8777),
    "Asia oriental": (35.6762, 139.6503),
    "Oceanía": (-33.8688, 151.2093),
}

DEMO_REGION_CITIES = {
    "Norte": "Barcelona",
    "Centro": "Madrid",
    "Sur": "Málaga",
    "Latam": "Buenos Aires",
    "Norteamérica": "Nueva York",
    "Canadá": "Toronto",
    "Centroamérica": "Ciudad de Panamá",
    "Brasil": "São Paulo",
    "Europa occidental": "París",
    "Europa central": "Berlín",
    "Europa del norte": "Estocolmo",
    "África austral": "Ciudad del Cabo",
    "Oriente Medio": "Dubái",
    "Asia meridional": "Mumbai",
    "Asia oriental": "Tokio",
    "Oceanía": "Sídney",
}


def reset_filter_state(
    state: MutableMapping[str, object],
    start_date: date,
    end_date: date,
) -> None:
    state[DATE_FILTER_KEY] = (start_date, end_date)
    state[RISK_FILTER_KEY] = "Todos"
    state[REGION_FILTER_KEY] = "Todas"
    state[SEARCH_FILTER_KEY] = ""


def _normalize_search_text(value: str) -> str:
    decomposed = unicodedata.normalize("NFD", value.casefold())
    return "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )


def filter_demo_shipments(
    shipments: Sequence[ShipmentRecord],
    start_date: date,
    end_date: date,
    risk: str,
    region: str,
    search_query: str = "",
) -> list[ShipmentRecord]:
    normalized_query = _normalize_search_text(search_query.strip())
    return [
        shipment
        for shipment in shipments
        if start_date <= shipment["order_date"] <= end_date
        and (risk == "Todos" or shipment["risk"] == risk)
        and (region == "Todas" or shipment["region"] == region)
        and (
            not normalized_query
            or normalized_query
            in _normalize_search_text(
                " ".join(
                    (
                        shipment["shipment_id"],
                        shipment["region"],
                        shipment["risk"],
                        shipment["status"],
                    )
                )
            )
        )
    ]


def summarize_daily_risk(
    shipments: Sequence[ShipmentRecord],
) -> list[DailyRiskSummary]:
    daily_probabilities: dict[date, list[float]] = defaultdict(list)
    for shipment in shipments:
        daily_probabilities[shipment["order_date"]].append(shipment["probability"])

    return [
        DailyRiskSummary(
            order_date=order_date,
            average_probability=sum(probabilities) / len(probabilities),
            shipments=len(probabilities),
        )
        for order_date, probabilities in sorted(daily_probabilities.items())
    ]


def previous_period_range(start_date: date, end_date: date) -> tuple[date, date]:
    period_length = (end_date - start_date).days + 1
    previous_end = start_date - timedelta(days=1)
    previous_start = previous_end - timedelta(days=period_length - 1)
    return previous_start, previous_end


def demo_shipments_csv(shipments: Sequence[ShipmentRecord]) -> str:
    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(
        ("ID", "Fecha", "Región", "Riesgo", "Probabilidad (0-1)", "Estado")
    )
    for shipment in shipments:
        writer.writerow(
            (
                shipment["shipment_id"],
                shipment["order_date"].isoformat(),
                shipment["region"],
                shipment["risk"],
                shipment["probability"],
                shipment["status"],
            )
        )
    return output.getvalue()


def shipment_origin(status: str) -> str:
    """Distingue los pedidos enviados a /ingest de la muestra histórica inicial."""
    return "API (/ingest)" if status == API_RECORDED_STATUS else "Muestra histórica"


def summarize_shipments(
    shipments: Sequence[ShipmentRecord],
) -> dict[str, int | float]:
    """KPIs del histórico (PostgreSQL), no de la simulación del formulario."""
    if not shipments:
        return {
            "shipments": 0,
            "high_risk": 0,
            "average_probability": 0.0,
            "critical_regions": 0,
        }

    regional_probabilities: dict[str, list[float]] = defaultdict(list)
    for shipment in shipments:
        regional_probabilities[shipment["region"]].append(shipment["probability"])

    return {
        "shipments": len(shipments),
        "high_risk": sum(shipment["risk"] == "Alto" for shipment in shipments),
        "average_probability": sum(
            shipment["probability"] for shipment in shipments
        )
        / len(shipments),
        "critical_regions": sum(
            sum(probabilities) / len(probabilities) >= 0.6
            for probabilities in regional_probabilities.values()
        ),
    }


def compare_demo_groups(
    current_shipments: Sequence[DemoShipment],
    previous_shipments: Sequence[DemoShipment],
    group_by: Literal["region", "status"],
) -> list[GroupComparison]:
    grouped_current: dict[str, list[DemoShipment]] = defaultdict(list)
    grouped_previous: dict[str, list[DemoShipment]] = defaultdict(list)
    for shipment in current_shipments:
        grouped_current[shipment[group_by]].append(shipment)
    for shipment in previous_shipments:
        grouped_previous[shipment[group_by]].append(shipment)

    def average_probability(shipments: Sequence[DemoShipment]) -> float | None:
        if not shipments:
            return None
        return sum(shipment["probability"] for shipment in shipments) / len(shipments)

    comparisons = []
    for group in sorted(set(grouped_current) | set(grouped_previous)):
        current = grouped_current[group]
        previous = grouped_previous[group]
        current_high_risk = sum(shipment["risk"] == "Alto" for shipment in current)
        previous_high_risk = sum(shipment["risk"] == "Alto" for shipment in previous)
        comparisons.append(
            GroupComparison(
                group=group,
                current_shipments=len(current),
                previous_shipments=len(previous),
                shipment_delta=len(current) - len(previous),
                current_high_risk=current_high_risk,
                previous_high_risk=previous_high_risk,
                high_risk_delta=current_high_risk - previous_high_risk,
                current_average_probability=average_probability(current),
                previous_average_probability=average_probability(previous),
            )
        )
    return comparisons


def assess_demo_data_quality(
    shipments: Sequence[DemoShipment],
    known_regions: Collection[str] | None = None,
) -> DemoDataQuality:
    """Resume la calidad del conjunto visible.

    ``known_regions`` permite validar las regiones del histórico de PostgreSQL;
    por defecto se usan las regiones de referencia de los datos de ejemplo.
    """
    region_lookup = (
        known_regions if known_regions is not None else DEMO_REGION_COORDINATES
    )
    shipment_ids = [shipment.get("shipment_id", "") for shipment in shipments]
    required_fields = (
        "shipment_id",
        "order_date",
        "region",
        "risk",
        "probability",
        "status",
    )
    missing_fields = sum(
        not shipment.get(field)
        for shipment in shipments
        for field in required_fields
    )
    invalid_probabilities = sum(
        not isinstance(shipment.get("probability"), (int, float))
        or not isfinite(float(shipment.get("probability", 0)))
        or not 0 <= float(shipment.get("probability", 0)) <= 1
        for shipment in shipments
    )
    return DemoDataQuality(
        records=len(shipments),
        duplicate_ids=len(shipment_ids) - len(set(shipment_ids)),
        missing_fields=missing_fields,
        invalid_probabilities=invalid_probabilities,
        invalid_risk_labels=sum(
            shipment.get("risk") not in {"Alto", "Medio", "Bajo"}
            for shipment in shipments
        ),
        unknown_regions=sum(
            shipment.get("region") not in region_lookup
            for shipment in shipments
        ),
    )


def suggested_demo_actions(shipment: DemoShipment) -> list[str]:
    suggestions = []
    if shipment["probability"] >= 0.8:
        suggestions.append(
            "Revisar este pedido con prioridad y confirmar el siguiente paso operativo."
        )
    elif shipment["probability"] >= 0.6:
        suggestions.append(
            "Revisar el caso y actualizar su seguimiento antes de escalarlo."
        )

    if shipment["status"] == "Pendiente":
        suggestions.append("Verificar que el pedido tenga un responsable asignado.")
    elif shipment["status"] == "En tránsito":
        suggestions.append("Contrastar el último hito de seguimiento disponible.")

    if not suggestions:
        suggestions.append("Mantener el seguimiento según el estado actual del pedido.")
    return suggestions


def demo_operational_report(
    shipments: Sequence[DemoShipment],
    start_date: date,
    end_date: date,
    risk: str,
    region: str,
    search_query: str,
    alert_details: Mapping[str, tuple[str, str]] | None = None,
    data_note: str = (
        "Datos demostrativos; no representan pedidos reales ni histórico real."
    ),
) -> str:
    summary = summarize_demo_shipments(shipments)
    safe_search = (
        search_query.replace("\r", " ").replace("\n", " ") or "Sin búsqueda"
    )
    lines = [
        "# Informe operativo · Torre de control",
        "",
        f"> {data_note}",
        "",
        f"- **Periodo:** {start_date:%d/%m/%Y} – {end_date:%d/%m/%Y}",
        f"- **Riesgo:** {risk}",
        f"- **Región:** {region}",
        f"- **Búsqueda:** {safe_search}",
        f"- **Pedidos:** {summary['shipments']}",
        f"- **Pedidos de riesgo alto:** {summary['high_risk']}",
        (
            "- **Probabilidad media:** "
            f"{summary['average_probability']:.1%}"
            if summary["shipments"]
            else "- **Probabilidad media:** No disponible"
        ),
        "",
        (
            "| ID | Fecha | Región | Riesgo | Probabilidad | Estado del pedido | "
            "Atención | Responsable |"
        ),
        "| --- | --- | --- | --- | ---: | --- | --- | --- |",
    ]
    for shipment in shipments:
        alert = (alert_details or {}).get(shipment["shipment_id"])
        values = (
            shipment["shipment_id"],
            shipment["order_date"].strftime("%d/%m/%Y"),
            shipment["region"],
            shipment["risk"],
            f"{shipment['probability']:.1%}",
            shipment["status"],
            alert[0] if alert else "No alertada",
            alert[1] if alert and alert[1] else "—",
        )
        lines.append(
            "| "
            + " | ".join(
                value.replace("|", "\\|").replace("\r", " ").replace("\n", " ")
                for value in values
            )
            + " |"
        )
    if not shipments:
        lines.append(
            "| — | — | — | — | — | Sin pedidos para los filtros seleccionados "
            "| — | — |"
        )
    return "\n".join(lines)


def average_risk_by_region(shipments: Sequence[ShipmentRecord]) -> dict[str, float]:
    regional_probabilities: dict[str, list[float]] = defaultdict(list)
    for shipment in shipments:
        regional_probabilities[shipment["region"]].append(shipment["probability"])
    return {
        region: sum(probabilities) / len(probabilities)
        for region, probabilities in regional_probabilities.items()
    }


def map_points_for_shipments(
    shipments: Sequence[ShipmentRecord],
    coordinates: Mapping[str, tuple[float, float]] | None = None,
) -> list[DemoMapPoint]:
    """Agrega los pedidos por región y devuelve un punto por región.

    Por defecto usa las coordenadas y ciudades de los datos de ejemplo. El
    dashboard pasa las coordenadas leídas de PostgreSQL para representar las
    regiones reales de DataCo; si una región no tiene ciudad de referencia, se
    usa su propio nombre.
    """
    lookup = coordinates if coordinates is not None else DEMO_REGION_COORDINATES
    shipments_by_region: dict[str, list[DemoShipment]] = defaultdict(list)
    for shipment in shipments:
        if shipment["region"] in lookup:
            shipments_by_region[shipment["region"]].append(shipment)

    return [
        DemoMapPoint(
            lat=lookup[region][0],
            lon=lookup[region][1],
            region=region,
            city=DEMO_REGION_CITIES.get(region, region),
            shipment_count=len(region_shipments),
            high_risk_count=sum(
                shipment["risk"] == "Alto" for shipment in region_shipments
            ),
            average_probability=round(
                sum(shipment["probability"] for shipment in region_shipments)
                / len(region_shipments),
                4,
            ),
            shipment_ids=", ".join(
                sorted(shipment["shipment_id"] for shipment in region_shipments)
            ),
        )
        for region, region_shipments in sorted(shipments_by_region.items())
    ]


def demo_map_region_at(
    latitude: float,
    longitude: float,
    points: Sequence[DemoMapPoint],
) -> str | None:
    return next(
        (
            point["region"]
            for point in points
            if abs(point["lat"] - latitude) <= 0.01
            and abs(point["lon"] - longitude) <= 0.01
        ),
        None,
    )


# Aliases de compatibilidad tras la integración de la lógica de PostgreSQL.
demo_region_risk = average_risk_by_region
summarize_demo_shipments = summarize_shipments
demo_map_points = map_points_for_shipments

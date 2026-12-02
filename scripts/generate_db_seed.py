"""Genera el SQL de semilla de pedidos reales de DataCo para PostgreSQL.

El CSV crudo es local y está gitignored; este script se ejecuta fuera de Docker
desde la raíz del repositorio. El SQL resultante sí se versiona y es lo único que
monta Compose en ``/docker-entrypoint-initdb.d``.

Uso:
    python -m scripts.generate_db_seed
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.api.inference import load_inference_service

DEFAULT_INPUT = Path("data/raw/DataCoSupplyChainDataset.csv")
DEFAULT_ARTIFACTS = Path("src/ml/artifacts")
DEFAULT_OUTPUT = Path("docker/db/init/02_sample_orders.sql")
DEFAULT_SAMPLE_SIZE = 24
DEFAULT_SEED = 7

SOURCE_COLUMNS = [
    "Order Id",
    "Order Item Id",
    "order date (DateOrders)",
    "Shipping Mode",
    "Customer Segment",
    "Market",
    "Order Region",
    "Product Category Id",
    "Order Item Product Price",
    "Order Item Quantity",
    "Order Item Discount",
    "Late_delivery_risk",
]

# Coordenadas orientativas por región de DataCo (no geolocalización real).
REGION_COORDINATES: dict[str, tuple[float, float]] = {
    "Canada": (56.1304, -106.3468),
    "Caribbean": (18.2208, -66.5901),
    "Central Africa": (-5.4836, 24.2285),
    "Central America": (14.6349, -90.5069),
    "Central Asia": (48.1692, 67.4349),
    "East Africa": (1.1412, 38.7452),
    "East of USA": (39.0000, -77.0000),
    "Eastern Asia": (35.8617, 104.1954),
    "Eastern Europe": (53.0000, 24.0000),
    "North Africa": (26.8206, 30.8025),
    "Northern Europe": (55.0000, 15.0000),
    "Oceania": (-25.2744, 133.7751),
    "South America": (-14.2350, -51.9253),
    "South Asia": (20.5937, 78.9629),
    "South of  USA": (29.7604, -95.3698),
    "Southeast Asia": (8.7812, 115.6103),
    "Southern Africa": (-29.0000, 24.0000),
    "Southern Europe": (40.0000, 15.0000),
    "US Center": (39.8283, -98.5795),
    "West Africa": (9.0000, -7.0000),
    "West Asia": (29.0000, 45.0000),
    "West of USA": (37.7749, -122.4194),
    "Western Europe": (48.8566, 2.3522),
}

HIGH_RISK_CUTOFF = 0.65
MEDIUM_RISK_CUTOFF = 0.4


def sql_literal(value: object) -> str:
    """Escapa un valor como literal SQL de texto."""
    return "'" + str(value).replace("'", "''") + "'"


def risk_level(probability: float) -> str:
    """Cubos visuales del dashboard, distintos del umbral del modelo (0,5)."""
    if probability >= HIGH_RISK_CUTOFF:
        return "Alto"
    if probability >= MEDIUM_RISK_CUTOFF:
        return "Medio"
    return "Bajo"


def coordinates_for(region: str) -> tuple[float, float]:
    try:
        return REGION_COORDINATES[region]
    except KeyError as exc:
        raise ValueError(f"No hay coordenadas orientativas para {region!r}") from exc


def load_source(input_path: Path) -> pd.DataFrame:
    if not input_path.is_file():
        raise SystemExit(
            f"No existe {input_path}. Descarga DataCo con `python -m src.data.download`."
        )
    source = pd.read_csv(
        input_path,
        encoding="cp1252",
        usecols=SOURCE_COLUMNS,
        low_memory=False,
    )
    for column in ["Shipping Mode", "Customer Segment", "Market", "Order Region"]:
        source[column] = source[column].astype("string").str.strip()
    return source


def select_orders(source: pd.DataFrame, sample_size: int, seed: int) -> pd.DataFrame:
    orders = (
        source.groupby("Order Id", sort=True)
        .agg(
            lines=("Order Item Id", "size"),
            label=("Late_delivery_risk", "first"),
            market=("Market", "first"),
            order_region=("Order Region", "first"),
        )
        .reset_index()
    )
    low_count = sample_size // 2
    chosen: list[pd.DataFrame] = []
    for label, count in ((0, low_count), (1, sample_size - low_count)):
        candidates = orders[orders["label"] == label]
        if len(candidates) < count:
            raise SystemExit(
                f"No hay suficientes pedidos con Late_delivery_risk={label}: "
                f"{len(candidates)} disponibles, {count} solicitados."
            )
        chosen.append(candidates.sample(n=count, random_state=seed + label))
    selected = pd.concat(chosen, ignore_index=True).sort_values("Order Id")
    for region in selected["order_region"]:
        coordinates_for(str(region))
    return selected


def build_shipment(items: pd.DataFrame) -> dict[str, object]:
    first = items.iloc[0]
    return {
        "order_date": pd.to_datetime(
            first["order date (DateOrders)"], format="%m/%d/%Y %H:%M"
        ).isoformat(),
        "shipping_mode": first["Shipping Mode"],
        "customer_segment": first["Customer Segment"],
        "market": first["Market"],
        "order_region": first["Order Region"],
        "order_items": [
            {
                "product_category_id": int(row["Product Category Id"]),
                "product_price": float(row["Order Item Product Price"]),
                "order_item_quantity": int(row["Order Item Quantity"]),
                "order_item_discount": float(row["Order Item Discount"]),
            }
            for _, row in items.iterrows()
        ],
    }


def generate_sql(
    source: pd.DataFrame,
    selected: pd.DataFrame,
    artifact_dir: Path,
) -> str:
    service = load_inference_service(artifact_dir)
    if service is None:
        raise SystemExit(f"No se pudo cargar el modelo desde {artifact_dir}.")

    lines = [
        "-- Archivo generado por scripts/generate_db_seed.py.",
        "-- Fuente: data/raw/DataCoSupplyChainDataset.csv (gitignored; no viaja en la imagen Docker).",
        "-- Solo contrato de /predict, Order Id/Item Id y etiqueta histórica Late_delivery_risk.",
        "-- Sin nombres, correos, identificadores de cliente ni direcciones.",
        "-- Se ejecuta solo si el volumen pgdata está vacío; para recargar: docker compose down -v.",
        "BEGIN;",
        "",
    ]

    regions = sorted({str(region) for region in selected["order_region"]})
    for region in regions:
        latitude, longitude = coordinates_for(region)
        lines.append(
            "INSERT INTO regions (order_region, latitude, longitude) "
            f"VALUES ({sql_literal(region)}, {latitude!r}, {longitude!r}) "
            "ON CONFLICT (order_region) DO NOTHING;"
        )
    lines.append("")

    shipped_at: list[str] = []
    for order_id in selected["Order Id"]:
        items = source[source["Order Id"] == order_id].sort_values("Order Item Id")
        shipment = build_shipment(items)
        prediction = service.predict(shipment)
        probability = float(prediction.delay_probability)
        first = items.iloc[0]
        order_date = pd.to_datetime(
            first["order date (DateOrders)"], format="%m/%d/%Y %H:%M"
        ).strftime("%Y-%m-%d %H:%M:%S")
        label = int(first["Late_delivery_risk"])
        shipped_at.append(order_date)

        lines.append(
            "INSERT INTO shipments ("
            "shipment_id, order_date, shipping_mode, customer_segment, market, "
            "order_region, late_delivery_risk, delay_probability, risk_level, status"
            ") VALUES ("
            f"{sql_literal(str(order_id))}, {sql_literal(order_date)}, "
            f"{sql_literal(first['Shipping Mode'])}, "
            f"{sql_literal(first['Customer Segment'])}, "
            f"{sql_literal(first['Market'])}, "
            f"{sql_literal(first['Order Region'])}, "
            f"{'TRUE' if label else 'FALSE'}, {probability:.6f}, "
            f"{sql_literal(risk_level(probability))}, "
            f"{sql_literal('Retrasado' if label else 'A tiempo')}"
            ") ON CONFLICT (shipment_id) DO NOTHING;"
        )
        for _, item in items.iterrows():
            lines.append(
                "INSERT INTO order_items ("
                "item_id, shipment_id, product_category_id, product_price, "
                "order_item_quantity, order_item_discount"
                ") VALUES ("
                f"{int(item['Order Item Id'])}, {sql_literal(str(order_id))}, "
                f"{int(item['Product Category Id'])}, "
                f"{float(item['Order Item Product Price']):.2f}, "
                f"{int(item['Order Item Quantity'])}, "
                f"{float(item['Order Item Discount']):.2f}"
                ") ON CONFLICT (item_id) DO NOTHING;"
            )
        lines.append("")

    lines.extend(
        [
            "-- Rango presente en la semilla: "
            f"{min(shipped_at)} .. {max(shipped_at)}.",
            "COMMIT;",
            "",
        ]
    )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Genera el SQL de semilla de pedidos reales de DataCo."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--artifacts", type=Path, default=DEFAULT_ARTIFACTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--sample-size", type=int, default=DEFAULT_SAMPLE_SIZE)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    args = parser.parse_args()

    source = load_source(args.input)
    selected = select_orders(source, args.sample_size, args.seed)
    sql = generate_sql(source, selected, args.artifacts)
    item_count = len(source[source["Order Id"].isin(selected["Order Id"])])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(sql, encoding="utf-8")
    print(f"Pedidos de ejemplo: {len(selected)} | líneas: {item_count}")
    print(f"Salida: {args.output}")


if __name__ == "__main__":
    main()

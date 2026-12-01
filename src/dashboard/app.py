import os
from datetime import date, timedelta

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from src.dashboard.api_client import (
    check_api_health,
    create_demo_shipment_payload,
    predict_shipment,
)
from src.db.client import (
    create_db_engine,
    fetch_region_coordinates,
    fetch_regions,
    fetch_shipments,
    inspect_database,
)
from src.dashboard.filters import (
    demo_map_points,
    demo_region_risk,
    reset_filter_state,
    summarize_demo_shipments,
)

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
RISK_LEVELS = ["Todos", "Alto", "Medio", "Bajo"]


st.set_page_config(
    page_title="Torre de Control | Smart Supply Chain Risk AI",
    page_icon="🚚",
    layout="wide",
)

DATABASE_URL = os.getenv("DATABASE_URL", "").strip()


@st.cache_resource
def get_db_engine(url: str):
    return create_db_engine(url)


db_engine = None
db_info = None
db_error = ""
region_options = ["Todas"]
coordinates: dict[str, tuple[float, float]] = {}

LOAD_ERROR = "No se pudieron cargar los pedidos. Inténtalo de nuevo más tarde."

if not DATABASE_URL:
    db_error = LOAD_ERROR
else:
    try:
        db_engine = get_db_engine(DATABASE_URL)
        db_info = inspect_database(db_engine)
        if db_info.available:
            coordinates = fetch_region_coordinates(db_engine)
            region_options = ["Todas", *fetch_regions(db_engine)]
    except (SQLAlchemyError, ValueError):
        db_info = None
        db_error = LOAD_ERROR

if db_info is not None and db_info.available and db_info.start_date and db_info.end_date:
    min_date, max_date = db_info.start_date, db_info.end_date
else:
    min_date = date.today() - timedelta(days=30)
    max_date = date.today()

with st.sidebar:
    st.header("Filtros")
    selected_dates = st.date_input(
        "Rango de fechas",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        key="dashboard_filter_dates",
    )
    selected_risk = st.selectbox(
        "Nivel de riesgo",
        RISK_LEVELS,
        key="dashboard_filter_risk",
    )
    selected_region = st.selectbox(
        "Región",
        region_options,
        key="dashboard_filter_region",
    )
    st.button(
        "Limpiar filtros",
        use_container_width=True,
        on_click=reset_filter_state,
        args=(st.session_state, min_date, max_date),
    )

if isinstance(selected_dates, (tuple, list)):
    start_date = selected_dates[0] if selected_dates and selected_dates[0] else min_date
    end_date = (
        selected_dates[1]
        if len(selected_dates) > 1 and selected_dates[1]
        else selected_dates[0]
        if selected_dates and selected_dates[0]
        else max_date
    )
else:
    start_date = end_date = selected_dates

if db_engine is not None and db_info is not None and db_info.available:
    try:
        filtered_shipments = fetch_shipments(
            db_engine,
            start_date,
            end_date,
            selected_risk,
            selected_region,
        )
    except SQLAlchemyError:
        db_error = LOAD_ERROR
        filtered_shipments = []
else:
    filtered_shipments = []

summary = summarize_demo_shipments(filtered_shipments)
region_risk = demo_region_risk(filtered_shipments)
map_points = demo_map_points(filtered_shipments, coordinates)

st.title("Torre de Control")
st.caption("Monitorización del riesgo logístico")

health = check_api_health(API_BASE_URL)
if db_error:
    st.error(db_error)
elif not health.available:
    st.warning("El servicio de predicción no está disponible temporalmente.")
else:
    st.caption("Servicio operativo")

st.subheader("Resumen ejecutivo")
kpis = st.columns(4)
for column, label, value, help_text in zip(
    kpis,
    (
        "Pedidos monitorizados",
        "En riesgo alto",
        "Probabilidad media",
        "Regiones críticas",
    ),
    (
        f"{summary['shipments']}",
        f"{summary['high_risk']}",
        f"{summary['average_probability']:.2f}",
        f"{summary['critical_regions']}",
    ),
    (
        "Pedidos bajo seguimiento.",
        "Pedidos que requieren atención prioritaria.",
        "Probabilidad media estimada de retraso.",
        "Regiones con riesgo elevado acumulado.",
    ),
):
    column.metric(label, value, help=help_text)

st.subheader("Análisis de riesgo")
map_column, risk_column = st.columns(2)

with map_column:
    st.markdown("#### Mapa de riesgo")
    if map_points:
        st.map(map_points)
    else:
        st.info("No hay envíos para los filtros seleccionados.")

with risk_column:
    st.markdown("#### Riesgo por región")
    if region_risk:
        st.bar_chart(region_risk)
    else:
        st.info("No hay datos para mostrar con los filtros seleccionados.")
    st.caption("Probabilidad media de retraso por región.")

st.subheader("Evaluar un envío")
shipment_payload = create_demo_shipment_payload()
with st.form("demo_prediction_form"):
    st.write("Introduce los datos del envío para estimar su riesgo de retraso.")
    order_date = st.date_input("Fecha del pedido", value=date.today())
    shipping_mode = st.selectbox("Modo de envío", ["First Class", "Same Day", "Second Class", "Standard Class"])
    customer_segment = st.selectbox("Segmento", ["Consumer", "Corporate", "Home Office"])
    market = st.selectbox("Mercado", ["Africa", "Europe", "LATAM", "Pacific Asia", "USCA"])
    order_region = st.selectbox(
        "Región",
        [
            "Canada",
            "Caribbean",
            "Central Africa",
            "Central America",
            "Central Asia",
            "East Africa",
            "East of USA",
            "Eastern Asia",
            "Eastern Europe",
            "North Africa",
            "Northern Europe",
            "Oceania",
            "South America",
            "South Asia",
            "South of  USA",
            "Southeast Asia",
            "Southern Africa",
            "Southern Europe",
            "US Center",
            "West Africa",
            "West Asia",
            "West of USA",
            "Western Europe",
        ],
    )
    item_count = st.slider("Nº de líneas de pedido", min_value=1, max_value=5, value=2)

    items = []
    for index in range(item_count):
        st.markdown(f"### Línea {index + 1}")
        item = {
            "product_category_id": st.number_input(
                f"Categoría {index + 1}",
                min_value=1,
                max_value=100,
                value=shipment_payload["order_items"][index % len(shipment_payload["order_items"])]["product_category_id"],
                key=f"category_{index}",
            ),
            "product_price": st.number_input(
                f"Precio {index + 1}",
                min_value=1.0,
                max_value=500.0,
                value=shipment_payload["order_items"][index % len(shipment_payload["order_items"])]["product_price"],
                key=f"price_{index}",
            ),
            "order_item_quantity": st.number_input(
                f"Cantidad {index + 1}",
                min_value=1,
                max_value=20,
                value=shipment_payload["order_items"][index % len(shipment_payload["order_items"])]["order_item_quantity"],
                key=f"qty_{index}",
            ),
            "order_item_discount": st.number_input(
                f"Descuento {index + 1}",
                min_value=0.0,
                max_value=100.0,
                value=shipment_payload["order_items"][index % len(shipment_payload["order_items"])]["order_item_discount"],
                key=f"discount_{index}",
            ),
        }
        items.append(item)

    submitted = st.form_submit_button("Simular predicción")
    if submitted:
        payload = {
            "order_date": f"{order_date.isoformat()}T10:00:00",
            "shipping_mode": shipping_mode,
            "customer_segment": customer_segment,
            "market": market,
            "order_region": order_region,
            "order_items": items,
        }
        prediction = predict_shipment(API_BASE_URL, payload)
        st.subheader("Resultado estimado")
        if not prediction.available or prediction.data is None:
            st.error("No se pudo obtener la estimación. Inténtalo de nuevo más tarde.")
        else:
            data = prediction.data
            st.metric("Probabilidad de retraso", f"{data['delay_probability']:.2%}")
            risk_label = "Alto" if data.get("delay_risk") else "Bajo"
            st.info(f"Nivel: {risk_label} · Estimación preventiva, no confirmación de retraso.")

st.subheader("Pedidos recientes")
if filtered_shipments:
    st.table(
        [
            {
                "ID": shipment["shipment_id"],
                "Fecha": shipment["order_date"].isoformat(),
                "Región": shipment["region"],
                "Riesgo": shipment["risk"],
                "Probabilidad": f"{shipment['probability']:.2f}",
                "Estado": shipment["status"],
            }
            for shipment in filtered_shipments
        ]
    )
else:
    st.info("No hay pedidos que coincidan con los filtros seleccionados.")
st.caption("Los filtros se aplican a todas las vistas.")

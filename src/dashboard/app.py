import os
from datetime import date, datetime, timedelta
from html import escape
from typing import Literal

import altair as alt
import folium
import streamlit as st
from folium.plugins import MarkerCluster
from sqlalchemy.exc import SQLAlchemyError
from streamlit_folium import st_folium

from src.dashboard.api_client import (
    ApiHealth,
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
    API_RECORDED_STATUS,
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
    suggested_demo_actions,
)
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

API_BASE_URL = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
RISK_LEVELS = ["Todos", "Alto", "Medio", "Bajo"]
SHIPPING_MODES = ["First Class", "Same Day", "Second Class", "Standard Class"]
CUSTOMER_SEGMENTS = ["Consumer", "Corporate", "Home Office"]
MARKETS = ["Africa", "Europe", "LATAM", "Pacific Asia", "USCA"]
SHIPPING_MODE_LABELS = {
    "First Class": "Prioritario (First Class)",
    "Same Day": "Mismo día (Same Day)",
    "Second Class": "Segundo nivel (Second Class)",
    "Standard Class": "Estándar (Standard Class)",
}
CUSTOMER_SEGMENT_LABELS = {
    "Consumer": "Particular",
    "Corporate": "Empresa",
    "Home Office": "Oficina en casa",
}
MARKET_LABELS = {
    "Africa": "África",
    "Europe": "Europa",
    "LATAM": "Latinoamérica",
    "Pacific Asia": "Asia-Pacífico",
    "USCA": "Estados Unidos y Canadá",
}
ORDER_REGIONS = [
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
]
ORDER_REGION_LABELS = {
    "Canada": "Canadá",
    "Caribbean": "Caribe",
    "Central Africa": "África central",
    "Central America": "América central",
    "Central Asia": "Asia central",
    "East Africa": "África oriental",
    "East of USA": "Este de Estados Unidos",
    "Eastern Asia": "Asia oriental",
    "Eastern Europe": "Europa oriental",
    "North Africa": "África del norte",
    "Northern Europe": "Europa del norte",
    "Oceania": "Oceanía",
    "South America": "América del sur",
    "South Asia": "Asia meridional",
    "South of  USA": "Sur de Estados Unidos",
    "Southeast Asia": "Sudeste asiático",
    "Southern Africa": "África austral",
    "Southern Europe": "Europa meridional",
    "US Center": "Centro de Estados Unidos",
    "West Africa": "África occidental",
    "West Asia": "Asia occidental",
    "West of USA": "Oeste de Estados Unidos",
    "Western Europe": "Europa occidental",
}
MIN_ORDER_DATE = min(shipment["order_date"] for shipment in DEMO_SHIPMENTS)
MAX_ORDER_DATE = max(shipment["order_date"] for shipment in DEMO_SHIPMENTS)
DEFAULT_END_DATE = MAX_ORDER_DATE
DEFAULT_START_DATE = max(MIN_ORDER_DATE, DEFAULT_END_DATE - timedelta(days=29))
ALERT_THRESHOLD = 0.60
MAP_SELECTED_REGION_KEY = "dashboard_map_selected_region"
MAP_TILE_URL = (
    "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/"
    "MapServer/tile/{z}/{y}/{x}"
)
MAP_TILE_ATTRIBUTION = (
    "Tiles &copy; Esri — Sources: Esri, HERE, Garmin, FAO, NOAA, USGS, EPA, NPS"
)
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
LOAD_ERROR = "No se pudieron cargar los pedidos de la base de datos."
SOURCE_LABELS = {
    "database": "Datos de la base de datos",
    "demo": "Datos de ejemplo",
}


def _normalize_selected_dates(selected_dates: object) -> tuple[date, date]:
    if isinstance(selected_dates, date):
        return selected_dates, selected_dates
    if isinstance(selected_dates, (tuple, list)):
        if not selected_dates:
            return DEFAULT_START_DATE, DEFAULT_END_DATE
        start_date = selected_dates[0]
        if not isinstance(start_date, date):
            start_date = MIN_ORDER_DATE
        end_date = (
            selected_dates[1]
            if len(selected_dates) > 1 and isinstance(selected_dates[1], date)
            else start_date
        )
        return start_date, end_date
    raise TypeError("El rango de fechas del dashboard no tiene un formato válido")


@st.cache_resource
def get_db_engine(url: str):
    return create_db_engine(url)


if not DATABASE_URL:
    raise ValueError(
        "DATABASE_URL debe apuntar a PostgreSQL para guardar el estado del dashboard."
    )

db_engine = get_db_engine(DATABASE_URL)


def _assign_alert(shipment_id: str) -> None:
    assignee = st.session_state[f"alert_assignee_{shipment_id}"].strip()
    if assignee:
        update_alert_assignee(shipment_id, assignee, db_engine)
        st.toast("Responsable guardado.", icon=":material/check:")


def _save_alert_note(shipment_id: str) -> None:
    note_key = f"alert_note_{shipment_id}"
    add_alert_note(shipment_id, st.session_state[note_key], db_engine)
    st.session_state[note_key] = ""
    st.toast("Nota guardada en el historial.", icon=":material/check:")


def _transition_alert(
    shipment_id: str,
    action: Literal["acknowledge", "resolve", "reopen"],
) -> None:
    note = st.session_state.get(f"alert_note_{shipment_id}", "")
    transition_alert(shipment_id, action, note, db_engine)
    st.toast("Estado de la alerta actualizado.", icon=":material/check:")


def _apply_filter_preset(filters: dict[str, str]) -> None:
    st.session_state["dashboard_filter_dates"] = (
        date.fromisoformat(filters["start_date"]),
        date.fromisoformat(filters["end_date"]),
    )
    st.session_state["dashboard_filter_risk"] = filters["risk"]
    st.session_state["dashboard_filter_region"] = filters["region"]
    st.session_state["dashboard_filter_search"] = filters["search"]


def _delete_filter_preset(name: str) -> None:
    delete_filter_preset(name, db_engine)
    st.toast(f"Vista «{name}» eliminada.", icon=":material/delete:")


def _filter_table_by_region(region: str) -> None:
    st.session_state["dashboard_filter_region"] = region


st.set_page_config(
    page_title="Torre de control | Smart Supply Chain Risk AI",
    page_icon=":material/local_shipping:",
    layout="wide",
)

try:
    initialize_store(db_engine)
except SQLAlchemyError:
    st.error(
        "No se pudo inicializar el almacenamiento del dashboard en PostgreSQL. "
        "Revisa DATABASE_URL y que la base de datos esté levantada.",
        icon=":material/database:",
    )
    st.stop()


@st.cache_data(ttl=15, max_entries=4, show_spinner=False)
def load_api_health(base_url: str) -> ApiHealth:
    return check_api_health(base_url)


db_info = None
db_error = ""
coordinates: dict[str, tuple[float, float]] = {}
source_is_database = False
region_options = ["Todas"]

if DATABASE_URL:
    try:
        db_info = inspect_database(db_engine)
        if db_info.available:
            coordinates = fetch_region_coordinates(db_engine)
            region_options = ["Todas", *fetch_regions(db_engine)]
            source_is_database = True
        else:
            db_error = db_info.detail or LOAD_ERROR
    except (SQLAlchemyError, ValueError):
        db_error = LOAD_ERROR

if not source_is_database:
    coordinates = {}
    region_options = [
        "Todas",
        *sorted({shipment["region"] for shipment in DEMO_SHIPMENTS}),
    ]

if source_is_database and db_info is not None and db_info.start_date and db_info.end_date:
    min_date, max_date = db_info.start_date, db_info.end_date
elif source_is_database:
    min_date = date.today() - timedelta(days=30)
    max_date = date.today()
else:
    min_date, max_date = MIN_ORDER_DATE, MAX_ORDER_DATE

default_end_date = max_date
default_start_date = min_date if source_is_database else max(
    min_date,
    default_end_date - timedelta(days=29),
)
data_source_label = SOURCE_LABELS["database" if source_is_database else "demo"]


def _feature_display_name(feature: str) -> str:
    labels = {
        "order_timestamp": "Fecha y hora del pedido",
        "order_hour": "Hora del pedido",
        "order_day_of_week": "Día de la semana",
        "order_month": "Mes del pedido",
        "num_items": "Número de líneas",
        "total_quantity": "Cantidad total",
        "total_product_value": "Valor total de los productos",
        "total_discount": "Descuento total",
        "mean_item_discount": "Descuento medio por artículo",
        "unique_product_categories": "Categorías de producto distintas",
    }
    if feature in labels:
        return labels[feature]
    if feature.startswith("category_") and feature.endswith("_items"):
        category_id = feature.removeprefix("category_").removesuffix("_items")
        return f"Unidades de la categoría {category_id}"
    for prefix, label in (
        ("Shipping Mode_", "Modo de envío: "),
        ("Customer Segment_", "Segmento: "),
        ("Market_", "Mercado: "),
        ("Order Region_", "Región: "),
    ):
        if feature.startswith(prefix):
            return f"{label}{feature.removeprefix(prefix)}"
    return feature


previous_default_start = max(min_date, default_end_date - timedelta(days=29))
if "dashboard_filter_dates" in st.session_state:
    previous_dates = st.session_state["dashboard_filter_dates"]
    if (
        source_is_database
        and isinstance(previous_dates, (tuple, list))
        and len(previous_dates) == 2
        and previous_dates[0] == previous_default_start
        and previous_dates[1] == default_end_date
        and previous_default_start > min_date
    ):
        st.session_state["dashboard_filter_dates"] = (
            default_start_date,
            default_end_date,
        )
else:
    st.session_state["dashboard_filter_dates"] = (
        default_start_date,
        default_end_date,
    )
st.session_state.setdefault(MAP_SELECTED_REGION_KEY, None)

with st.sidebar:
    st.markdown("### :material/local_shipping: RISK CONTROL")
    st.caption("SMART SUPPLY CHAIN")
    st.subheader("Filtros", icon=":material/filter_list:")
    st.caption(f"Fuente activa: {data_source_label.lower()}.")
    if db_error:
        st.warning(db_error, icon=":material/database:")

    selected_dates = st.date_input(
        "Rango de fechas",
        min_value=min_date,
        max_value=max_date,
        key="dashboard_filter_dates",
        help="Filtra los indicadores, gráficos y la tabla del resumen.",
    )
    start_date, end_date = _normalize_selected_dates(selected_dates)
    search_query = (
        st.text_input(
            "Buscar pedido",
            key="dashboard_filter_search",
            type="search",
            placeholder="ID, región o estado",
            help="Busca por identificador, región, nivel de riesgo o estado.",
        )
        or ""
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
        "Restablecer filtros",
        icon=":material/filter_alt_off:",
        width="stretch",
        on_click=reset_filter_state,
        args=(st.session_state, default_start_date, default_end_date),
    )
    with st.expander("Vistas guardadas", icon=":material/bookmarks:"):
        saved_presets = list_filter_presets(db_engine)
        if saved_presets:
            selected_preset = st.selectbox(
                "Vista",
                saved_presets,
                format_func=lambda preset: preset.name,
                key="saved_filter_preset",
            )
            preset_columns = st.columns(2)
            preset_columns[0].button(
                "Aplicar",
                key="apply_filter_preset",
                icon=":material/check:",
                width="stretch",
                on_click=_apply_filter_preset,
                args=(selected_preset.filters,),
            )
            preset_columns[1].button(
                "Eliminar",
                key="delete_filter_preset",
                icon=":material/delete:",
                width="stretch",
                on_click=_delete_filter_preset,
                args=(selected_preset.name,),
            )
        else:
            st.caption("Guarda filtros frecuentes para reutilizarlos.")
        with st.form("save_filter_preset_form"):
            preset_name = st.text_input(
                "Nombre de la vista",
                key="new_filter_preset_name",
                max_chars=50,
                placeholder="Ej. Pedidos críticos del norte",
            )
            save_preset_submitted = st.form_submit_button(
                "Guardar filtros actuales",
                key="save_filter_preset",
                icon=":material/bookmark_add:",
                width="stretch",
            )
        if save_preset_submitted:
            if not preset_name.strip():
                st.error("Escribe un nombre antes de guardar la vista.")
            else:
                save_filter_preset(
                    preset_name,
                    {
                        "start_date": start_date.isoformat(),
                        "end_date": end_date.isoformat(),
                        "risk": selected_risk,
                        "region": selected_region,
                        "search": search_query.strip(),
                    },
                    db_engine,
                )
                st.success("Vista guardada en PostgreSQL.")
    st.caption("Las simulaciones no se ven afectadas por estos filtros.")

if source_is_database:
    try:
        filtered_shipments = fetch_shipments(
            db_engine,
            start_date,
            end_date,
            selected_risk,
            selected_region,
        )
        if search_query.strip():
            filtered_shipments = filter_demo_shipments(
                filtered_shipments,
                start_date,
                end_date,
                "Todos",
                "Todas",
                search_query,
            )
    except SQLAlchemyError:
        db_error = LOAD_ERROR
        filtered_shipments = []
else:
    filtered_shipments = filter_demo_shipments(
        DEMO_SHIPMENTS,
        start_date,
        end_date,
        selected_risk,
        selected_region,
        search_query,
    )

summary = summarize_shipments(filtered_shipments)
data_quality = assess_demo_data_quality(
    filtered_shipments if source_is_database else DEMO_SHIPMENTS,
    known_regions=set(coordinates) if source_is_database else None,
)
region_risk = average_risk_by_region(filtered_shipments)
daily_risk = summarize_daily_risk(filtered_shipments)
recent_shipments = sorted(
    filtered_shipments,
    key=lambda shipment: shipment["order_date"],
    reverse=True,
)
priority_shipments = sorted(
    (
        shipment
        for shipment in filtered_shipments
        if shipment["risk"] == "Alto"
    ),
    key=lambda shipment: shipment["probability"],
    reverse=True,
)
alert_shipments = sorted(
    (
        shipment
        for shipment in filtered_shipments
        if shipment["probability"] >= ALERT_THRESHOLD
    ),
    key=lambda shipment: shipment["probability"],
    reverse=True,
)
sync_alerts(alert_shipments, ALERT_THRESHOLD, db_engine)
alert_records = get_alert_records(
    [shipment["shipment_id"] for shipment in alert_shipments],
    db_engine,
)
active_alert_shipments = [
    shipment
    for shipment in alert_shipments
    if alert_records[shipment["shipment_id"]].status != "Resuelta"
]
ranked_shipments = sorted(
    filtered_shipments,
    key=lambda shipment: shipment["probability"],
    reverse=True,
)[:5]
top_risk_shipment = max(
    filtered_shipments,
    key=lambda shipment: shipment["probability"],
    default=None,
)
health = load_api_health(API_BASE_URL)

header_column, status_column = st.columns([2.6, 1], vertical_alignment="center")
with header_column:
    st.caption("OPERACIONES · SMART SUPPLY CHAIN")
    st.title("Torre de control", icon=":material/local_shipping:")
    st.write(
        "Detecta pedidos que requieren atención y revisa su probabilidad de retraso."
    )
with status_column.container(border=True):
    st.caption("ESTADO DEL SERVICIO")
    if health.available:
        st.badge("API conectada", icon=":material/check_circle:", color="green")
    else:
        st.badge("API sin conexión", icon=":material/error:", color="red")
    st.badge(
        "Modelo: se valida al simular",
        icon=":material/model_training:",
        color="blue",
    )
    if not health.available:
        st.caption(health.detail)
    if st.button(
        "Actualizar",
        icon=":material/refresh:",
        width="stretch",
        key="refresh_api_health",
    ):
        load_api_health.clear()
        st.rerun()
    st.link_button(
        "Documentación API",
        "http://127.0.0.1:8000/docs",
        icon=":material/open_in_new:",
        width="stretch",
    )

st.markdown(
    """
    <style>
    div[role="tablist"][data-orientation="horizontal"] {
        display: grid;
        grid-template-columns: repeat(4, minmax(0, 1fr));
        gap: 0.45rem;
        border: 1px solid rgba(148, 163, 184, 0.14);
        border-radius: 1rem;
        background: var(--secondary-background-color);
        padding: 0.4rem;
        margin: 0.25rem 0 1.25rem;
    }
    div[role="tablist"][data-orientation="horizontal"] [role="tab"] {
        display: flex;
        justify-content: center;
        border: 1px solid transparent;
        border-radius: 0.75rem;
        background: transparent;
        color: var(--text-color);
        font-weight: 600;
        padding: 0.7rem 0.9rem;
        transition: background-color 140ms ease, border-color 140ms ease;
    }
    div[role="tablist"][data-orientation="horizontal"] [role="tab"] p {
        margin: 0;
        text-align: center;
    }
    div[role="tablist"][data-orientation="horizontal"] [role="tab"]:hover {
        background: rgba(96, 165, 250, 0.12);
        border-color: rgba(96, 165, 250, 0.35);
    }
    div[role="tablist"][data-orientation="horizontal"] [role="tab"][aria-selected="true"] {
        background: var(--background-color);
        border-color: rgba(96, 165, 250, 0.45);
        box-shadow: inset 0 -3px 0 #60A5FA;
    }
    div[role="tablist"][data-orientation="horizontal"] [role="tab"]:focus-visible {
        outline: 3px solid var(--primary-color);
        outline-offset: 2px;
    }
    div[role="tablist"][data-orientation="horizontal"] .react-aria-SelectionIndicator {
        display: none;
    }
    @media (max-width: 700px) {
        div[role="tablist"][data-orientation="horizontal"] {
            grid-template-columns: repeat(2, minmax(0, 1fr));
        }
        div[role="tablist"][data-orientation="horizontal"] [role="tab"] {
            padding: 0.65rem 0.5rem;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

control_tab, alert_tab, analysis_tab, prediction_tab = st.tabs(
    [
        "🏠 Centro de control",
        "🔔 Gestión de alertas",
        "📊 Análisis de riesgo",
        "🧪 Simular pedido",
    ],
    width="stretch",
    key="dashboard_tabs",
    on_change="rerun",
)

with control_tab:
    st.badge(
        f"{data_source_label} · no es un panel en tiempo real",
        icon=":material/database:" if source_is_database else ":material/science:",
        color="blue",
    )
    st.caption(
        f"Periodo {start_date:%d/%m/%Y} – {end_date:%d/%m/%Y} · "
        f"Riesgo {selected_risk} · Región {selected_region}"
    )

    with st.container(horizontal=True):
        st.metric(
            "Pedidos analizados",
            f"{summary['shipments']}",
            help="Pedidos que coinciden con los filtros.",
            border=True,
        )
        st.metric(
            "Riesgo alto",
            f"{summary['high_risk']}",
            help="Pedidos que requieren revisión prioritaria.",
            border=True,
        )
        st.metric(
            "Probabilidad media",
            (
                f"{summary['average_probability']:.0%}"
                if summary["shipments"]
                else "—"
            ),
            help="Media de las probabilidades del conjunto filtrado.",
            border=True,
        )
        st.metric(
            "Regiones críticas",
            f"{summary['critical_regions']}",
            help="Regiones con una probabilidad media igual o superior al 60%.",
            border=True,
        )

    api_recorded = sum(
        1
        for shipment in filtered_shipments
        if shipment["status"] == API_RECORDED_STATUS
    )
    st.caption(
        f"Origen de los pedidos filtrados: {api_recorded} registrados por la API "
        f"(/ingest) y {len(filtered_shipments) - api_recorded} de la muestra "
        "histórica inicial."
    )

    if not filtered_shipments:
        st.info(
            "No hay pedidos que coincidan. Amplía las fechas, cambia los filtros "
            "o prueba otra búsqueda.",
            icon=":material/search_off:",
        )

    alert_column, focus_column, ranking_column = st.columns([1, 1.8, 1])
    with alert_column.container(border=True):
        st.subheader("Alertas y señales", icon=":material/notifications_active:")
        if active_alert_shipments:
            for shipment in active_alert_shipments[:3]:
                st.markdown(
                    f"**{shipment['shipment_id']}** · {shipment['region']}"
                )
                st.badge(
                    f"{shipment['probability']:.0%} · supera el 60%",
                    icon=":material/priority_high:",
                    color="red",
                )
                st.caption(
                    f"{shipment['order_date']:%d/%m/%Y} · {shipment['status']}"
                )
                st.space("small")
        elif alert_shipments:
            st.success("Todos los avisos que superan el umbral están resueltos.")
        elif filtered_shipments:
            st.success("Ningún pedido supera el umbral del 60%.")
        else:
            st.caption("No hay señales para los filtros seleccionados.")
        st.caption("Umbral preventivo aplicado a los pedidos visibles.")

    with focus_column.container(border=True):
        st.caption("PEDIDO CON MAYOR PROBABILIDAD")
        if top_risk_shipment:
            st.subheader(
                f"{top_risk_shipment['shipment_id']} · {top_risk_shipment['region']}",
                icon=":material/local_shipping:",
            )
            st.metric(
                "Probabilidad estimada de retraso",
                f"{top_risk_shipment['probability']:.0%}",
                help="Estimación del registro; no indica un retraso confirmado.",
                border=True,
            )
            st.progress(
                top_risk_shipment["probability"],
                text=f"Nivel registrado: {top_risk_shipment['risk']}",
            )
            with st.container(horizontal=True, vertical_alignment="center"):
                st.badge(
                    top_risk_shipment["risk"],
                    icon=":material/priority_high:",
                    color="red"
                    if top_risk_shipment["risk"] == "Alto"
                    else "orange"
                    if top_risk_shipment["risk"] == "Medio"
                    else "green",
                )
                st.caption(
                    f"{top_risk_shipment['order_date']:%d/%m/%Y} · "
                    f"{top_risk_shipment['status']}"
                )
            st.caption(
                "Pedido que ocupa el primer lugar entre los registros filtrados."
            )
        else:
            st.info("Ajusta los filtros para destacar un pedido.")

    with ranking_column.container(border=True):
        st.subheader("Riesgo por pedido", icon=":material/psychology:")
        st.caption("Registros visibles ordenados por probabilidad.")
        if ranked_shipments:
            for shipment in ranked_shipments:
                st.markdown(
                    f"**{shipment['shipment_id']}** · {shipment['probability']:.0%}"
                )
                st.progress(shipment["probability"])
                st.caption(f"{shipment['region']} · {shipment['risk']}")
        else:
            st.caption("Sin pedidos para mostrar.")

with alert_tab:
    st.badge(
        f"Alertas · umbral preventivo 60% · {data_source_label.lower()}",
        icon=":material/notifications_active:",
        color="blue",
    )
    st.subheader("Gestión de alertas", icon=":material/notifications_active:")
    st.caption(
        "Asigna responsables, registra notas y lleva cada aviso hasta su "
        "resolución. El historial y el estado compartido se guardan en PostgreSQL."
    )
    st.caption(
        f"Vista actual · {len(alert_shipments)} avisos · "
        f"{len(active_alert_shipments)} requieren atención · "
        f"{start_date:%d/%m/%Y} – {end_date:%d/%m/%Y}"
    )

    assigned_count = sum(
        record.status == "Asignada" for record in alert_records.values()
    )
    pending_count = sum(
        record.status == "Pendiente" for record in alert_records.values()
    )
    in_progress_count = sum(
        record.status == "En curso" for record in alert_records.values()
    )
    resolved_count = sum(
        record.status == "Resuelta" for record in alert_records.values()
    )
    with st.container(horizontal=True):
        st.metric(
            "Pendientes",
            pending_count,
            border=True,
        )
        st.metric("Asignadas", assigned_count, border=True)
        st.metric("En curso", in_progress_count, border=True)
        st.metric("Resueltas", resolved_count, border=True)

    if active_alert_shipments:
        st.warning(
            f"{len(active_alert_shipments)} avisos necesitan seguimiento.",
            icon=":material/priority_high:",
        )
    elif alert_shipments:
        st.success("Todos los avisos visibles están resueltos.")
    elif filtered_shipments:
        st.success("No hay avisos que superen el umbral con estos filtros.")
    else:
        st.info(
            "No hay pedidos para los filtros seleccionados. Ajusta el rango, "
            "la región o el nivel de riesgo desde el panel lateral."
        )

    if alert_shipments:
        alert_columns = st.columns(2)
        for index, shipment in enumerate(alert_shipments):
            shipment_id = shipment["shipment_id"]
            alert_record = alert_records[shipment_id]
            with alert_columns[index % len(alert_columns)].container(border=True):
                st.markdown(f"**{shipment_id} · {shipment['region']}**")
                st.badge(
                    f"{alert_record.status} · {shipment['probability']:.0%}",
                    icon=(
                        ":material/check_circle:"
                        if alert_record.status == "Resuelta"
                        else ":material/priority_high:"
                    ),
                    color="green" if alert_record.status == "Resuelta" else "red",
                )
                st.caption(
                    f"{shipment['order_date']:%d/%m/%Y} · {shipment['status']}"
                )
                st.caption(f"Responsable: {alert_record.assignee or 'Sin asignar'}")
                assignee = st.text_input(
                    "Responsable",
                    value=alert_record.assignee,
                    key=f"alert_assignee_{shipment_id}",
                    placeholder="Nombre o equipo",
                )
                st.button(
                    "Guardar responsable",
                    key=f"assign_alert_{shipment_id}",
                    icon=":material/person_check:",
                    width="stretch",
                    disabled=not assignee.strip(),
                    on_click=_assign_alert,
                    args=(shipment_id,),
                )
                note = st.text_area(
                    "Nota operativa",
                    key=f"alert_note_{shipment_id}",
                    max_chars=1000,
                    height=80,
                    placeholder="Añade contexto o el siguiente paso acordado.",
                )
                st.button(
                    "Guardar nota",
                    key=f"save_alert_note_{shipment_id}",
                    icon=":material/note_add:",
                    width="stretch",
                    disabled=not note.strip(),
                    on_click=_save_alert_note,
                    args=(shipment_id,),
                )
                if alert_record.acknowledged_at:
                    acknowledged_time = datetime.fromisoformat(
                        alert_record.acknowledged_at
                    ).astimezone()
                    st.caption(
                        f"Reconocida: {acknowledged_time:%d/%m/%Y %H:%M}"
                    )
                if alert_record.resolved_at:
                    resolved_time = datetime.fromisoformat(
                        alert_record.resolved_at
                    ).astimezone()
                    st.caption(f"Resuelta: {resolved_time:%d/%m/%Y %H:%M}")

                with st.expander("Siguiente paso sugerido"):
                    for suggestion in suggested_demo_actions(shipment):
                        st.markdown(f"- {suggestion}")
                    st.caption(
                        "Sugerencia orientativa basada en reglas y en los datos "
                        "del pedido; no ejecuta acciones automáticamente."
                    )

                if alert_record.status == "Resuelta":
                    st.button(
                        "Reabrir alerta",
                        key=f"reopen_alert_{shipment_id}",
                        icon=":material/replay:",
                        width="stretch",
                        on_click=_transition_alert,
                        args=(shipment_id, "reopen"),
                    )
                elif alert_record.status == "En curso":
                    st.button(
                        "Resolver alerta",
                        key=f"resolve_alert_{shipment_id}",
                        icon=":material/task_alt:",
                        width="stretch",
                        on_click=_transition_alert,
                        args=(shipment_id, "resolve"),
                    )
                else:
                    st.button(
                        "Reconocer alerta",
                        key=f"acknowledge_alert_{shipment_id}",
                        icon=":material/done:",
                        width="stretch",
                        on_click=_transition_alert,
                        args=(shipment_id, "acknowledge"),
                    )

                with st.expander("Historial de atención"):
                    history = get_alert_history(shipment_id, db_engine)
                    if history:
                        for event in history:
                            event_time = datetime.fromisoformat(
                                event.created_at
                            ).astimezone()
                            st.caption(
                                f"{event.action} · {event_time:%d/%m/%Y %H:%M} · "
                                f"{event.actor}"
                            )
                            if event.note:
                                st.text(event.note)
                    else:
                        st.caption("Aún no hay cambios registrados.")

with analysis_tab:
    st.badge(
        data_source_label,
        icon=":material/database:" if source_is_database else ":material/science:",
        color="blue",
    )
    st.caption(
        "Los indicadores y gráficos resumen los pedidos de la fuente activa; "
        "no se actualizan en tiempo real."
    )
    search_summary = f" · Búsqueda: {search_query}" if search_query else ""
    st.caption(
        f"Periodo: {start_date:%d/%m/%Y} – {end_date:%d/%m/%Y} · "
        f"Riesgo: {selected_risk} · Región: {selected_region}{search_summary}"
    )

    with st.expander(
        "Calidad y frescura de los datos",
        icon=":material/health_and_safety:",
    ):
        quality_columns = st.columns(4)
        quality_columns[0].metric("Registros", data_quality["records"])
        quality_columns[1].metric("IDs duplicados", data_quality["duplicate_ids"])
        quality_columns[2].metric(
            "Probabilidades inválidas",
            data_quality["invalid_probabilities"],
        )
        quality_columns[3].metric(
            "Regiones sin referencia",
            data_quality["unknown_regions"],
        )
        st.caption(
            f"Campos vacíos: {data_quality['missing_fields']} · "
            f"Etiquetas de riesgo inválidas: {data_quality['invalid_risk_labels']}"
        )
        st.badge(
            "Sin sincronización en tiempo real",
            icon=":material/warning:",
            color="orange",
        )
        if source_is_database:
            st.caption(
                "Los datos se consultan a la base de datos al cargar la vista. "
                "La fecha del pedido no representa la fecha de ingestión o de "
                "actualización."
            )
        else:
            st.caption(
                "La frescura de fuentes reales no está disponible: el dashboard usa "
                "datos estáticos de ejemplo. La fecha del pedido no representa la "
                "fecha de ingestión o de actualización."
            )

    st.subheader("Comparación con el periodo anterior", icon=":material/compare_arrows:")
    previous_start_date, previous_end_date = previous_period_range(
        start_date,
        end_date,
    )
    st.caption(
        f"Periodo anterior: {previous_start_date:%d/%m/%Y} – "
        f"{previous_end_date:%d/%m/%Y}. Comparación entre los registros de la "
        "fuente activa."
    )
    if search_query:
        st.info(
            "Para comparar periodos, limpia la búsqueda por pedido. "
            "La búsqueda de un ID no tiene equivalente en el periodo anterior."
        )
    else:
        if source_is_database:
            current_period_shipments = filtered_shipments
            try:
                previous_period_shipments = fetch_shipments(
                    db_engine,
                    previous_start_date,
                    previous_end_date,
                    selected_risk,
                    selected_region,
                )
            except SQLAlchemyError:
                previous_period_shipments = []
        else:
            current_period_shipments = filter_demo_shipments(
                DEMO_SHIPMENTS,
                start_date,
                end_date,
                selected_risk,
                selected_region,
            )
            previous_period_shipments = filter_demo_shipments(
                DEMO_SHIPMENTS,
                previous_start_date,
                previous_end_date,
                selected_risk,
                selected_region,
            )
        if current_period_shipments and previous_period_shipments:
            current_period_summary = summarize_shipments(
                current_period_shipments
            )
            previous_period_summary = summarize_shipments(
                previous_period_shipments
            )
            comparison_columns = st.columns(3)
            with comparison_columns[0]:
                st.metric(
                    "Pedidos",
                    current_period_summary["shipments"],
                    delta=(
                        f"{current_period_summary['shipments'] - previous_period_summary['shipments']:+d} "
                        "vs. periodo anterior"
                    ),
                    help="La variación compara dos periodos contiguos de igual duración.",
                    border=True,
                )
            with comparison_columns[1]:
                st.metric(
                    "Pedidos de riesgo alto",
                    current_period_summary["high_risk"],
                    delta=(
                        f"{current_period_summary['high_risk'] - previous_period_summary['high_risk']:+d} "
                        "vs. periodo anterior"
                    ),
                    delta_color="inverse",
                    border=True,
                )
            with comparison_columns[2]:
                probability_change = (
                    current_period_summary["average_probability"]
                    - previous_period_summary["average_probability"]
                )
                st.metric(
                    "Probabilidad media",
                    f"{current_period_summary['average_probability']:.0%}",
                    delta=f"{probability_change * 100:+.1f} pp",
                    delta_color="inverse",
                    border=True,
                )
            group_label = st.selectbox(
                "Desglosar comparación por",
                ("Estado", "Región"),
                key="comparison_breakdown_by",
            )
            group_key: Literal["region", "status"] = (
                "region" if group_label == "Región" else "status"
            )
            group_comparison = compare_demo_groups(
                current_period_shipments,
                previous_period_shipments,
                group_key,
            )
            st.dataframe(
                [
                    {
                        "Categoría": row["group"],
                        "Pedidos actuales": row["current_shipments"],
                        "Pedidos anteriores": row["previous_shipments"],
                        "Variación pedidos": row["shipment_delta"],
                        "Riesgo alto actual": row["current_high_risk"],
                        "Riesgo alto anterior": row["previous_high_risk"],
                        "Variación riesgo alto": row["high_risk_delta"],
                        "Prob. media actual": row["current_average_probability"],
                        "Prob. media anterior": row["previous_average_probability"],
                    }
                    for row in group_comparison
                ],
                column_config={
                    "Prob. media actual": st.column_config.NumberColumn(
                        format="percent",
                    ),
                    "Prob. media anterior": st.column_config.NumberColumn(
                        format="percent",
                    ),
                },
                hide_index=True,
                width="stretch",
                alt=f"Comparación de pedidos por {group_label.lower()}.",
            )
            st.caption(
                "Las categorías sin registros en uno de los periodos muestran cero "
                "pedidos y no disponen de una probabilidad media comparable."
            )
        else:
            st.info(
                "No hay pedidos en ambos periodos para los filtros seleccionados; "
                "no se muestra una variación."
            )

    st.subheader("Actividad y riesgo", icon=":material/analytics:")
    trend_column, region_column = st.columns([1.3, 1])
    with trend_column.container(border=True):
        st.markdown("**Probabilidad media diaria**")
        trend_data = [
            {
                **day,
                "order_date": f"{day['order_date'].isoformat()}T00:00:00Z",
            }
            for day in daily_risk
        ]
        if daily_risk:
            trend_chart = (
                alt.Chart(alt.Data(values=trend_data))
                .mark_line(
                    color="#60A5FA",
                    point=alt.OverlayMarkDef(
                        filled=True,
                        fill="#151D2E",
                        size=70,
                        stroke="#60A5FA",
                        strokeWidth=2,
                    ),
                    strokeWidth=3,
                )
                .encode(
                    x=alt.X(
                        "order_date:T",
                        title="Fecha",
                        axis=alt.Axis(
                            format="%d %b",
                            labelAngle=-30,
                            tickCount=8,
                        ),
                    ),
                    y=alt.Y(
                        "average_probability:Q",
                        title="Probabilidad media",
                        scale=alt.Scale(domain=[0, 1]),
                        axis=alt.Axis(format=".0%", tickCount=5),
                    ),
                    tooltip=[
                        alt.Tooltip("order_date:T", title="Fecha", format="%d/%m/%Y"),
                        alt.Tooltip(
                            "average_probability:Q",
                            title="Probabilidad media",
                            format=".1%",
                        ),
                        alt.Tooltip("shipments:Q", title="Pedidos"),
                    ],
                )
                .properties(height=240)
            )
            st.altair_chart(
                trend_chart,
                width="stretch",
                alt="Probabilidad media diaria de retraso de los pedidos visibles.",
            )
        else:
            st.info("No hay datos para mostrar con los filtros seleccionados.")
        st.caption("Cada punto resume los pedidos visibles de esa fecha.")

    with region_column.container(border=True):
        st.markdown("**Probabilidad media por región**")
        if region_risk:
            chart_data = [
                {"region": region, "probability": probability}
                for region, probability in region_risk.items()
            ]
            risk_chart = (
                alt.Chart(alt.Data(values=chart_data))
                .mark_bar(cornerRadiusEnd=5)
                .encode(
                    x=alt.X(
                        "probability:Q",
                        title="Probabilidad media",
                        scale=alt.Scale(domain=[0, 1]),
                        axis=alt.Axis(format=".0%", tickCount=6),
                    ),
                    y=alt.Y("region:N", title=None, sort="-x"),
                    color=alt.Color(
                        "probability:Q",
                        scale=alt.Scale(
                            domain=[0, 0.6, 1],
                            range=["#34D399", "#FBBF24", "#FB7185"],
                        ),
                        legend=None,
                    ),
                    tooltip=[
                        alt.Tooltip("region:N", title="Región"),
                        alt.Tooltip(
                            "probability:Q",
                            title="Probabilidad media",
                            format=".1%",
                        ),
                    ],
                )
                .properties(height=max(160, len(chart_data) * 44))
            )
            st.altair_chart(
                risk_chart,
                width="stretch",
                alt="Probabilidad media de retraso por región, con mayor riesgo en rojo.",
            )
        else:
            st.info("No hay datos para mostrar con los filtros seleccionados.")
        st.caption("Verde: bajo · ámbar: vigilancia · rojo: atención prioritaria.")

    st.subheader("Mapa de pedidos", icon=":material/map:")
    with st.container(border=True):
        map_shipments = filtered_shipments
        map_points = demo_map_points(
            map_shipments,
            coordinates if source_is_database else None,
        )
        if map_points:
            region_points = {point["region"]: point for point in map_points}
            visible_regions = set(region_points)
            selected_map_region = st.session_state[MAP_SELECTED_REGION_KEY]
            if selected_region in visible_regions:
                selected_map_region = selected_region
            elif selected_map_region not in visible_regions:
                selected_map_region = None
                st.session_state[MAP_SELECTED_REGION_KEY] = None

            if selected_map_region:
                selected_point = region_points[selected_map_region]
                latitude, longitude = selected_point["lat"], selected_point["lon"]
                zoom = 5
                focus_label = selected_map_region
            else:
                latitude, longitude, zoom = 20, 0, 2
                focus_label = "todas las regiones"
            folium_map = folium.Map(
                location=(latitude, longitude),
                zoom_start=zoom,
                tiles=MAP_TILE_URL,
                attr=MAP_TILE_ATTRIBUTION,
                control_scale=True,
                scrollWheelZoom=True,
            )
            marker_cluster = MarkerCluster(
                name="Pedidos",
                showCoverageOnHover=False,
                zoomToBoundsOnClick=True,
                spiderfyOnMaxZoom=True,
            ).add_to(folium_map)
            for shipment in map_shipments:
                point = region_points.get(shipment["region"])
                if point is None:
                    continue
                marker_color = (
                    "red"
                    if shipment["probability"] >= ALERT_THRESHOLD
                    else "orange"
                    if shipment["probability"] >= 0.4
                    else "green"
                )
                popup_html = (
                    f"<b>{escape(shipment['shipment_id'])}</b><br/>"
                    f"{escape(shipment['region'])}<br/>"
                    f"Referencia aproximada: {escape(point['city'])}<br/>"
                    f"Riesgo: {escape(shipment['risk'])} · "
                    f"{shipment['probability']:.0%}<br/>"
                    f"Estado: {escape(shipment['status'])}<br/>"
                    f"Fecha: {shipment['order_date']:%d/%m/%Y}"
                )
                folium.Marker(
                    location=(point["lat"], point["lon"]),
                    tooltip=(
                        f"{shipment['shipment_id']} · {shipment['region']} · "
                        f"{shipment['probability']:.0%}"
                    ),
                    popup=folium.Popup(popup_html, max_width=300),
                    icon=folium.Icon(color=marker_color, icon="info-sign"),
                ).add_to(marker_cluster)

            shipment_word = "pedido" if len(map_shipments) == 1 else "pedidos"
            region_word = "región" if len(map_points) == 1 else "regiones"
            st.caption(
                f"Vista: {focus_label} · {len(map_shipments)} {shipment_word} "
                f"en {len(map_points)} {region_word}. Acerca o aleja el mapa para "
                "agrupar los pedidos cercanos; selecciona un marcador para ver su ficha."
            )
            with st.container(horizontal=True):
                st.badge("Probabilidad alta · ≥60%", color="red")
                st.badge("Probabilidad media · 40–59%", color="orange")
                st.badge("Probabilidad baja · <40%", color="green")
            map_result = None
            if analysis_tab.open:
                map_result = st_folium(
                    folium_map,
                    height=430,
                    use_container_width=True,
                    key=f"shipment-map-{selected_region.casefold()}",
                    returned_objects=["last_object_clicked"],
                )
            clicked_object = (
                map_result.get("last_object_clicked")
                if isinstance(map_result, dict)
                else None
            )
            if isinstance(clicked_object, dict):
                clicked_latitude = clicked_object.get("lat")
                clicked_longitude = clicked_object.get("lng")
                if isinstance(clicked_latitude, (int, float)) and isinstance(
                    clicked_longitude, (int, float)
                ):
                    clicked_region = demo_map_region_at(
                        float(clicked_latitude),
                        float(clicked_longitude),
                        map_points,
                    )
                    if clicked_region:
                        st.session_state[MAP_SELECTED_REGION_KEY] = clicked_region

            detail_region = (
                selected_region
                if selected_region != "Todas"
                else st.session_state[MAP_SELECTED_REGION_KEY]
            )
            if detail_region in visible_regions:
                region_shipments = [
                    shipment
                    for shipment in map_shipments
                    if shipment["region"] == detail_region
                ]
                detail_point = region_points[detail_region]
                st.divider()
                st.markdown(f"#### {detail_region} · Detalle de la zona")
                st.caption(
                    f"Coordenada representativa de {detail_point['city']}; "
                    "no corresponde a una dirección o posición GPS del pedido."
                )
                detail_summary = summarize_shipments(region_shipments)
                detail_columns = st.columns(3)
                detail_columns[0].metric(
                    "Pedidos en la zona",
                    detail_summary["shipments"],
                )
                detail_columns[1].metric(
                    "Riesgo alto",
                    detail_summary["high_risk"],
                )
                detail_columns[2].metric(
                    "Probabilidad media",
                    f"{detail_summary['average_probability']:.0%}",
                )
                st.dataframe(
                    [
                        {
                            "ID": shipment["shipment_id"],
                            "Fecha": shipment["order_date"],
                            "Riesgo": shipment["risk"],
                            "Probabilidad": shipment["probability"],
                            "Estado": shipment["status"],
                        }
                        for shipment in region_shipments
                    ],
                    column_config={
                        "Fecha": st.column_config.DateColumn(
                            "Fecha",
                            format="DD/MM/YYYY",
                        ),
                        "Probabilidad": st.column_config.NumberColumn(
                            "Probabilidad",
                            format="percent",
                        ),
                    },
                    hide_index=True,
                    width="stretch",
                    alt=f"Pedidos de la región {detail_region}.",
                )
                st.button(
                    "Filtrar la tabla por esta región",
                    key=f"filter_map_region_{detail_region.casefold()}",
                    icon=":material/filter_alt:",
                    on_click=_filter_table_by_region,
                    args=(detail_region,),
                )
            st.caption(
                "Las ciudades son referencias geográficas aproximadas, no "
                "ubicaciones exactas de cada envío."
            )
        else:
            st.info(
                "No hay pedidos para mostrar en el mapa con los filtros actuales.",
                icon=":material/map:",
            )

    st.subheader("Seguimiento de pedidos", icon=":material/assignment:")
    with st.container(border=True):
        st.markdown("**Cola de atención prioritaria**")
        priority_shipments = sorted(
            (
                shipment
                for shipment in filtered_shipments
                if shipment["risk"] == "Alto"
            ),
            key=lambda shipment: shipment["probability"],
            reverse=True,
        )
        if priority_shipments:
            for index, shipment in enumerate(priority_shipments):
                if index:
                    st.space("small")
                with st.container(horizontal=True, vertical_alignment="center"):
                    st.markdown(
                        f"**{shipment['shipment_id']}** · {shipment['region']}"
                    )
                    st.badge(
                        f"{shipment['probability']:.0%} de probabilidad",
                        icon=":material/priority_high:",
                        color="red",
                    )
                    st.caption(
                        f"{shipment['order_date']:%d/%m/%Y} · {shipment['status']}"
                    )
        else:
            st.caption(
                "No hay pedidos de riesgo alto que necesiten atención con estos filtros."
            )
        st.caption("Ordenados de mayor a menor probabilidad.")

    with st.container(border=True):
        st.subheader("Envíos recientes", icon=":material/local_shipping:")
        with st.container(horizontal=True, vertical_alignment="center"):
            shipment_count = len(filtered_shipments)
            shipment_label = (
                "pedido coincide"
                if shipment_count == 1
                else "pedidos coinciden"
            )
            st.caption(
                f"{shipment_count} {shipment_label} con los filtros actuales."
            )
            if filtered_shipments:
                st.download_button(
                    "Descargar CSV",
                    data=demo_shipments_csv(recent_shipments),
                    file_name="pedidos_filtrados.csv",
                    mime="text/csv",
                    icon=":material/download:",
                    on_click="ignore",
                    key="download_filtered_shipments",
                )
                st.download_button(
                    "Descargar informe",
                    data=demo_operational_report(
                        recent_shipments,
                        start_date,
                        end_date,
                        selected_risk,
                        selected_region,
                        search_query.strip(),
                        {
                            shipment_id: (record.status, record.assignee)
                            for shipment_id, record in alert_records.items()
                        },
                        data_note=(
                            "Datos consultados en la base de datos; no se "
                            "actualizan en tiempo real."
                            if source_is_database
                            else "Datos demostrativos; no representan pedidos "
                            "reales ni histórico real."
                        ),
                    ),
                    file_name=(
                        "informe_operativo.md"
                        if source_is_database
                        else "informe_operativo_demo.md"
                    ),
                    mime="text/markdown",
                    icon=":material/description:",
                    on_click="ignore",
                    key="download_operational_report",
                )
        if filtered_shipments:
            shipment_rows = [
                {
                    "ID": shipment["shipment_id"],
                    "Fecha": shipment["order_date"],
                    "Región": shipment["region"],
                    "Riesgo": shipment["risk"],
                    "Probabilidad": shipment["probability"],
                    "Origen": shipment_origin(shipment["status"]),
                    "Estado": shipment["status"],
                }
                for shipment in recent_shipments
            ]
            st.dataframe(
                shipment_rows,
                column_config={
                    "Fecha": st.column_config.DateColumn(
                        "Fecha",
                        format="DD/MM/YYYY",
                    ),
                    "Probabilidad": st.column_config.NumberColumn(
                        "Probabilidad",
                        format="percent",
                    ),
                },
                hide_index=True,
                width="stretch",
                alt="Envíos que coinciden con los filtros seleccionados.",
            )
        else:
            st.button(
                "Restablecer filtros",
                icon=":material/filter_alt_off:",
                key="empty_state_reset_filters",
                on_click=reset_filter_state,
                args=(st.session_state, default_start_date, default_end_date),
            )

with prediction_tab:
    st.subheader("Simular un pedido", icon=":material/online_prediction:")
    st.write(
        "Introduce los datos del pedido para consultar una estimación del modelo. "
        "El aviso es preventivo: no confirma que vaya a producirse un retraso."
    )

    shipment_payload = create_demo_shipment_payload()
    with st.container(border=True):
        st.markdown("**Preparación del pedido**")
        st.caption(
            "Los campos se actualizan al instante. La predicción solo se solicita "
            "al pulsar el botón."
        )
        item_count = st.slider(
            "Número de líneas del pedido",
            min_value=1,
            max_value=5,
            value=2,
            key="prediction_item_count",
            help="Cada línea incluye categoría, precio, cantidad y descuento.",
        )

    with st.container(border=True):
        st.markdown("**Datos generales**")
        order_columns = st.columns(3)
        with order_columns[0]:
            order_date = st.date_input(
                "Fecha del pedido",
                value=date.today(),
                key="prediction_order_date",
            )
            shipping_mode = st.selectbox(
                "Modo de envío",
                SHIPPING_MODES,
                key="prediction_shipping_mode",
                format_func=SHIPPING_MODE_LABELS.__getitem__,
            )
        with order_columns[1]:
            customer_segment = st.selectbox(
                "Segmento de cliente",
                CUSTOMER_SEGMENTS,
                key="prediction_customer_segment",
                format_func=CUSTOMER_SEGMENT_LABELS.__getitem__,
            )
            market = st.selectbox(
                "Mercado",
                MARKETS,
                key="prediction_market",
                format_func=MARKET_LABELS.__getitem__,
            )
        with order_columns[2]:
            order_region = st.selectbox(
                "Región del pedido",
                ORDER_REGIONS,
                key="prediction_order_region",
                format_func=ORDER_REGION_LABELS.__getitem__,
            )

    st.markdown("#### Líneas del pedido")
    items = []
    for index in range(item_count):
        sample_item = shipment_payload["order_items"][
            index % len(shipment_payload["order_items"])
        ]
        with st.container(border=True):
            st.markdown(f"**Línea {index + 1}**")
            item_columns = st.columns(4)
            with item_columns[0]:
                product_category_id = st.number_input(
                    f"Categoría · línea {index + 1}",
                    min_value=1,
                    max_value=100,
                    value=sample_item["product_category_id"],
                    key=f"category_{index}",
                )
            with item_columns[1]:
                product_price = st.number_input(
                    f"Precio unitario · línea {index + 1}",
                    min_value=1.0,
                    max_value=500.0,
                    value=sample_item["product_price"],
                    key=f"price_{index}",
                )
            with item_columns[2]:
                order_item_quantity = st.number_input(
                    f"Cantidad · línea {index + 1}",
                    min_value=1,
                    max_value=20,
                    value=sample_item["order_item_quantity"],
                    key=f"qty_{index}",
                )
            with item_columns[3]:
                order_item_discount = st.number_input(
                    f"Descuento · línea {index + 1}",
                    min_value=0.0,
                    max_value=100.0,
                    value=sample_item["order_item_discount"],
                    key=f"discount_{index}",
                    help="Usa la unidad de descuento definida por el modelo.",
                )
        items.append(
            {
                "product_category_id": product_category_id,
                "product_price": product_price,
                "order_item_quantity": order_item_quantity,
                "order_item_discount": order_item_discount,
            }
        )

    submitted = st.button(
        "Calcular aviso preventivo",
        type="primary",
        icon=":material/online_prediction:",
        width="stretch",
        key="submit_prediction",
    )

    if submitted:
        payload = {
            "order_date": f"{order_date.isoformat()}T10:00:00",
            "shipping_mode": shipping_mode,
            "customer_segment": customer_segment,
            "market": market,
            "order_region": order_region,
            "order_items": items,
        }
        with st.spinner("Consultando el servicio de predicción..."):
            prediction = predict_shipment(API_BASE_URL, payload)
        st.session_state["dashboard_last_prediction"] = {
            "available": prediction.available,
            "detail": prediction.detail,
            "data": prediction.data,
            "created_at": datetime.now().astimezone().strftime("%d/%m/%Y %H:%M"),
            "order_summary": (
                f"{len(items)} líneas · "
                f"{ORDER_REGION_LABELS[order_region]} · "
                f"{SHIPPING_MODE_LABELS[shipping_mode]}"
            ),
        }

    last_prediction = st.session_state.get("dashboard_last_prediction")
    if last_prediction:
        with st.container(border=True):
            st.subheader("Resultado de la última simulación")
            st.caption(
                f"{last_prediction['created_at']} · {last_prediction['order_summary']}. "
                "El resultado corresponde al último pedido enviado."
            )
            if not last_prediction["available"] or last_prediction["data"] is None:
                st.error(last_prediction["detail"], icon=":material/error:")
            else:
                data = last_prediction["data"]
                st.metric(
                    "Probabilidad estimada de retraso",
                    f"{data['delay_probability']:.1%}",
                    help="Es una estimación del modelo, no una confirmación de retraso.",
                    border=True,
                )
                if data["delay_risk"]:
                    st.warning(
                        "Se activa el aviso preventivo con el umbral actual.",
                        icon=":material/warning:",
                    )
                else:
                    st.success(
                        "No se activa el aviso preventivo con el umbral actual.",
                        icon=":material/check_circle:",
                    )
                st.caption(
                    f"Umbral aplicado: {data['threshold']:.0%}. "
                    f"{data['interpretation']}"
                )
                with st.expander("Factores que más influyeron"):
                    contributions = data.get("feature_contributions") or []
                    if contributions:
                        st.caption(
                            "Contribuciones SHAP a la puntuación del modelo en "
                            "escala log-odds: no son porcentajes ni causas."
                        )
                        for item in contributions:
                            contribution = item["contribution"]
                            direction = (
                                "eleva el riesgo"
                                if contribution > 0
                                else "reduce el riesgo"
                                if contribution < 0
                                else "sin efecto direccional"
                            )
                            st.markdown(
                                f"- **{_feature_display_name(item['feature'])}**: "
                                f"{direction} (`{contribution:+.3f}`)"
                            )
                    else:
                        st.info(
                            "El servicio de predicción no devolvió atribuciones "
                            "para este modelo."
                        )
            if st.button(
                "Limpiar resultado",
                type="tertiary",
                icon=":material/close:",
                key="clear_last_prediction",
            ):
                st.session_state.pop("dashboard_last_prediction", None)
                st.rerun()

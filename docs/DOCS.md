# Documentación oficial técnica

## Smart Supply Chain Risk AI

**Sistema:** Smart Supply Chain Risk AI  
**Tipo:** API de inferencia + dashboard operativo + pipeline ML offline para riesgo de retraso en envíos B2B  
**Repositorio:** Grupo7-TFM-PlanetaFP  
**Equipo:** Adrián Matemalas Manzanaro, Raúl Romero Montoro, Raúl Rincón Ortiz  

---

## 1. Resumen técnico

El sistema estima la probabilidad de retraso de un pedido en el momento de su creación. La inferencia se expone por FastAPI (`src.api.main:app`) y consume un modelo XGBoost serializado en JSON (`binary:logistic`). La salida es preventiva: `delay_risk = delay_probability >= threshold`.

Capacidades técnicas principales:

- Validación estricta de entrada con Pydantic v2 (`extra="forbid"`, rangos numéricos y strings no vacíos).
- Inferencia sobre features agregadas a nivel pedido (no por línea).
- Explicabilidad local por predicción mediante contribuciones SHAP (`pred_contribs=True`) en espacio log-odds.
- Persistencia transaccional de pedidos/líneas/predicciones en PostgreSQL mediante SQLAlchemy Core.
- Dashboard Streamlit para consulta operativa, alertas y ejecución de predicciones contra la API.
- Entrenamiento offline reproducible por configuración (`src/ml/config.yaml`) con partición temporal.

## 2. Arquitectura de ejecución

### 2.1. Topología (Docker Compose)

Servicios definidos en `docker-compose.yml`:

| Servicio | Imagen/base | Función | Puerto host | Healthcheck |
| --- | --- | --- | --- | --- |
| `db` | `postgres:16-alpine` | PostgreSQL 16 | `127.0.0.1:${POSTGRES_PORT:-5432}:5432` | `pg_isready` |
| `api` | build target `api` | FastAPI + inferencia | `127.0.0.1:${API_PORT:-8000}:8000` | `GET /health` |
| `dashboard` | build target `dashboard` | Streamlit UI | `127.0.0.1:${DASHBOARD_PORT:-8501}:8501` | `GET /_stcore/health` |

Dependencias de arranque:

- `api` espera `db` saludable.
- `dashboard` espera `api` y `db` saludables.

Volúmenes/montajes:

- `pgdata:/var/lib/postgresql/data`: persistencia PostgreSQL.
- `./docker/db/init:/docker-entrypoint-initdb.d:ro`: esquema/semilla inicial (solo al crear volumen).
- `${MODEL_ARTIFACT_HOST_DIR:-./src/ml/artifacts}:/app/src/ml/artifacts:ro`: artefactos de modelo montados en solo lectura en la API.

Red:

- Comunicación interna por red de Compose (`api:8000`, `db:5432`).
- Puertos publicados solo en loopback del host.

### 2.2. Imagen Docker

`Dockerfile` (base `python:3.10-slim`, usuario no root `10001:10001`):

- **Target `api`**: instala `requirements-api.txt` + `libgomp1`; copia `src/api`, `src/data`, `src/db`; expone `8000`; CMD `uvicorn src.api.main:app --host 0.0.0.0 --port 8000`.
- **Target `dashboard`**: instala `requirements-dashboard.txt`; copia `src/dashboard`, `src/db`, `.streamlit`; expone `8501`; CMD `streamlit run src/dashboard/app.py --server.address=0.0.0.0 --server.port=8501`.

Las dependencias ML no se incluyen en imágenes de runtime.

## 3. Componentes y módulos

| Ruta | Responsabilidad técnica |
| --- | --- |
| `src/api/main.py` | Entrypoint FastAPI, lifespan, rutas `/health`, `/predict`, `/ingest`, orquestación webhook/persistencia. |
| `src/api/schemas.py` | Contratos Pydantic de entrada/salida y validación. |
| `src/api/inference.py` | Carga de artefactos, construcción de features, `predict_proba`, cálculo de contribuciones SHAP. |
| `src/api/webhooks.py` | Envío asíncrono de alerta preventiva con reintentos/backoff. |
| `src/db/client.py` | Engine SQLAlchemy (PostgreSQL), consultas de lectura, inserción transaccional de envíos/líneas. |
| `src/data/download.py` | Descarga de CSV DataCo desde Kaggle. |
| `src/data/clean.py` | Limpieza/validación/agregación a nivel pedido y generación de vector de features para inferencia. |
| `src/ml/config.py` | Carga de configuración YAML. |
| `src/ml/pipeline.py` | Split temporal, entrenamiento, evaluación y guardado de artefactos. |
| `src/ml/model.py` | Construcción/entrenamiento XGBoost y serialización de artefactos/metadata. |
| `src/ml/evaluate.py` | Métricas de clasificación y validaciones de entrada. |
| `src/dashboard/app.py` | UI Streamlit: estado, filtros, visualización, alertas, llamadas a API. |
| `src/dashboard/api_client.py` | Cliente HTTP de dashboard hacia API (`/health`, `/predict`). |
| `src/dashboard/storage.py` | Persistencia operativa del dashboard (alertas, historial, presets). |
| `docker/db/init/01_schema.sql` | DDL base de `shipments`, `order_items`, `regions` e índices. |
| `docker/db/init/02_sample_orders.sql` | Semilla de datos de ejemplo. |

## 4. Contrato de API

### 4.1. Comportamiento general

- Aplicación: `FastAPI(title="Smart Supply Chain Risk AI API", version="0.1.0")`.
- Lifespan:
  - carga `InferenceService` desde artefactos;
  - exige `DATABASE_URL` no vacía y con backend PostgreSQL;
  - crea `AsyncClient` HTTP para webhooks;
  - cierra engine DB al finalizar.
- Validación: Pydantic v2; campos desconocidos rechazados (`extra="forbid"`).
- Errores:
  - `422`: validación de payload.
  - `503`: modelo no configurado/cargado, o fallo al registrar pedido en ingesta.

### 4.2. Endpoints

#### `GET /health`
- Respuesta `200`: `{"status":"ok"}`.

#### `POST /predict`
- Entrada: `ShipmentFeatures`.
- Salida: `PredictionResponse` (`response_model_exclude_none=True`).
- Efectos: no persiste en DB; puede disparar webhook si aplica.
- Si no hay servicio de inferencia: `503 {"detail":"Prediction model is not configured."}`.

#### `POST /ingest`
- Entrada: `ShipmentFeatures`.
- Flujo: valida -> predice -> inserta shipment + items en DB -> responde.
- Salida `200`: `IngestResponse` con `status="processed"`, `shipment`, `prediction`, `shipment_id`.
- Fallo de persistencia (`SQLAlchemyError`): `503 {"detail":"No se pudo registrar el pedido."}`.

### 4.3. Esquemas

#### `OrderItemFeatures`

| Campo | Tipo | Restricción |
| --- | --- | --- |
| `product_category_id` | int | `> 0` |
| `product_price` | float | `> 0`, finito |
| `order_item_quantity` | int | `> 0` |
| `order_item_discount` | float | `>= 0`, finito |

#### `ShipmentFeatures`

| Campo | Tipo | Restricción |
| --- | --- | --- |
| `order_date` | datetime | ISO 8601 |
| `shipping_mode` | str | trim, min 1, max 100 |
| `customer_segment` | str | trim, min 1, max 100 |
| `market` | str | trim, min 1, max 100 |
| `order_region` | str | trim, min 1, max 100 |
| `order_items` | list[OrderItemFeatures] | `min_length=1` |

#### `PredictionResponse`

| Campo | Tipo | Detalle |
| --- | --- | --- |
| `delay_risk` | bool | `true` si `delay_probability >= threshold` |
| `delay_probability` | float | `[0, 1]` |
| `threshold` | float | `[0, 1]` |
| `interpretation` | literal | `"Aviso preventivo, no confirmación de que el pedido vaya a retrasarse."` |
| `feature_contributions` | list[FeatureContribution] \| null | Máx. 5 contribuciones SHAP por magnitud absoluta |

`FeatureContribution`: `feature` (str) + `contribution` (float finito, escala log-odds; no porcentaje ni causalidad).

### 4.4. Webhook preventivo

Implementación: `src/api/webhooks.py`.

- Activación: `delay_risk == true` y `WEBHOOK_URL` configurada.
- Endpoint destino: `POST WEBHOOK_URL`.
- Timeout: `5.0` s por intento.
- Intentos: `WEBHOOK_MAX_ATTEMPTS` (default `3`, entero positivo).
- Reintento: errores de transporte (`httpx.TransportError`), HTTP `408`, `429`, `>=500`.
- Backoff: `sleep(min(0.25 * 2^(attempt-1), 2.0))`.
- Sin reintento: otros códigos HTTP no exitosos (`raise_for_status()`).
- Payload:

```json
{
  "event": "shipment.delay_risk.preventive_alert",
  "shipment": { "...": "ShipmentFeatures validado" },
  "prediction": { "...": "PredictionResponse sin feature_contributions" }
}
```

- Tolerancia a fallos: excepción de webhook se captura en `main`; se registra log y se devuelve la predicción.

## 5. Modelo de datos y persistencia

### 5.1. Esquema base (`docker/db/init/01_schema.sql`)

#### `shipments`
- PK: `shipment_id VARCHAR(50)`.
- Datos pedido: `order_date TIMESTAMP NOT NULL`, `shipping_mode`, `customer_segment`, `market`, `order_region`.
- Predicción: `late_delivery_risk BOOLEAN NULL`, `delay_probability REAL NOT NULL CHECK [0,1]`, `delay_risk BOOLEAN NULL`, `prediction_threshold REAL NULL`.
- Operación: `risk_level VARCHAR(10) CHECK IN ('Alto','Medio','Bajo')`, `status VARCHAR(30)`, `source VARCHAR(20) DEFAULT 'seed'`, `payload TEXT`.
- Índices: `order_date`, `risk_level`, `order_region`, `source`.

#### `order_items`
- PK: `item_id BIGINT`.
- FK: `shipment_id -> shipments(shipment_id) ON DELETE CASCADE`.
- Campos: `product_category_id INTEGER`, `product_price NUMERIC(12,2)`, `order_item_quantity INTEGER`, `order_item_discount NUMERIC(12,2)`.
- Índice: `shipment_id`.

#### `regions`
- PK: `order_region VARCHAR(100)`.
- Campos: `latitude REAL`, `longitude REAL`.

### 5.2. Flujo de escritura (`POST /ingest`)

Implementación: `record_shipment()` en `src/db/client.py`.

1. Genera ID: `ENV-` + 10 hex chars UUID (`upper`).
2. Normaliza fecha a `datetime` naive UTC.
3. Calcula `risk_level` por probabilidad: `Alto >= 0.65`, `Medio >= 0.40`, `Bajo` en otro caso.
4. Serializa `payload` JSON con `shipment` y `prediction`.
5. Ejecuta transacción (`engine.begin()`):
   - `INSERT INTO shipments ...`
   - `INSERT INTO order_items ...` por cada línea.
6. ID de línea: hash SHA-256 estable de `shipment_id:index` truncado a entero negativo (evita colisión con IDs semilla positivos).

### 5.3. Lectura para dashboard

`src/db/client.py` expone consultas para:

- listado filtrado por rango de fechas, riesgo y región (`fetch_shipments`);
- regiones disponibles (`fetch_regions`);
- coordenadas (`fetch_region_coordinates`);
- resumen de disponibilidad/rango (`inspect_database`).

`src/dashboard/storage.py` mantiene tablas operativas propias (`operational_alerts`, `alert_events`, `filter_presets`) en PostgreSQL, creadas idempotentemente.

## 6. Pipeline de datos y ML

### 6.1. Ingesta de datos

- `src/data/download.py`: descarga dataset Kaggle `shashwatwork/dataco-smart-supply-chain-for-big-data-analysis`.
- Archivos esperados: `DataCoSupplyChainDataset.csv`, `DescriptionDataCoSupplyChain.csv`, `tokenized_access_logs.csv`.
- Raw data en `data/raw/` (gitignored).

### 6.2. Limpieza y feature engineering (`src/data/clean.py`)

Entrada: CSV DataCo (encoding `cp1252`). Salida: parquet/csv limpio a nivel pedido.

Validaciones principales:

- columnas obligatorias presentes;
- tipos numéricos válidos/finitos;
- IDs/categorías no vacíos;
- `Order Item Id` único;
- `Late_delivery_risk` binario `{0,1}`;
- cantidades/precio > 0, descuento >= 0;
- fechas válidas;
- consistencia de atributos/etiqueta por `Order Id`.

Transformaciones:

- agregación por pedido (`groupby Order Id`);
- features temporales: `order_hour`, `order_day_of_week`, `order_month`, `order_timestamp` (epoch seconds);
- features de volumen/importe: `num_items`, `total_quantity`, `total_product_value`, `total_discount`, `mean_item_discount`, `unique_product_categories`;
- conteos por categoría: `category_{id}_items`;
- one-hot de `Shipping Mode`, `Customer Segment`, `Market`, `Order Region`.
- eliminación de columnas no numéricas en salida; `target` al final.

### 6.3. Entrenamiento (`src/ml/pipeline.py`, `src/ml/model.py`)

Configuración (`src/ml/config.yaml`):

- `target_column`: `Late_delivery_risk`
- `model`: XGBoost `binary:logistic`, `eval_metric=auc`, `threshold=0.5`
- Hiperparámetros: `n_estimators=500`, `max_depth=6`, `learning_rate=0.05`, `subsample=0.8`, `colsample_bytree=0.8`, `min_child_weight=1`, `reg_lambda=1.0`, `early_stopping_rounds=50`
- Split: `validation_size=0.2`, `test_size=0.2`, semilla `42`

Partición temporal (`_temporal_split`):

- orden estable por `order_timestamp`;
- cortes en fronteras de timestamp (no mezcla un mismo timestamp entre splits);
- exige >= 3 timestamps distintos;
- exige presencia de ambas clases en train/validation/test.

Artefactos generados:

- `delay_risk_xgb.json` (modelo nativo XGBoost)
- `delay_risk_xgb.joblib`
- `model_metadata.json` (features, métricas, tamaños, params, threshold, nombres de archivo)

### 6.4. Métricas de referencia (artefacto versionado)

`src/ml/artifacts/model_metadata.json`:

- ROC AUC: `0.7637815630123911`
- Average Precision: `0.8205448399085045`
- Log Loss: `0.541424947297218`
- Brier Score: `0.18464956098173693`
- Matriz de confusión (threshold 0.5): `[[5172, 750], [2939, 4289]]`
- `n_train=39451`, `n_val=13151`, `n_test=13150`

## 7. Inferencia y artefactos

### 7.1. Carga del modelo

`load_inference_service()`:

- lee `MODEL_ARTIFACT_DIR` (default `src/ml/artifacts`);
- requiere `model_metadata.json` válido;
- valida `model_file` como nombre de archivo seguro dentro del directorio;
- carga modelo con `xgb.XGBClassifier().load_model(...)`;
- valida lista de features y threshold `[0,1]`;
- verifica coincidencia de features entre booster y metadata (si el booster las expone).

Si faltan metadata/modelo, la inferencia no se carga (`None`) y la API responde `503` en predicción.

### 7.2. Vectorización de entrada

`build_shipment_features()` (en `src/data/clean.py`):

- transforma el payload de la API al esquema esperado de limpieza;
- reutiliza `build_order_features()` para garantizar consistencia train/inferencia;
- reindexa al orden exacto de `feature_names` del artefacto (rellena faltantes con 0);
- ajusta codificación categórica cuando aparece una categoría no vista (asigna al primer valor conocido del grupo one-hot).

### 7.3. Predicción

`InferenceService.predict()`:

- obtiene probabilidades con `predict_proba`;
- exige salida shape `(1,2)`;
- valida probabilidad finita en `[0,1]`;
- calcula `delay_risk` por threshold;
- genera `feature_contributions` con SHAP (`pred_contribs=True`, sin bias, top 5 por `abs`).

## 8. Configuración

### 8.1. Variables de entorno

| Variable | Usada por | Efecto |
| --- | --- | --- |
| `DATABASE_URL` | API, dashboard | Conexión PostgreSQL. La API la exige al arrancar. |
| `MODEL_ARTIFACT_DIR` | API | Directorio de `model_metadata.json` y modelo. |
| `MODEL_ARTIFACT_HOST_DIR` | Docker Compose | Ruta host montada como artefactos en API. |
| `WEBHOOK_URL` | API | URL de alerta preventiva; vacío desactiva envío. |
| `WEBHOOK_MAX_ATTEMPTS` | API | Reintentos de webhook (entero >=1). |
| `API_BASE_URL` | Dashboard | Base URL de la API. |
| `POSTGRES_DB/USER/PASSWORD` | Docker Compose/db | Inicialización y conexión PostgreSQL. |
| `POSTGRES_PORT/API_PORT/DASHBOARD_PORT` | Docker Compose | Puertos publicados en host. |
| `TEST_DATABASE_URL` | Pytest | DB para tests; fallback a `DATABASE_URL`. |

### 8.2. Configuración ML

Archivo: `src/ml/config.yaml`.

Parámetros críticos:

- `data.cleaned_path`
- `data.target_column`
- `model.threshold`
- `validation.validation_size` / `validation.test_size`
- `output.model_dir` / nombres de artefactos

## 9. Despliegue y operación

### 9.1. Docker

```bash
cp .env.example .env
# Definir POSTGRES_PASSWORD
docker compose up --build -d
docker compose ps
```

Comprobación:

```bash
curl http://127.0.0.1:8000/health
```

### 9.2. Local

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r environment/requirements.txt
set -a; . ./.env; set +a
uvicorn src.api.main:app --reload
streamlit run src/dashboard/app.py
```

### 9.3. Reentrenamiento

```bash
pip install -r environment/requirements-ml.txt
python -m src.data.download
python -m src.data.clean
python -m src.ml.train
```

Regeneración de semilla SQL:

```bash
python scripts/generate_db_seed.py
```

## 10. Pruebas y verificación

Ejecución desde raíz del repositorio:

```bash
python -m pytest
python -m pytest tests/test_api.py::test_health_returns_ok
python -m pytest tests/test_pipeline.py
```

Características del entorno de pruebas:

- Pytest 8, sin `pytest-asyncio`.
- Tests async de webhook ejecutan `asyncio.run`/cliente mock con `httpx.MockTransport`.
- Tests DB (`conftest.py`) cargan `.env` si existe, usan `TEST_DATABASE_URL` o `DATABASE_URL`; crean esquema temporal por test y lo eliminan al finalizar.
- Si no hay DB PostgreSQL configurada, los tests de DB se omiten (`skip`).

No hay CI/linter/formatter/type-check configurados en el repositorio.

## 11. Limitaciones técnicas y consideraciones

- La API requiere `DATABASE_URL` válido al inicio (no arranca sin él).
- Sin artefactos de modelo válidos, `/predict` y `/ingest` responden `503`.
- La inferencia depende de alineación exacta entre features de entrada y metadata/modelo.
- El webhook añade latencia al request (se ejecuta antes de responder).
- El modelo es un clasificador probabilístico entrenado sobre DataCo; requiere recalibración/validación antes de extrapolar a otro dominio operativo.
- La seguridad de acceso (authn/authz) no está implementada en API/dashboard; la exposición debe controlarse por red/infraestructura.
- El CSV raw contiene datos sensibles y no debe versionarse; el contrato API rechaza campos no permitidos.

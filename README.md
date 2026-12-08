# Smart Supply Chain Risk AI

Torre de Control Inteligente de Logística y Cadena de Suministro B2B.

Sistema de analítica predictiva que anticipa el riesgo de retraso de un envío
desde la creación del pedido. Integra un modelo XGBoost, una API REST en
FastAPI, un dashboard en Streamlit y PostgreSQL. El repositorio versiona el
modelo de referencia, por lo que la aplicación se levanta sin reentrenar ni
descargar el dataset.

## Objetivo

Que los ERP/WMS y los equipos de tráfico puedan priorizar pedidos antes del
despacho. La predicción se expone por API y dashboard; el aviso es preventivo y
no confirma un retraso.

## Miembros

- Adrián Matemalas Manzanaro
- Raúl Romero Montoro
- Raúl Rincón Ortiz

## Stack

| Capa | Tecnología | Función |
| --- | --- | --- |
| API | FastAPI + Pydantic v2 | Validación, inferencia y webhooks. |
| Modelo | XGBoost (`binary:logistic`) | Probabilidad de retraso por pedido. |
| Dashboard | Streamlit + Altair + Folium | Torre de control, filtros, mapa y alertas. |
| Persistencia | PostgreSQL 16 | Pedidos, líneas, predicciones, alertas y filtros guardados. |
| Despliegue | Docker Compose | API, dashboard y base de datos con healthchecks. |

## Requisitos previos

| Herramienta | Versión de referencia | Uso |
| --- | --- | --- |
| Git | 2.30 o superior | Clonar el repositorio y, si aplica, cambiar al *tag* de entrega. |
| Docker Desktop | 24.0 o superior, con Docker Compose v2.20 o superior | Opción recomendada. |
| Python | 3.10 | Solo para ejecución local o reentrenamiento. La imagen usa `python:3.10-slim`. |
| Acceso a Kaggle | Opcional | Solo para descargar el dataset y reentrenar. |

Todos los comandos se ejecutan desde la raíz del repositorio. En Windows,
sustituye `cp` por `Copy-Item` y usa PowerShell para activar el entorno.
Las dependencias están acotadas por rangos en `environment/requirements*.txt`;
Docker fija Python 3.10 y es la vía de referencia para la entrega.

## Inicio rápido con Docker

```bash
git clone https://github.com/Hulkobain/Grupo7-TFM-PlanetaFP.git
cd Grupo7-TFM-PlanetaFP
# El clon queda en la rama de entrega (main). Para una versión etiquetada:
# git checkout <tag>
cp .env.example .env
# edita .env y define POSTGRES_PASSWORD
docker compose up --build -d
docker compose ps
```

En Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

Compose levanta `db` (PostgreSQL 16), `api` (FastAPI) y `dashboard`
(Streamlit), construye los objetivos `api` y `dashboard` del `Dockerfile`,
inicializa PostgreSQL con `docker/db/init/`, monta `src/ml/artifacts/` en solo
lectura y espera a que API y base de datos superen sus *healthchecks*. El
dashboard usa la red interna (`http://api:8000`, `db:5432`); todos los puertos
publicados se enlazan a `127.0.0.1`, no a la LAN. Ambos objetivos comparten
`src/db/client.py` e instalan SQLAlchemy y psycopg: la API persiste pedidos y el
dashboard lee pedidos y escribe alertas, historial y vistas. `data/` y `tests/`
no entran en las imágenes.

| Servicio | URL |
| --- | --- |
| Dashboard Streamlit | <http://localhost:8501> |
| Swagger UI | <http://localhost:8000/docs> |
| Healthcheck de la API | <http://localhost:8000/health> |

Operación habitual:

```bash
docker compose logs -f api
docker compose logs -f dashboard
docker compose down                 # conserva el volumen pgdata
docker compose down -v              # borra la base y recarga la semilla
docker compose up --build -d
```

Los puertos del host se cambian en `.env` con `API_PORT`, `DASHBOARD_PORT` y
`POSTGRES_PORT`; el directorio de artefactos montado, con
`MODEL_ARTIFACT_HOST_DIR`. Compose exige `POSTGRES_DB`, `POSTGRES_USER` y
`POSTGRES_PASSWORD` definidas en `.env`; la plantilla trae base y usuario, pero
deja la contraseña vacía.

## Ejecución local (sin Docker)

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r environment/requirements.txt
```

En Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r environment\requirements.txt
```

`environment/requirements.txt` incluye API, ML, dashboard y pruebas. Los
ficheros `requirements-api.txt`, `requirements-dashboard.txt` y
`requirements-ml.txt` son subconjuntos por capa; para entrenar o comparar
modelos basta `environment/requirements-ml.txt`.

La API y Streamlit **no cargan `.env` automáticamente**. Necesitan PostgreSQL
accesible (puedes levantarlo con `docker compose up -d db` tras definir las
`POSTGRES_*`) y las variables exportadas en la terminal. Si usas `.env`, edita
también su `DATABASE_URL` para que la contraseña coincida con
`POSTGRES_PASSWORD`:

```bash
set -a
. ./.env
set +a
uvicorn src.api.main:app --reload       # terminal 1
streamlit run src/dashboard/app.py      # terminal 2
```

En PowerShell:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://app:TU_PASSWORD@127.0.0.1:5432/supplychain"
$env:WEBHOOK_URL = "https://example.test/alerts"
```

El dashboard usa `http://127.0.0.1:8000` por defecto. Sin `DATABASE_URL`, ni la
API ni el dashboard arrancan.

### Pruebas automatizadas

Las pruebas de base de datos requieren PostgreSQL accesible desde el host. El
*fixture* crea un esquema temporal aislado por prueba y lo elimina al terminar.
`tests/conftest.py` carga el `.env` de la raíz si existe y usa
`TEST_DATABASE_URL` o, en su defecto, `DATABASE_URL`; si ninguna está
disponible, omite esas pruebas en lugar de fallar.

```bash
python -m pytest
python -m pytest tests/test_api.py::test_health_returns_ok
python -m pytest tests/test_pipeline.py        # no requiere base de datos
```

Si prefieres no depender del `.env`:

```bash
export TEST_DATABASE_URL="postgresql+psycopg://app:TU_PASSWORD@127.0.0.1:5432/supplychain"
python -m pytest
```

`TEST_DATABASE_URL` puede ser la misma URL que `DATABASE_URL`. Si la contraseña
contiene caracteres reservados para URL, codifícalos. Ejecuta siempre desde la
raíz: las pruebas importan `src.api.*` como paquete.

## Variables de entorno

`.env` lo lee Compose automáticamente; en local hay que exportarlas.

| Variable | Valor de referencia | Ámbito | Descripción |
| --- | --- | --- | --- |
| `MODEL_ARTIFACT_DIR` | `src/ml/artifacts` | API | Directorio con `delay_risk_xgb.json` y `model_metadata.json`. En Compose, `/app/src/ml/artifacts`. |
| `WEBHOOK_URL` | Vacío | API | Destino de alertas preventivas. Si está vacío, no se envían. |
| `WEBHOOK_MAX_ATTEMPTS` | `3` | API | Intentos del webhook; entero positivo. |
| `API_BASE_URL` | `http://127.0.0.1:8000` | Dashboard | URL de la API. En Compose, `http://api:8000`. |
| `API_PORT` | `8000` | Compose | Puerto del host para la API. |
| `DASHBOARD_PORT` | `8501` | Compose | Puerto del host para el dashboard. |
| `POSTGRES_PORT` | `5432` | Compose | Puerto de PostgreSQL en `127.0.0.1`. |
| `MODEL_ARTIFACT_HOST_DIR` | `./src/ml/artifacts` | Compose | Directorio del host montado en la API. |
| `POSTGRES_DB` | `supplychain` | PostgreSQL | Nombre de la base; debe estar definido en `.env`. |
| `POSTGRES_USER` | `app` | PostgreSQL | Usuario; debe estar definido en `.env`. |
| `POSTGRES_PASSWORD` | Vacío | PostgreSQL | Contraseña; obligatoria en `.env`. |
| `DATABASE_URL` | Obligatoria | API y dashboard | URL de PostgreSQL. En local debe coincidir con `POSTGRES_*`; Compose la construye con host `db`. |
| `TEST_DATABASE_URL` | Sin valor por defecto | Pruebas | URL PostgreSQL para el esquema temporal de pruebas; puede coincidir con `DATABASE_URL`. |

## Comandos disponibles

| Comando | Qué hace | Requisitos |
| --- | --- | --- |
| `python -m src.data.download [--output DIR] [--force]` | Descarga los tres CSV de DataCo a `data/raw/`. | `requirements-ml.txt` (`kagglehub`). |
| `python -m src.data.clean [--input CSV] [--output PARQUET] [--no-download]` | Limpia y agrega el CSV por pedido. | ML. |
| `python -m src.ml.train [--config YAML] [--data PARQUET] [--raw-data CSV] [--output-dir DIR] [--no-download]` | Entrena XGBoost y guarda modelo y metadata. | Parquet limpio o `--raw-data`; ML. |
| `python -m src.ml.compare [--config YAML] [--data PARQUET] [--output-dir DIR] [--report JSON]` | Compara XGBoost y LightGBM con el mismo *split*. | Parquet limpio; ML. |
| `python -m src.ml.threshold_analysis [--config YAML] [--data PARQUET] [--thresholds ...] [--fn-cost N] [--fp-cost N] [--output JSON]` | Mide recall, precisión y coste esperado por umbral. | Modelo y Parquet; ML. |
| `python -m pytest [RUTA]` | Ejecuta las pruebas. | `requirements.txt` y PostgreSQL para las de BD. |
| `uvicorn src.api.main:app --reload` | API en `http://127.0.0.1:8000`. | API. |
| `streamlit run src/dashboard/app.py` | Dashboard en `http://localhost:8501`. | Dashboard. |
| `docker compose up --build -d` | Construye y levanta los servicios. | Docker Compose. |
| `docker compose ps` / `logs -f SERVICIO` / `down` | Estado, logs y parada. | Docker Compose. |

Cada módulo documenta sus opciones con `--help`, por ejemplo
`python -m src.ml.train --help`.

## Arquitectura

![Arquitectura NF4 con los flujos de predicción, persistencia y entrenamiento](docs/arquitectura.png)

- El dashboard consulta pedidos en PostgreSQL, aplica filtros en SQL y guarda
  alertas, historial y vistas. Si la base responde pero no puede leer los
  pedidos, muestra datos de ejemplo; una base vacía produce un estado vacío, no
  datos ficticios. Si PostgreSQL no responde, muestra un error y detiene la
  carga. El formulario de simulación llama a `POST /predict`.
- FastAPI carga el modelo y su metadata al arrancar. `/predict` y `/ingest`
  ejecutan inferencia y pueden lanzar un webhook; solo `/ingest` persiste el
  pedido y sus líneas.
- El entrenamiento es offline: DataCo → limpieza por pedido → modelo y metadata
  que Compose monta en la API en solo lectura.

### Por qué PostgreSQL

Es el único almacén persistente y lo comparten dos procesos independientes (API
y dashboard). Se eligió PostgreSQL, no un fichero o SQLite, porque el modelo de
datos es relacional (pedidos, líneas, regiones, alertas, eventos y filtros),
necesita transacciones y claves foráneas, consultas SQL para filtros y
agregaciones, y acceso concurrente desde varios contenedores. El `payload` JSON
conserva la petición original sin renunciar al esquema relacional. En local solo
se publica en `127.0.0.1`, para usar clientes del host sin exponer la base a la
LAN.

### Por qué XGBoost

XGBoost rinde bien con datos tabulares, captura interacciones no lineales y
exporta un JSON nativo portable entre versiones. La API usa ese JSON y calcula
contribuciones SHAP con el *booster*. LightGBM se evaluó como retador con
capacidad equivalente (`max_depth: 6`, `num_leaves: 63`, mismo presupuesto y
regularización) sobre el mismo *split* temporal: ROC AUC 0.7638 frente a 0.7580
y mejor *log loss*/*brier*. Al no superar el margen mínimo de mejora
(`min_improvement: 0.005`), se mantiene XGBoost como modelo desplegado;
LightGBM queda como alternativa reproducible, no como artefacto de producción.

### Por qué FastAPI, Streamlit y Compose

FastAPI aporta validación declarativa con Pydantic, OpenAPI automático y soporte
asíncrono para los webhooks. Streamlit permite una torre de control con filtros,
mapas y gráficos sin construir un frontend separado. Compose fija Python 3.10 y
PostgreSQL 16, levanta el sistema completo con un comando y coordina los
*healthchecks*, de modo que la reproducción no depende del entorno local.

### Umbral de decisión del modelo

El umbral de producción es **0.5** (`model.threshold` en `config.yaml` y en
`model_metadata.json`). No se elige sobre el test: el modelo se entrena con
`train`, se ajusta con `validation` y solo después se evalúa en `test`.
`delay_risk` se activa con `probability >= threshold`.

`src/ml/artifacts/threshold_analysis.json` mide el compromiso sobre el test
temporal con coste ilustrativo **FN = 5 × FP**: se asume que un retraso no
detectado cuesta más que revisar una falsa alarma.

| Umbral | Recall | Precisión | FN | FP | Coste esperado |
| --- | --- | --- | --- | --- | --- |
| 0.3 | 99,9 % | 56,5 % | 4 | 5.564 | 5.584 |
| 0.4 | 74,1 % | 68,4 % | 1.873 | 2.470 | 11.835 |
| **0.5** | **59,3 %** | **85,1 %** | **2.939** | **750** | **15.445** |
| 0.6 | 58,8 % | 85,5 % | 2.978 | 718 | 15.608 |
| 0.7 | 58,0 % | 85,8 % | 3.039 | 695 | 15.890 |

El criterio de coste recomendaría 0.3 (recall casi total, pero 5.564 falsas
alarmas y precisión del 56,5 %). Se mantiene 0.5 porque el aviso es preventivo y
se prioriza la precisión (85,1 %) y un volumen de alertas manejable; el informe
queda versionado para justificar el cambio si el negocio acepta más falsas
alarmas. El análisis no participa en el entrenamiento ni en el *early stopping*.
Para regenerarlo:

```bash
python -m src.ml.threshold_analysis
```

### Umbrales del dashboard

El dashboard no reutiliza el 0.5 del modelo para todo:

- `ALERT_THRESHOLD = 0.60` decide qué pedidos entran en la cola de alertas
  operativas y colorea los marcadores del mapa (`src/dashboard/app.py`).
- Los niveles `Alto >= 0.65`, `Medio >= 0.40` y `Bajo < 0.40` clasifican el
  campo `risk_level` que muestran la tabla y las insignias (`src/db/client.py` y
  la semilla SQL).

Son reglas de priorización de la interfaz, independientes de la decisión del
clasificador. Así se separa «el modelo cree que hay riesgo» (0.5) de «operaciones
quiere atender este pedido antes» (0.60) y del nivel informativo (0.65/0.40).

### Alertas por webhook

Si una predicción activa `delay_risk` y `WEBHOOK_URL` está configurada, tanto
`/ingest` como `/predict` envían un POST con el evento
`shipment.delay_risk.preventive_alert`, el pedido validado y la probabilidad,
umbral e interpretación. No incluye identificadores ni datos personales.
`WEBHOOK_MAX_ATTEMPTS` (3 por defecto) reintenta errores de transporte, 408, 429
y 5xx con espera exponencial y timeout de 5 s; otros errores se registran sin
reintento. Si el destino falla, la API conserva la respuesta de inferencia. El
envío es asíncrono pero se completa antes de responder, así que puede añadir
latencia.

## Datos y modelo

### Dataset

Fuente: [DataCo SMART SUPPLY CHAIN FOR BIG DATA
ANALYSIS](https://www.kaggle.com/datasets/shashwatwork/dataco-smart-supply-chain-for-big-data-analysis)
(licencia CC0 1.0). `DataCoSupplyChainDataset.csv` tiene 53 columnas, 180.519
filas y 65.752 pedidos distintos; cada fila es un artículo y un pedido tiene
entre uno y cinco artículos. El CSV crudo no se versiona.

| Campo de API | Columna de DataCo |
| --- | --- |
| `order_date` | `order date (DateOrders)`; ISO 8601 en la API |
| `shipping_mode` | `Shipping Mode` |
| `customer_segment` | `Customer Segment` |
| `market` | `Market` |
| `order_region` | `Order Region` |
| `order_items[].product_category_id` | `Product Category Id` |
| `order_items[].product_price` | `Order Item Product Price` |
| `order_items[].order_item_quantity` | `Order Item Quantity` |
| `order_items[].order_item_discount` | `Order Item Discount` |

El contrato solo contiene atributos disponibles al crear el pedido. La etiqueta
`Late_delivery_risk` no se acepta como entrada. Se excluyen variables
posteriores al envío (`Days for shipping (real)`, `Delivery Status`,
`shipping date (DateOrders)`) y datos personales o vinculables (`Customer
Email`, `Customer Fname`, `Customer Lname`, `Customer Password`, `Customer
Street`, `Customer Zipcode`, `Customer Id`, `Order Customer Id`). Los esquemas
usan `extra="forbid"` y límites numéricos estrictos: un campo inesperado o
inválido responde 422. En DataCo las filas de un pedido comparten etiqueta; el
modelo entrena y predice a nivel de pedido.

### Limpieza y entrenamiento

`src/data` descarga y agrega el CSV; `src/ml` entrena. Flujo completo:

```bash
python -m pip install -r environment/requirements-ml.txt
python -m src.data.download
python -m src.data.clean
python -m src.ml.train
```

`src.data.clean` y `src.ml.train --raw-data ...` descargan los CSV que falten
salvo `--no-download`. Para limpiar y entrenar en un paso:

```bash
python -m src.ml.train --raw-data data/raw/DataCoSupplyChainDataset.csv
python -m src.ml.train --data data/cleaned/orders.parquet   # Parquet ya limpio
```

La limpieza valida la etiqueta y los atributos comunes por pedido, agrega las
líneas por `Order Id` y guarda el Parquet indicado con `--output`
(`data/cleaned/orders.parquet` por defecto); `src.ml.train --raw-data` usa la
ruta de `data.cleaned_path`. Solo conserva señales disponibles al crear el
pedido: timestamp y componentes de fecha, modo de envío, segmento, mercado,
región y agregados de artículos. El entrenamiento vive en `src/ml` con
`requirements-ml.txt`; la imagen `api` no copia ese paquete ni instala
`kagglehub`, solo monta el artefacto. **Contrato de entrada del entrenamiento:**
Parquet por pedido con una columna por *feature* (incluido `order_timestamp`,
segundos Unix) y `Late_delivery_risk` (0/1). Si el Parquet se generó con una
versión anterior, regenéralo para incluir `order_timestamp`.

El entrenamiento ordena cronológicamente y reserva los segmentos más recientes:
60 % train, 20 % validación y 20 % test (`validation_size` y `test_size` en
`config.yaml`). El *split* es temporal, no aleatorio, para evitar fuga de
información y estimar el rendimiento sobre pedidos futuros. Solo validación se
usa para *early stopping*; las métricas se calculan una vez sobre test.

### Artefactos

| Fichero | ¿Versionado? | Uso |
| --- | --- | --- |
| `delay_risk_xgb.json` | Sí | Modelo nativo portable; la API lo carga con `XGBClassifier().load_model(...)`. |
| `model_metadata.json` | Sí | *Features*, métricas, umbral, parámetros y nombres de ficheros. |
| `threshold_analysis.json` | Sí | Análisis de umbrales y coste; justifica la decisión de 0.5. |
| `delay_risk_xgb.joblib` | No (local) | `XGBClassifier` completo para Python/sklearn; la API no lo necesita. |
| `model_comparison.json` | No (local) | Informe XGBoost/LightGBM. |

FastAPI carga `delay_risk_xgb.json` y `model_metadata.json` al arrancar. Si
falta alguno, `/health` sigue funcionando pero `/ingest` y `/predict` responden
503. Para reentrenar, ejecuta `python -m src.ml.train` y commitea el JSON con su
metadata; `tests/test_committed_artifact.py` falla si el artefacto deja de
coincidir con las *features* de `src/data/clean.py`. Para probar otro modelo sin
tocar el repo, apunta `MODEL_ARTIFACT_DIR` (o `MODEL_ARTIFACT_HOST_DIR` en
Compose) a otra carpeta con ambos ficheros.

### Comparación con LightGBM

```bash
python -m src.ml.compare
```

Ambos modelos usan el mismo *split* temporal, `seed`, capacidad equivalente y
solo validación para *early stopping*. El informe guarda métricas,
hiperparámetros, tiempos y veredicto. La decisión se configura con
`comparison.primary_metric` (`roc_auc`) y `comparison.min_improvement` (0.005):
LightGBM solo reemplaza a XGBoost si mejora la métrica al menos en ese margen,
evitando cambios por ruido. El veredicto actual mantiene XGBoost.

## API

| Endpoint | Método | Descripción |
| --- | --- | --- |
| `/health` | `GET` | Comprueba que el servicio está vivo. No requiere modelo. |
| `/ingest` | `POST` | Valida, predice, guarda pedido y líneas y devuelve `shipment_id`. |
| `/predict` | `POST` | Valida el mismo contrato y devuelve la predicción sin persistir. |

Ambos endpoints de inferencia responden 503 si falta el artefacto; además,
`/ingest` responde 503 si falla la escritura. No generan predicciones simuladas.
Un payload inválido responde 422 antes de comprobar el modelo.

Los pedidos de `/ingest` se añaden al histórico con `source = 'ingest'` y estado
`Estimado` (previsión, no entrega confirmada). `/predict` no escribe en la base.

La inferencia transforma el payload con `build_shipment_features`: alinea las
columnas con las *features* del artefacto, rellena con cero las categorías no
vistas y asigna la primera categoría conocida si un grupo queda vacío. La
respuesta incluye `delay_risk` (`probability >= threshold`),
`delay_probability`, `threshold`, `interpretation` y hasta cinco
`feature_contributions` SHAP ordenadas por influencia absoluta. Un valor positivo
eleva el margen estimado; no es un porcentaje ni una relación causal. El
dashboard muestra `100 × delay_probability` como porcentaje.

```json
{
  "delay_risk": false,
  "delay_probability": 0.3477,
  "threshold": 0.5,
  "interpretation": "Aviso preventivo, no confirmación de que el pedido vaya a retrasarse.",
  "feature_contributions": [
    {"feature": "Shipping Mode_Standard Class", "contribution": -0.4632},
    {"feature": "Shipping Mode_First Class", "contribution": -0.1304},
    {"feature": "Shipping Mode_Second Class", "contribution": -0.0844},
    {"feature": "mean_item_discount", "contribution": -0.0751},
    {"feature": "order_hour", "contribution": -0.0624}
  ]
}
```

Verificación rápida:

```bash
curl http://localhost:8000/health
curl -s -X POST http://localhost:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{
    "order_date": "2026-10-16T10:30:00Z",
    "shipping_mode": "Standard Class",
    "customer_segment": "Consumer",
    "market": "Europe",
    "order_region": "Western Europe",
    "order_items": [
      {"product_category_id": 12, "product_price": 49.99,
       "order_item_quantity": 2, "order_item_discount": 5.0}
    ]
  }'
```

## Dashboard

- Filtros por fechas, riesgo, región y búsqueda por identificador, región, riesgo o estado.
- Indicadores, mapa, riesgo por región y comparación con el periodo anterior.
- Gestión de alertas (asignación, notas y transiciones) e historial.
- Vistas de filtros guardadas.
- Simulación que envía un pedido a `/predict` y muestra probabilidad, umbral y
  riesgo.
- Tabla de envíos filtrada, exportación a CSV e informe Markdown.

El dashboard consulta PostgreSQL al cargar, aplica los filtros en SQL y ajusta el
rango de fechas a los datos leídos; no es un panel en tiempo real. Crea sus
tablas de estado de forma idempotente. Si la base responde pero no puede leer los
pedidos, cae a datos de ejemplo y avisa; si PostgreSQL no responde, muestra un
error y detiene la carga. Con una base accesible pero vacía muestra un estado
vacío explícito. Las alertas, su historial y los filtros guardados se comparten
entre instancias que usan la misma base. Para guardar alertas y filtros necesita
PostgreSQL.

### Base de datos de ejemplo

`docker/db/init/01_schema.sql` y `02_sample_orders.sql` se montan en
`/docker-entrypoint-initdb.d` y solo se ejecutan con el volumen `pgdata` vacío.
La semilla contiene 24 pedidos reales de DataCo (73 líneas), estratificados por
`Late_delivery_risk`, con solo el contrato de `/predict`, IDs y etiqueta
histórica: sin nombres, correos, identificadores de cliente ni direcciones. La
probabilidad se calculó offline con el modelo versionado y `risk_level` usa los
cubos visuales (0.65/0.40), distintos del umbral del modelo (0.5). `regions`
guarda coordenadas orientativas por región.

Conexión local: host `127.0.0.1`, puerto `${POSTGRES_PORT}` (`5432`), base
`${POSTGRES_DB}` (`supplychain`), usuario `${POSTGRES_USER}` (`app`) y
`${POSTGRES_PASSWORD}`. No publiques el puerto como `"5432:5432"` sin IP de
host: eso expondría la base a la red local. Si no quieres publicar nada, sigue
funcionando `docker compose exec db psql`.

Para regenerar la semilla desde el CSV local (gitignored):

```bash
.venv/bin/python -m scripts.generate_db_seed
```

Consultas útiles:

```bash
docker compose exec db psql -U app -d supplychain -c "SELECT COUNT(*) FROM shipments;"
docker compose exec db psql -U app -d supplychain -c \
  "SELECT shipment_id, order_date, source, risk_level, status FROM shipments WHERE source = 'ingest';"
docker compose exec db psql -U app -d supplychain -c "SELECT * FROM operational_alerts;"
```

Sustituye `app` y `supplychain` si cambiaste `POSTGRES_USER` o `POSTGRES_DB`.

Comprobación de ingesta de extremo a extremo:

```bash
curl -sS -X POST http://localhost:8000/ingest \
  -H 'Content-Type: application/json' \
  -d '{"order_date":"2026-10-16T10:30:00Z","shipping_mode":"Standard Class","customer_segment":"Consumer","market":"Europe","order_region":"Western Europe","order_items":[{"product_category_id":12,"product_price":49.99,"order_item_quantity":2,"order_item_discount":5.0}]}'
```

## Estructura del repositorio

```text
Grupo7-TFM-PlanetaFP/
├── .dockerignore / .env.example / .gitignore
├── .streamlit/config.toml
├── Dockerfile / docker-compose.yml
├── data/
│   ├── raw/                       # CSV de Kaggle (ignorado por git)
│   └── cleaned/                   # Parquet generado (ignorado por git)
├── docker/db/init/                # esquema y semilla SQL de PostgreSQL
├── docs/                          # acuerdo, fases 0-2, arquitectura PNG y Mermaid
├── environment/                   # requirements.txt y subconjuntos por capa
├── scripts/generate_db_seed.py    # genera la semilla desde el CSV local
├── src/
│   ├── api/                       # main, schemas, inference y webhooks
│   ├── dashboard/                 # app, api_client, filters y storage
│   ├── data/                      # clean y download
│   ├── db/client.py               # acceso SQL compartido API/dashboard
│   └── ml/
│       ├── artifacts/             # modelo, metadata y análisis de umbrales
│       ├── compare.py / config.py / config.yaml
│       ├── evaluate.py / model.py / pipeline.py
│       ├── threshold_analysis.py
│       └── train.py
└── tests/                         # conftest, db_support y test_*.py
```

Los directorios ignorados conservan su `.gitkeep`. Se ignoran `.env`, `.venv/`,
`__pycache__/`, `.pytest_cache/`, los CSV de `data/raw/`, el Parquet de
`data/cleaned/` y los artefactos locales (`delay_risk_xgb.joblib` y
`model_comparison.json`). El modelo nativo, su metadata y el informe de umbrales
sí se versionan; con el modelo y la metadata, `docker compose up` predice sin
reentrenar.

## Flujo de trabajo

GitFlow: tareas en `feature/<tarea>`, PR revisada hacia `develop` y entregas en
`main` con *tag*. `main` solo recibe versiones preparadas para entrega. El
acuerdo completo está en [`docs/ACUERDO_DE_TRABAJO.md`](docs/ACUERDO_DE_TRABAJO.md).

## Known issues

Limitaciones conocidas de esta entrega. Se documentan aquí porque corregirlas
implicaría cambiar el diseño o ampliar el alcance:

- **`/health` no comprueba modelo ni base de datos.** Es un chequeo de
  *liveness*: puede responder 200 aunque `/predict` o `/ingest` devuelvan 503
  por falta de artefacto o por PostgreSQL caído. Docker puede marcar el
  contenedor `api` como `healthy` en ese caso.
- **La suite completa exige PostgreSQL.** Con PostgreSQL configurado se
  ejecutan todas las pruebas; sin `TEST_DATABASE_URL` ni `DATABASE_URL`, las de
  base de datos se omiten para no romper la ejecución.
- **No hay migraciones de esquema.** `docker/db/init/` solo se ejecuta al crear
  el volumen `pgdata`. Un cambio de esquema exige aplicar SQL manualmente o
  recrear la base con `docker compose down -v`, lo que borra alertas, historial
  y vistas guardadas.
- **La API y el dashboard exigen `DATABASE_URL` al arrancar.** `/predict` no
  persiste, pero la API no arranca sin base. El dashboard también la exige y, si
  PostgreSQL no responde, falla al inicializar su almacenamiento; solo usa datos
  de ejemplo cuando la base responde pero no puede leer la tabla de pedidos.
- **Sin autenticación.** La API y el dashboard no implementan autenticación;
  Compose los publica solo en `127.0.0.1` y no deben exponerse directamente a
  Internet.
- **Sin CI ni linting automático.** No hay un *workflow* que ejecute pruebas en
  cada PR; la verificación es manual con `pytest`.

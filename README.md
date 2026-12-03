# Smart Supply Chain Risk AI

Torre de Control Inteligente de Logística y Cadena de Suministro B2B.

Sistema B2B de analítica predictiva para anticipar retrasos en envíos desde la
creación del pedido. Integra un modelo XGBoost, una API REST en FastAPI y un
dashboard en Streamlit. Este README es la guía de reproducibilidad de la
entrega: explica cómo levantar la aplicación, qué comandos están disponibles y
cómo está organizado el repositorio.

## Objetivo

Predecir el riesgo de retraso de un envío desde la creación del pedido para que
los ERP/WMS y los gestores de tráfico puedan actuar antes del despacho. La
predicción se expone mediante una API y un dashboard.

## Miembros

- Adrián Matemalas Manzanaro
- Raúl Romero Montoro
- Raúl Rincón Ortiz

## Requisitos previos

| Herramienta | Versión de referencia | Uso |
| --- | --- | --- |
| Git | 2.30 o superior | Clonar el repositorio y cambiar al *tag* de entrega. |
| Docker Desktop | 24.0 o superior, con Docker Compose v2.20 o superior | Opción recomendada para levantar la aplicación completa. |
| Python | 3.10 | Solo si se ejecuta sin Docker. La imagen Docker usa `python:3.10-slim`. |
| Acceso a Kaggle | Opcional | Solo para descargar el dataset y reentrenar. El dataset es público. |

Todos los comandos de esta guía se ejecutan desde la raíz del repositorio.
En Windows, sustituye `cp` por `Copy-Item` y la activación de PowerShell se
indica en cada caso. Las dependencias de Python están acotadas por rangos
compatibles en `environment/requirements*.txt`; la vía Docker fija Python 3.10
y es la referencia para reproducir la entrega.

## Reproducibilidad de la aplicación

El repositorio versiona el modelo de referencia (`delay_risk_xgb.json`) y su
metadata (`model_metadata.json`). Por eso la API puede predecir sin reentrenar y
sin descargar el dataset. Los datos crudos y el Parquet limpio no son necesarios
para servir la aplicación.

### Opción recomendada: Docker Compose

Desde un clon limpio:

```bash
git clone https://github.com/Hulkobain/Grupo7-TFM-PlanetaFP.git
cd Grupo7-TFM-PlanetaFP
git checkout feature/postgresql-dashboard-storage
cp .env.example .env
docker compose up --build -d
docker compose ps
```

En Windows PowerShell, el paso de configuración es:

```powershell
Copy-Item .env.example .env
```

Qué hace Compose:

- Levanta tres servicios: `db` (PostgreSQL 16), `api` (FastAPI) y `dashboard`
  (Streamlit).
- Construye dos objetivos independientes del `Dockerfile` (`api` y `dashboard`)
  sobre `python:3.10-slim`.
- Inicializa PostgreSQL con `docker/db/init/` y monta `src/ml/artifacts/` en
  solo lectura dentro de la API, de modo que el artefacto versionado queda
  disponible en `/app/src/ml/artifacts`.
- Espera a que la API y la base de datos superen sus *healthchecks* antes de
  iniciar el dashboard.
- Conecta el dashboard con la API mediante la red interna de Compose
  (`http://api:8000`) y con PostgreSQL mediante `DATABASE_URL`.
- Persiste pedidos, alertas, historial y filtros guardados en PostgreSQL.
- Publica PostgreSQL solo en `127.0.0.1`, para permitir desarrollo local y
  pruebas sin exponer la base de datos a otras interfaces de red.
- No copia `data/` ni `tests/` dentro de las imágenes.

Antes del primer arranque, sustituye `POSTGRES_PASSWORD` en `.env` por un valor
propio: Compose exige `POSTGRES_DB`, `POSTGRES_USER` y `POSTGRES_PASSWORD` y no
tiene valores por defecto versionados.

Servicios disponibles:

| Servicio | URL |
| --- | --- |
| Dashboard Streamlit | <http://localhost:8501> |
| Documentación interactiva de la API (Swagger UI) | <http://localhost:8000/docs> |
| Healthcheck de la API | <http://localhost:8000/health> |

Operación habitual:

```bash
docker compose logs -f api          # ver logs de la API
docker compose logs -f dashboard    # ver logs del dashboard
docker compose down                 # detener y eliminar los contenedores
docker compose up --build -d        # reconstruir y volver a levantar
```

Los puertos del host se pueden cambiar en `.env` con `API_PORT` y
`DASHBOARD_PORT`. El directorio de artefactos montado se puede cambiar con
`MODEL_ARTIFACT_HOST_DIR`.

### Opción alternativa: entorno virtual local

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

`environment/requirements.txt` incluye las dependencias de API, ML, dashboard y
pruebas. Los ficheros `requirements-api.txt`, `requirements-dashboard.txt` y
`requirements-ml.txt` son subconjuntos por capa; para entrenar o comparar
modelos también se puede instalar únicamente `environment/requirements-ml.txt`.

Arranca la API en una terminal:

```bash
uvicorn src.api.main:app --reload
```

Y el dashboard en otra:

```bash
streamlit run src/dashboard/app.py
```

El dashboard usa por defecto `http://127.0.0.1:8000` para hablar con la API.
La API y Streamlit **no cargan `.env` automáticamente**. Ambos requieren
`DATABASE_URL` apuntando a PostgreSQL; expórtala junto con el resto de variables
antes de arrancarlos. Si necesitas cambiar el webhook o las rutas, configúralas
también en la terminal:

```bash
set -a
. ./.env
set +a
```

En PowerShell puedes definirlas directamente, por ejemplo:
`$env:DATABASE_URL = "postgresql+psycopg://app:TU_PASSWORD@127.0.0.1:5432/supplychain"`
y `$env:WEBHOOK_URL = "https://example.test/alerts"`.

### Variables de entorno

`.env` lo lee Docker Compose automáticamente. En ejecución local hay que
exportarlas en la terminal.

| Variable | Valor por defecto | Ámbito | Descripción |
| --- | --- | --- | --- |
| `MODEL_ARTIFACT_DIR` | `src/ml/artifacts` | API | Directorio que contiene `delay_risk_xgb.json` y `model_metadata.json`. En Compose se fija a `/app/src/ml/artifacts`. |
| `WEBHOOK_URL` | Vacío | API | URL de destino de las alertas preventivas. Si está vacía, no se envían webhooks. |
| `WEBHOOK_MAX_ATTEMPTS` | `3` | API | Número de intentos del webhook; debe ser un entero positivo. |
| `API_BASE_URL` | `http://127.0.0.1:8000` | Dashboard | URL de la API que consume el dashboard. En Compose se fija a `http://api:8000`. |
| `API_PORT` | `8000` | Docker Compose | Puerto del host publicado para la API. |
| `DASHBOARD_PORT` | `8501` | Docker Compose | Puerto del host publicado para el dashboard. |
| `POSTGRES_PORT` | `5432` | Docker Compose | Puerto del host publicado para PostgreSQL, solo en `127.0.0.1` (loopback). |
| `MODEL_ARTIFACT_HOST_DIR` | `./src/ml/artifacts` | Docker Compose | Directorio del host que se monta en la API en solo lectura. |
| `POSTGRES_DB` | — | PostgreSQL | Nombre de la base de datos; obligatorio en `.env` para Compose. |
| `POSTGRES_USER` | — | PostgreSQL | Usuario de la base de datos; obligatorio en `.env` para Compose. |
| `POSTGRES_PASSWORD` | — | PostgreSQL | Contraseña de la base de datos; obligatorio en `.env` para Compose. |
| `DATABASE_URL` | Obligatoria | API y dashboard | URL de PostgreSQL. Compose la construye con el host `db`; fuera de Docker debe apuntar al host de PostgreSQL. Sin ella, los servicios no arrancan. |
| `TEST_DATABASE_URL` | Sin valor por defecto | Pruebas | URL PostgreSQL accesible desde el host. Las pruebas crean un esquema temporal aislado y lo eliminan al terminar. |

### Verificación rápida

Comprueba la API:

```bash
curl http://localhost:8000/health
```

Respuesta esperada:

```json
{"status":"ok"}
```

Prueba una predicción con el contrato real:

```bash
curl -s -X POST http://localhost:8000/predict \
  -H 'Content-Type: application/json' \
  -d '{
    "order_date": "2026-10-16T10:30:00Z",
    "shipping_mode": "Standard Class",
    "customer_segment": "Consumer",
    "market": "Europe",
    "order_region": "Western Europe",
    "order_items": [
      {
        "product_category_id": 12,
        "product_price": 49.99,
        "order_item_quantity": 2,
        "order_item_discount": 5.0
      }
    ]
  }'
```

La respuesta incluye `delay_risk`, `delay_probability`, `threshold` e
`interpretation`. Un `422` indica que el payload no cumple el contrato; un `503`
indica que el artefacto del modelo no está disponible.

### Pruebas automatizadas

Las pruebas que acceden a datos requieren PostgreSQL. Con Docker Compose activo,
configura una URL local usando la misma base y credenciales de `.env`; el
*fixture* crea un esquema temporal independiente para cada prueba y lo elimina
al finalizar. En PowerShell:

```powershell
$env:TEST_DATABASE_URL = "postgresql+psycopg://app:TU_PASSWORD@127.0.0.1:5432/supplychain"
```

En Bash:

```bash
export TEST_DATABASE_URL="postgresql+psycopg://app:TU_PASSWORD@127.0.0.1:5432/supplychain"
```

Si la contraseña contiene caracteres reservados para URL, codifícalos antes de
usarlos en la URL.

```bash
python -m pytest
python -m pytest tests/test_api.py::test_health_returns_ok
python -m pytest tests/test_pipeline.py
```

Las pruebas se ejecutan desde la raíz del repositorio porque importan `src.api.*`
como paquete. PostgreSQL se publica únicamente en `127.0.0.1`; puedes cambiar su
puerto con `POSTGRES_PORT`.

## Comandos disponibles

| Comando | Qué hace | Requisitos |
| --- | --- | --- |
| `python -m src.data.download [--output DIR] [--force]` | Descarga los tres CSV de DataCo desde Kaggle a `data/raw/`. | `environment/requirements-ml.txt` (`kagglehub`). |
| `python -m src.data.clean [--input CSV] [--output PARQUET] [--no-download]` | Limpia el CSV y genera el Parquet agregado por pedido. | Dependencias de ML. |
| `python -m src.ml.train [--config YAML] [--data PARQUET] [--raw-data CSV] [--output-dir DIR] [--no-download]` | Entrena XGBoost y guarda el modelo y su metadata. | Parquet limpio o `--raw-data`; dependencias de ML. |
| `python -m src.ml.compare [--config YAML] [--data PARQUET] [--output-dir DIR] [--report JSON]` | Compara XGBoost y LightGBM sobre el mismo *split* temporal y guarda el informe. | Parquet limpio; dependencias de ML. |
| `python -m pytest [RUTA]` | Ejecuta la batería de pruebas. | `environment/requirements.txt`. |
| `uvicorn src.api.main:app --reload` | Arranca la API en `http://127.0.0.1:8000`. | Dependencias de API. |
| `streamlit run src/dashboard/app.py` | Arranca el dashboard en `http://localhost:8501`. | Dependencias de dashboard. |
| `docker compose up --build -d` | Construye y levanta API y dashboard. | Docker Compose. |
| `docker compose ps` | Muestra el estado de los servicios. | Docker Compose. |
| `docker compose logs -f SERVICIO` | Sigue los logs de `api` o `dashboard`. | Docker Compose. |
| `docker compose down` | Detiene y elimina los contenedores. | Docker Compose. |

Cada módulo con interfaz de línea de comandos documenta sus opciones con
`--help`, por ejemplo:

```bash
python -m src.data.download --help
python -m src.data.clean --help
python -m src.ml.train --help
python -m src.ml.compare --help
```

### Flujo de datos y entrenamiento

El código de entrenamiento vive en `src/ml`, separado de la API y del panel
porque tiene un ciclo de vida distinto (entrenamiento *offline* por lotes, no
desplegable). La imagen de API instala solo las dependencias de servicio e
inferencia; no incluye las herramientas de entrenamiento ni de descarga de
datos.

`src/data` limpia y agrega el CSV de DataCo a nivel de pedido. `src/ml` carga el
fichero resultante, entrena y guarda el artefacto.

Flujo completo desde cero:

```bash
python -m pip install -r environment/requirements-ml.txt
python -m src.data.download
python -m src.data.clean
python -m src.ml.train
```

`python -m src.data.clean` y `python -m src.ml.train --raw-data ...` descargan
automáticamente los CSV que falten antes de limpiar; añade `--no-download` para
desactivar esa descarga. Para limpiar y entrenar en un solo paso:

```bash
python -m src.ml.train --raw-data data/raw/DataCoSupplyChainDataset.csv
```

Para entrenar directamente desde un Parquet ya limpio:

```bash
python -m src.ml.train --data data/cleaned/orders.parquet
```

Sin `--data`, el entrenamiento usa la ruta de `data.cleaned_path` en
`src/ml/config.yaml` (`data/cleaned/orders.parquet` por defecto). Para comparar
con LightGBM:

```bash
python -m src.ml.compare
```

**Contrato de entrada del entrenamiento:** un fichero Parquet a nivel de pedido
con una columna por *feature* (incluido `order_timestamp`, segundos Unix para
ordenar temporalmente) y la columna `Late_delivery_risk` (0/1). Su ruta se
define en `config.yaml` (`data.cleaned_path`).

La limpieza valida la etiqueta y los atributos compartidos por pedido, agrega
las líneas a una fila por `Order Id` y guarda el Parquet definido en
`src/ml/config.yaml`. Solo conserva señales disponibles al crear el pedido:
timestamp y componentes derivados de la fecha, modo de envío, segmento, mercado,
región y agregados de sus artículos. Excluye identificadores, datos personales y
variables posteriores al envío. La entrada y la salida se pueden cambiar con
`--input` y `--output`.

El entrenamiento ordena los pedidos cronológicamente y reserva los segmentos
más recientes para validación (`validation_size`, 0.2) y prueba final
(`test_size`, 0.2), ambos configurables en `config.yaml`. Solo el segmento de
validación se usa para *early stopping*; las métricas se calculan una vez sobre
el segmento de prueba, que no participa en el entrenamiento.

Si ya existe un Parquet generado con una versión anterior de la limpieza,
regénéralo con `python -m src.data.clean` antes de entrenar para incluir
`order_timestamp`.

### Modelo y artefactos

El modelo principal es `XGBClassifier` con `objective: binary:logistic`, que
produce `P(retraso) ∈ [0,1]`. `/predict` expone esa probabilidad como
`delay_probability`; el porcentaje de riesgo es `100 × P` y `delay_risk` se
deriva con el umbral `model.threshold` (0.5 por defecto). LightGBM se mantiene
como modelo alternativo de comparación, no como artefacto desplegado.

`src.data.clean.build_shipment_features` aplica la misma agregación y
codificación al payload de un pedido, alineando las columnas con la lista de
*features* del artefacto. Las categorías no vistas se rellenan con cero; si un
grupo categórico queda vacío, se asigna la primera categoría conocida para dar
cobertura. La API carga el modelo nativo de XGBoost y su metadata al arrancar;
`MODEL_ARTIFACT_DIR` permite cambiar el directorio.

Los artefactos se guardan en `src/ml/artifacts/`:

- `delay_risk_xgb.json` (versionado): modelo en formato nativo de XGBoost,
  portable entre versiones. Se carga con
  `xgb.XGBClassifier().load_model(...)`.
- `model_metadata.json` (versionado): *features*, métricas, umbral, parámetros y
  nombres de los ficheros del modelo.
- `delay_risk_xgb.joblib` (local, ignorado por git): el `XGBClassifier` completo
  serializado con joblib, listo para usar desde Python/sklearn con
  `joblib.load(...)`. La API no lo necesita.
- `model_comparison.json` (local, ignorado por git): informe de comparación
  XGBoost/LightGBM.

FastAPI carga `delay_risk_xgb.json` y `model_metadata.json` desde ese directorio.
Si falta alguno, la API puede arrancar y `/health` sigue comprobando el servicio,
pero `/ingest` y `/predict` responden `503` hasta disponer de ambos. Docker monta
`src/ml/artifacts/` en solo lectura y el artefacto versionado ya está en esa
ruta, así que `docker compose up --build` predice sin pasos previos.

Para reentrenar, ejecuta `python -m src.ml.train` y commitea el nuevo
`delay_risk_xgb.json` junto con su `model_metadata.json`;
`tests/test_committed_artifact.py` falla si el artefacto deja de coincidir con
las *features* de `src/data/clean.py`. Para probar otro modelo sin tocar el repo,
apunta `MODEL_ARTIFACT_HOST_DIR` a otra carpeta con ambos ficheros.

### Comparación con LightGBM

`src/ml/compare.py` entrena un `LGBMClassifier` alternativo y lo compara con
XGBoost sobre el mismo *split* temporal, el mismo `seed` y una capacidad
equivalente (`max_depth: 6` / `num_leaves: 63`, mismo presupuesto de árboles,
`learning_rate`, `subsample`, `colsample_bytree` y `reg_lambda`). Ambos usan
solo el segmento de validación para *early stopping* y se evalúan una única vez
sobre el segmento de prueba.

El comando guarda `src/ml/artifacts/model_comparison.json` con las métricas de
cada modelo, sus hiperparámetros, el tiempo de entrenamiento/predicción y un
veredicto. La decisión se configura en `config.yaml`:

- `comparison.primary_metric` (`roc_auc` por defecto).
- `comparison.min_improvement`: margen mínimo que debe superar LightGBM para
  reemplazar a XGBoost (0.005 por defecto). Así se evita cambiar de modelo por
  diferencias que puedan ser ruido.

El campeón es XGBoost y el retador LightGBM. Se mantiene XGBoost salvo que
LightGBM mejore la métrica principal al menos en `min_improvement`; el campo
`verdict.reason` del informe deja constancia de la comparación y del tiempo de
entrenamiento de cada alternativa.

## Estructura del repositorio

```text
Grupo7-TFM-PlanetaFP/
├── .dockerignore
├── .env.example
├── .gitignore
├── Dockerfile
├── README.md
├── docker-compose.yml
├── data/
│   ├── raw/                       # CSV de Kaggle (ignorado por git)
│   └── cleaned/                   # Parquet generado (ignorado por git)
├── docker/
│   └── db/
│       └── init/                  # esquema y semilla SQL de PostgreSQL
├── docs/
│   ├── ACUERDO_DE_TRABAJO.md
│   ├── Fase0_Presentacion_alineacion_viabilidad_Grupo7.pdf
│   ├── Fase1_Grupo7.pdf
│   ├── Fase2_Grupo7.pdf
│   ├── arquitectura.png
│   └── arquitectura_nf4.md       # diagrama Mermaid editable
├── environment/
│   ├── requirements.txt
│   ├── requirements-api.txt
│   ├── requirements-dashboard.txt
│   └── requirements-ml.txt
├── scripts/
│   └── generate_db_seed.py        # genera el SQL de semilla desde el CSV local
├── src/
│   ├── __init__.py
│   ├── api/
│   │   ├── __init__.py
│   │   ├── inference.py
│   │   ├── main.py
│   │   ├── schemas.py
│   │   └── webhooks.py
│   ├── dashboard/
│   │   ├── api_client.py
│   │   ├── app.py
│   │   ├── filters.py
│   │   └── storage.py             # alertas, historial y vistas en PostgreSQL
│   ├── data/
│   │   ├── __init__.py
│   │   ├── clean.py
│   │   └── download.py
│   ├── db/
│   │   ├── __init__.py
│   │   └── client.py              # acceso SQL compartido API/dashboard
│   └── ml/
│       ├── __init__.py
│       ├── artifacts/
│       │   ├── delay_risk_xgb.json       # versionado
│       │   └── model_metadata.json       # versionado
│       ├── compare.py
│       ├── config.py
│       ├── config.yaml
│       ├── evaluate.py
│       ├── model.py
│       ├── pipeline.py
│       └── train.py
└── tests/
    ├── db_support.py
    ├── test_api.py
    ├── test_committed_artifact.py
    ├── test_compare.py
    ├── test_dashboard_api.py
    ├── test_dashboard_app.py
    ├── test_dashboard_db.py
    ├── test_dashboard_filters.py
    ├── test_dashboard_storage.py
    ├── test_data_cleaning.py
    ├── test_data_download.py
    ├── test_evaluate.py
    ├── test_inference.py
    ├── test_ingest_persistence.py
    ├── test_pipeline.py
    └── test_webhooks.py
```

Los directorios ignorados conservan sus `.gitkeep`. También se ignoran `.env`,
`.venv/`, `__pycache__/`, `.pytest_cache/`, los CSV de `data/raw/`, el Parquet
de `data/cleaned/` y los artefactos locales del modelo
(`delay_risk_xgb.joblib` y `model_comparison.json`).

El repositorio se organiza así:

- `docs/`: entregables y documentación.
- `data/`: datos del proyecto, separados en `raw/` (crudos) y `cleaned/`
  (limpios, generados); ambos directorios se ignoran por git.
- `docker/db/init/`: esquema y semilla SQL que inicializan PostgreSQL.
- `environment/`: configuración para reproducir el entorno.
- `scripts/`: utilidades de soporte, como la generación del SQL de semilla.
- `src/api/`: API FastAPI, esquemas Pydantic, inferencia y webhooks.
- `src/dashboard/`: dashboard Streamlit, cliente HTTP, filtros y almacenamiento
  PostgreSQL de alertas y vistas guardadas.
- `src/data/`: descarga y limpieza del dataset.
- `src/db/`: acceso SQL compartido por la API y el dashboard.
- `src/ml/`: entrenamiento, evaluación, comparación y artefactos del modelo.
- `tests/`: pruebas automatizadas.

## Arquitectura

![Arquitectura NF4 con los flujos de predicción, persistencia y entrenamiento](docs/arquitectura.png)

- El dashboard Streamlit consulta los pedidos en PostgreSQL y usa datos de
  ejemplo como alternativa si no hay pedidos disponibles. Guarda en esa misma
  base los estados y el historial de alertas, además de los filtros guardados.
  El formulario envía el pedido a `POST /predict`.
- FastAPI carga el modelo XGBoost y sus metadatos al arrancar. Tanto
  `POST /predict` como `POST /ingest` ejecutan la inferencia y pueden emitir
  un webhook si el riesgo es alto y hay un destino configurado.
  Solo `POST /ingest` guarda el pedido y su predicción en PostgreSQL.
- El entrenamiento se ejecuta fuera de línea con datos históricos de DataCo.
  Produce el modelo y los metadatos que Docker Compose monta en la API.

## API de ingesta y predicción

| Endpoint | Método | Descripción |
| --- | --- | --- |
| `/health` | `GET` | Comprueba que el servicio está vivo. No requiere el modelo. |
| `/ingest` | `POST` | Valida un envío, ejecuta la misma transformación de *features* que el modelo, guarda el pedido en la base de datos y devuelve el envío junto con la predicción y el `shipment_id` asignado. |
| `/predict` | `POST` | Valida el mismo contrato y devuelve la predicción del modelo. No persiste registros. |

Ambos endpoints de inferencia responden `503 Service Unavailable` si el
artefacto no está configurado; no generan predicciones simuladas. Un payload
inválido responde `422` antes de comprobar la disponibilidad del modelo.

`POST /ingest` guarda el pedido y sus líneas en la base de datos; la respuesta
incluye `shipment_id`, el identificador asignado al registro. `POST /predict`
valida el mismo contrato y devuelve solo la predicción, sin escribir nada.

El histórico de pedidos está en PostgreSQL y el dashboard lo consulta
directamente. Los pedidos enviados a `/ingest` se añaden a ese histórico y
aparecen en el panel con `source = 'ingest'` y estado `Estimado` (es una
previsión, no un resultado de entrega confirmado). La API requiere una URL
PostgreSQL válida para arrancar y cada ingesta guarda el pedido y su predicción.

La respuesta indica `delay_risk` como aviso preventivo cuando la probabilidad
alcanza el umbral configurado (0.5 en el artefacto de referencia); no confirma
que el pedido vaya a retrasarse. También devuelve la probabilidad y el umbral
aplicado. El equipo revisará el equilibrio entre falsas alarmas y retrasos no
detectados antes de cambiarlo.

Ejemplo de respuesta:

```json
{
  "delay_risk": false,
  "delay_probability": 0.3477,
  "threshold": 0.5,
  "interpretation": "Aviso preventivo, no confirmación de que el pedido vaya a retrasarse."
}
```

### Contrato frente a DataCo

El dataset se obtiene de
[DataCo SMART SUPPLY CHAIN FOR BIG DATA ANALYSIS](https://www.kaggle.com/datasets/shashwatwork/dataco-smart-supply-chain-for-big-data-analysis)
(licencia CC0 1.0). La API se ha contrastado con
`DataCoSupplyChainDataset.csv` (53 columnas, 180.519 filas y 65.752 pedidos
distintos). Cada fila representa un artículo de pedido; los pedidos tienen entre
uno y cinco artículos en este dataset. Por eso, la API recibe atributos comunes
del pedido y una lista `order_items`. El CSV no se incluye en el repositorio.

| Campo de API | Columna de DataCo |
| --- | --- |
| `order_date` | `order date (DateOrders)`; la API requiere fecha ISO 8601 |
| `shipping_mode` | `Shipping Mode` |
| `customer_segment` | `Customer Segment` |
| `market` | `Market` |
| `order_region` | `Order Region` |
| `order_items[].product_category_id` | `Product Category Id` |
| `order_items[].product_price` | `Order Item Product Price` |
| `order_items[].order_item_quantity` | `Order Item Quantity` |
| `order_items[].order_item_discount` | `Order Item Discount` |

El contrato contiene solo atributos disponibles al crear el pedido y excluye
identificadores personales y variables de resultado que podrían causar fuga de
información. La API transforma estos campos al mismo conjunto de *features* del
modelo antes de ejecutar la inferencia. Los esquemas usan `extra="forbid"` y
límites numéricos estrictos, por lo que los campos inesperados o inválidos
responden `422` por diseño.

La etiqueta objetivo es `Late_delivery_risk`, pero no se acepta como dato de
entrada. También se excluyen del contrato las variables posteriores al envío
(por ejemplo, `Days for shipping (real)`, `Delivery Status` y
`shipping date (DateOrders)`), además de datos personales y vinculables como
`Customer Email`, `Customer Fname`, `Customer Lname`, `Customer Password`,
`Customer Street`, `Customer Zipcode`, `Customer Id` y `Order Customer Id`.
El CSV crudo no se debe subir al repositorio; su ruta local está protegida en
`.gitignore`. En DataCo las filas de un mismo pedido comparten la etiqueta
`Late_delivery_risk`; el modelo actual entrena y predice a nivel de pedido.

### Alertas por webhook

Cuando una predicción activa `delay_risk` (probabilidad igual o superior al
umbral del modelo), tanto `/ingest` como `/predict` envían una notificación HTTP
POST a `WEBHOOK_URL`, si está configurada. El payload incluye el evento
`shipment.delay_risk.preventive_alert`, los datos validados del pedido y la
probabilidad, umbral e interpretación preventiva de la predicción; no incluye
identificadores ni datos personales. El aviso es preventivo, no una confirmación
de retraso.

`WEBHOOK_MAX_ATTEMPTS` configura los intentos (por defecto, 3). Se reintentan
fallos de transporte y respuestas HTTP 408, 429 y 5xx, con espera exponencial y
timeout de 5 segundos por intento. Otros errores HTTP se registran sin reintento.
Si el destino falla después de los reintentos, se registra el error y la API
conserva la respuesta de inferencia. Sin `WEBHOOK_URL`, las predicciones se
devuelven normalmente y no se envía ninguna alerta. El envío usa I/O asíncrona,
pero se completa antes de responder, por lo que los reintentos pueden aumentar
la latencia de esa petición.

En Docker Compose, `WEBHOOK_URL` y `WEBHOOK_MAX_ATTEMPTS` se leen de `.env` y se
pasan al contenedor de la API. En local, expórtalas en la terminal.

## Dashboard

El dashboard requiere `DATABASE_URL` para PostgreSQL, inicializa sus tablas de
estado y consulta el histórico. Cuando no puede cargar pedidos, puede mostrar
datos de ejemplo; para guardar alertas y filtros necesita una conexión
disponible a PostgreSQL.

- Filtros laterales por rango de fechas, nivel de riesgo, región y búsqueda por
  identificador o estado.
- Indicadores operativos, mapa, gráfico de riesgo por región y comparación entre
  periodos.
- Gestión de alertas preventivas (asignación, notas y transiciones) y vistas de
  filtros guardadas, persistidas en PostgreSQL junto con los pedidos.
- Un formulario de simulación que envía un pedido real a `/predict` y muestra
  la probabilidad, el umbral y el nivel de riesgo devueltos por la API.
- Una tabla de envíos recientes afectada por los filtros, con exportación a CSV
  e informe operativo en Markdown.

La documentación interactiva de la API está disponible en
`http://127.0.0.1:8000/docs`. Para ejecutar el panel en local, instala
`environment/requirements-dashboard.txt`, configura `DATABASE_URL` para
PostgreSQL y usa `streamlit run src/dashboard/app.py`. La suite también usa
PostgreSQL, mediante un esquema temporal aislado por prueba.

El formulario de simulación ejecuta inferencia real contra la API. Los pedidos,
las alertas, su historial y los filtros guardados comparten PostgreSQL y se
sincronizan entre las instancias del dashboard que usan la misma base de datos.
Docker Compose levanta tres servicios: `api` (FastAPI), `dashboard` (Streamlit) y
`db` (PostgreSQL 16). El panel comprueba la API y consulta el histórico de
pedidos directamente en PostgreSQL mediante la red interna de Compose; los datos
crudos y las pruebas se excluyen del contexto de construcción.

Antes del primer arranque, copia la plantilla y sustituye la contraseña de
ejemplo por un valor propio. El `.env` real está gitignored; no se sube al repo.

```powershell
Copy-Item .env.example .env   # ajusta POSTGRES_PASSWORD
docker compose up --build
```

La API queda disponible en `http://localhost:8000` y el dashboard en
`http://localhost:8501`. PostgreSQL se publica **solo en `127.0.0.1`**
(`POSTGRES_PORT`, por defecto `5432`): la API y el dashboard acceden por la red
interna de Compose (`db:5432`) y el mapeo en loopback permite usar clientes del
host (TablePlus, DBeaver, `psql`) sin exponer la base de datos a la LAN.
Compose exige `POSTGRES_DB`, `POSTGRES_USER` y `POSTGRES_PASSWORD` en `.env` (sin
valores por defecto versionados) y espera a que `api` y `db` superen sus
*healthchecks* antes de iniciar el panel. Los puertos del host se cambian con
`API_PORT`, `DASHBOARD_PORT` y `POSTGRES_PORT`.

El Dockerfile define objetivos de construcción independientes (`api` y
`dashboard`) sobre `python:3.10-slim`. Ambos comparten `src/db/client.py` e
instalan SQLAlchemy y psycopg: la API escribe los pedidos que llegan a `/ingest`
y el dashboard solo lee. `/predict` no accede a la base de datos.

#### Base de datos de ejemplo

La base de datos se inicializa con `docker/db/init/01_schema.sql` y
`docker/db/init/02_sample_orders.sql`, que se montan en
`/docker-entrypoint-initdb.d`. Los scripts solo se ejecutan **cuando el volumen
`pgdata` está vacío**; los datos sobreviven a `docker compose down`, pero no a
`docker compose down -v`.

La semilla contiene **24 pedidos reales de DataCo** (73 líneas) elegidos de forma
determinista y estratificados por `Late_delivery_risk`. Solo incluye el contrato
de `/predict`, `Order Id`/`Order Item Id` y la etiqueta histórica: no hay nombres,
correos, identificadores de cliente ni direcciones. La probabilidad de retraso se
calculó offline con el modelo versionado; `risk_level` aplica los cubos visuales
del dashboard (`Alto ≥ 0,65`, `Medio ≥ 0,4`), distintos del umbral del modelo
(`0,5`). La tabla `regions` guarda coordenadas orientativas por región de DataCo
para el mapa.

Para regenerar el SQL de semilla desde el CSV local (gitignored):

```bash
.venv/bin/python -m scripts.generate_db_seed
```

Variables relacionadas:

- `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`: obligatorias en `.env`;
  `.env.example` solo contiene un marcador de posición y Compose no tiene
  *defaults* para ellas.
- `DATABASE_URL`: la usan tanto la API como Streamlit cuando se ejecutan fuera
  de Docker. Compose la construye a partir de las variables anteriores usando el
  host `db`.
- `POSTGRES_PORT`: puerto publicado en el host para PostgreSQL; por defecto
  `5432`. El mapeo se ata a `127.0.0.1`, de modo que la base de datos **no queda
  accesible desde otras interfaces de red**. Sirve para conectar clientes
  gráficos o ejecuciones locales:

  | Campo | Valor |
  | --- | --- |
  | Host | `127.0.0.1` |
  | Puerto | `POSTGRES_PORT` (`5432`) |
  | Base de datos | `POSTGRES_DB` (`supplychain`) |
  | Usuario | `POSTGRES_USER` (`app`) |
  | Contraseña | `POSTGRES_PASSWORD` |

  Si prefieres no publicar nada, sigue funcionando
  `docker compose exec db psql`. No cambies el mapeo a `"5432:5432"` sin IP de
  host: eso sí expondría la base de datos a la red local.

Consultas útiles (ajusta usuario y base de datos si cambiaste los valores):

```bash
docker compose exec db psql -U app -d supplychain -c "SELECT COUNT(*) FROM shipments;"
docker compose exec db psql -U app -d supplychain -c \
  "SELECT shipment_id, order_date, source, risk_level, status FROM shipments WHERE source = 'ingest';"
docker compose logs -f db
docker compose down -v   # borra el volumen y vuelve a cargar la semilla
```

Para comprobar que un pedido se registra de extremo a extremo:

```bash
curl -sS -X POST http://localhost:8000/ingest \
  -H 'Content-Type: application/json' \
  -d '{"order_date":"2026-10-16T10:30:00Z","shipping_mode":"Standard Class","customer_segment":"Consumer","market":"Europe","order_region":"Western Europe","order_items":[{"product_category_id":12,"product_price":49.99,"order_item_quantity":2,"order_item_discount":5.0}]}'
```

El dashboard muestra el número de pedidos y el rango de fechas leídos de
PostgreSQL, aplica los filtros en SQL y muestra un estado vacío explícito si no
hay pedidos. Los pedidos registrados por `/ingest` aparecen junto a la semilla
al actualizar la vista. Las coordenadas del mapa vienen de la tabla `regions`.

Los pedidos, las predicciones, las alertas, su historial y las vistas guardadas
se almacenan en PostgreSQL. El dashboard crea sus tablas de estado de forma
idempotente al arrancar. No se configura ningún otro almacén persistente.

## Flujo de trabajo

El equipo trabaja con GitFlow: las tareas se desarrollan en ramas
`feature/<tarea>`, se revisan mediante PR hacia `develop` y las entregas se
integran en `main` con su correspondiente *tag*. `main` solo recibe versiones
preparadas para entrega. El acuerdo completo está en
[`docs/ACUERDO_DE_TRABAJO.md`](docs/ACUERDO_DE_TRABAJO.md).

## Solución de problemas

- **`/predict` o `/ingest` responden 503**: comprueba que existen
  `src/ml/artifacts/delay_risk_xgb.json` y
  `src/ml/artifacts/model_metadata.json`, y que `MODEL_ARTIFACT_DIR` apunta al
  directorio que los contiene.
- **El dashboard no conecta con la API**: revisa `API_BASE_URL`. En local debe
  apuntar a `http://127.0.0.1:8000`; en Compose se configura automáticamente a
  `http://api:8000`.
- **Puerto ocupado**: cambia `API_PORT` o `DASHBOARD_PORT` en `.env` para
  Compose, o usa `--port` en `uvicorn` y `--server.port` en `streamlit` para
  ejecución local.
- **Faltan datos para entrenar**: ejecuta `python -m src.data.download` y
  después `python -m src.data.clean`. La aplicación que sirve predicciones no
  necesita estos pasos.
- **Error al importar `src.api`**: ejecuta los comandos desde la raíz del
  repositorio, no desde `src/` ni desde `tests/`.

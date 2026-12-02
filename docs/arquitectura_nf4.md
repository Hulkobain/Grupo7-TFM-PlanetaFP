# Arquitectura NF4

El dashboard y la API comparten PostgreSQL. Los pedidos y predicciones, junto
con el estado de alertas, su historial y los filtros guardados, se persisten en
la misma base de datos. El entrenamiento es offline y el modelo se monta como
artefacto de solo lectura en la API.

<!-- mermaid-checked: no \n, no em-dash/en-dash, no {} in labels, subgraphs are id["label"], arrows are -->|"label"|, all subgraphs closed by end, ids unique -->
```mermaid
flowchart TD
    subgraph Inputs["Clientes y fuentes"]
        Browser["Navegador"]
        IngestClient["Cliente de ingesta"]
        Webhook["Destino webhook opcional"]
        DataCo["Dataset DataCo"]
    end

    subgraph Runtime["Docker Compose local"]
        subgraph UI["Presentacion"]
            Dashboard["Dashboard Streamlit"]
        end
        subgraph API["Servicio de inferencia"]
            FastAPI["FastAPI REST"]
            Model["Artefactos XGBoost JSON"]
        end
        subgraph Persistence["Persistencia compartida"]
            PostgreSQL[("PostgreSQL 16")]
        end
    end

    subgraph Training["Entrenamiento offline"]
        ETL["Limpieza y agregacion por pedido"]
        Train["Entrenamiento y evaluacion temporal"]
    end

    Browser -->|"usa"| Dashboard
    Dashboard -->|"POST predict y GET health"| FastAPI
    FastAPI -->|"respuesta de prediccion"| Dashboard
    IngestClient -->|"POST ingest"| FastAPI
    FastAPI -->|"guarda pedido y prediccion"| PostgreSQL
    Dashboard -->|"consulta pedidos"| PostgreSQL
    Dashboard -->|"guarda alertas, historial y filtros"| PostgreSQL
    Model -->|"carga de solo lectura al iniciar"| FastAPI
    FastAPI -.->|"notifica riesgo alto si se configura"| Webhook
    DataCo -->|"CSV historico"| ETL
    ETL -->|"datos por pedido"| Train
    Train -->|"modelo y metadata versionados"| Model
```

## Persistencia

| Datos | Almacenamiento | Escrituras |
| --- | --- | --- |
| Pedidos, líneas y predicciones | PostgreSQL, tablas `shipments` y `order_items` | API `POST /ingest` |
| Alertas y cambios de estado | PostgreSQL, tablas `operational_alerts` y `alert_events` | Dashboard Streamlit |
| Filtros guardados | PostgreSQL, tabla `filter_presets` | Dashboard Streamlit |

El dashboard crea las tablas de su estado de forma idempotente al arrancar.
PostgreSQL es el único almacén persistente del sistema.

## Componentes y comunicaciones

- Streamlit consulta el endpoint de salud e invoca `/predict`; consulta
  PostgreSQL para los pedidos y para todas las operaciones de gestión de alertas
  y filtros guardados.
- FastAPI carga el modelo XGBoost y su metadata al iniciar. `/predict` no
  persiste pedidos; `/ingest` ejecuta la predicción y persiste el pedido y el
  resultado en PostgreSQL.
- El entrenamiento DataCo es offline. Publica el artefacto y la metadata que la
  API monta en modo de solo lectura.
- El webhook solo se envía cuando existe `WEBHOOK_URL` y se alcanza el umbral
  preventivo configurado.

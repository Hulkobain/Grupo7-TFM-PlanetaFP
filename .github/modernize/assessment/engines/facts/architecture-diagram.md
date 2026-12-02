# Architecture Diagram

The application combines a Streamlit dashboard, a FastAPI prediction and ingestion service, and shared PostgreSQL storage. All operational and dashboard state is persisted in PostgreSQL; model training is an offline process.

## Application Architecture

<!-- mermaid-checked: no \n, no em-dash/en-dash, no {} in labels, subgraphs are id["label"], arrows are -->|"label"|, all subgraphs closed by end, ids unique -->
```mermaid
flowchart TD
    subgraph ClientLayer["Client Layer"]
        Browser["Web Browser"]
        IngestClient["ERP or WMS Client"]
    end
    subgraph Runtime["Docker Compose Runtime"]
        subgraph Presentation["Presentation Layer"]
            Dashboard["Streamlit Dashboard"]
        end
        subgraph ApiLayer["API Layer"]
            FastAPI["FastAPI REST"]
            Model["XGBoost Model Artifact"]
        end
        subgraph DataLayer["Data Layer"]
            PostgreSQL[("PostgreSQL 16")]
        end
    end
    subgraph Offline["Offline Training"]
        DataCo["DataCo CSV Dataset"]
        Pipeline["ETL and Model Training"]
    end
    subgraph Integrations["External Integrations"]
        Webhook["Optional Webhook"]
    end

    Browser -->|"uses"| Dashboard
    Dashboard -->|"health and prediction requests"| FastAPI
    Dashboard -->|"reads operational records"| PostgreSQL
    IngestClient -->|"submits orders"| FastAPI
    FastAPI -->|"predicts and stores ingested orders"| PostgreSQL
    Model -->|"loaded at API startup"| FastAPI
    FastAPI -.->|"sends high risk notifications"| Webhook
    DataCo -->|"historical data"| Pipeline
    Pipeline -->|"produces model artifact"| Model
```

### Technology Stack Summary

| Layer | Technology | Version | Purpose |
| --- | --- | --- | --- |
| Presentation | Streamlit, Folium | Streamlit >=1.40,<2.0; Folium 0.20.x | Dashboard, charts, and regional map |
| API | FastAPI, Pydantic, Uvicorn | FastAPI >=0.115,<1.0; Pydantic 2.x | Input validation, prediction, and ingestion endpoints |
| Data access | SQLAlchemy, psycopg | SQLAlchemy 2.x; psycopg 3.x | Shared PostgreSQL access |
| Persistence | PostgreSQL | 16 | Orders, predictions, alerts, alert history, and saved filters |
| Machine learning | XGBoost, scikit-learn | XGBoost 2.x; scikit-learn 1.x | Offline training and online prediction |
| Runtime | Docker Compose, Python | Compose v2; Python 3.10 | Local application orchestration |

### Data Storage & External Services

PostgreSQL is the only persistent data store. The API writes orders, order items, and predictions through `/ingest`; the dashboard reads those records and writes alert assignments, status history, notes, and saved filters. Training uses the historical DataCo dataset offline, and the resulting model artifact is mounted read-only by the API. An outbound webhook is optional and is used only for high-risk notifications when configured.

### Key Architectural Decisions

- Both services use the same PostgreSQL database so operational orders and dashboard follow-up are shared.
- Runtime database connections are restricted to PostgreSQL; Compose exposes it only on the local loopback interface.
- Model training is separate from serving; the API loads the versioned artifact at startup.

## Component Relationships

<!-- mermaid-checked: no \n, no em-dash/en-dash, no {} in labels, subgraphs are id["label"], arrows are -->|"label"|, all subgraphs closed by end, ids unique -->
```mermaid
flowchart LR
    subgraph cPresentation["Presentation"]
        cDashboard["Streamlit Dashboard"]
    end
    subgraph cBusiness["Application Logic"]
        cApi["FastAPI Routes"]
        cSchemas["Pydantic Schemas"]
        cInference["Inference Service"]
        cWebhook["Webhook Client"]
    end
    subgraph cDataAccess["Data Access"]
        cDbClient["Shipment Database Client"]
        cDashboardStore["Dashboard State Storage"]
    end
    subgraph cInfrastructure["Infrastructure"]
        cPostgreSQL[("PostgreSQL")]
        cModel["Model Artifact"]
    end

    cDashboard -->|"health and prediction calls"| cApi
    cDashboard -->|"reads orders"| cDbClient
    cDashboard -->|"manages alerts and filters"| cDashboardStore
    cApi -->|"validates request data"| cSchemas
    cApi -->|"requests a prediction"| cInference
    cApi -->|"stores ingested orders"| cDbClient
    cInference -->|"loads model"| cModel
    cDbClient -->|"reads and writes orders"| cPostgreSQL
    cDashboardStore -->|"writes shared dashboard state"| cPostgreSQL
    cApi -.->|"sends high risk event"| cWebhook
```

### Component Inventory

| Component | Layer | Type | Responsibility |
| --- | --- | --- | --- |
| Streamlit Dashboard | Presentation | Web application | Displays operational records and manages alert state and saved filters |
| FastAPI Routes | Application Logic | REST API | Serves health, prediction, and order-ingestion endpoints |
| Pydantic Schemas | Application Logic | Request and response models | Validates API payloads and defines response shapes |
| Inference Service | Application Logic | Model service | Loads the XGBoost artifact and evaluates prediction requests |
| Webhook Client | Application Logic | Optional integration | Sends configured notifications for high-risk predictions |
| Shipment Database Client | Data Access | SQLAlchemy Core client | Reads operational data and transactionally stores ingested orders |
| Dashboard State Storage | Data Access | SQLAlchemy Core storage | Persists alerts, alert events, and filter presets |
| PostgreSQL | Infrastructure | Relational database | Shared persistent storage for operational and dashboard data |
| Model Artifact | Infrastructure | Versioned file | Provides the trained model loaded by the API |

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
import logging
import os

import httpx
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from src.db.client import create_db_engine, record_shipment

from .inference import InferenceService, load_inference_service
from .schemas import HealthResponse, IngestResponse, PredictionResponse, ShipmentFeatures
from .webhooks import is_webhook_configured, send_high_risk_alert

logger = logging.getLogger(__name__)


def create_webhook_client() -> httpx.AsyncClient:
    return httpx.AsyncClient()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    app.state.inference_service = load_inference_service()

    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise ValueError("DATABASE_URL debe apuntar a PostgreSQL.")
    app.state.db_engine = create_db_engine(database_url)
    try:
        async with create_webhook_client() as webhook_client:
            app.state.webhook_client = webhook_client
            yield
    finally:
        app.state.db_engine.dispose()


app = FastAPI(
    title="Smart Supply Chain Risk AI API",
    description="API de validación e inferencia de riesgo de retraso de envíos.",
    version="0.1.0",
    lifespan=lifespan,
)


@app.get("/health", response_model=HealthResponse, tags=["health"])
def health() -> HealthResponse:
    return HealthResponse(status="ok")


async def _predict(
    shipment: ShipmentFeatures,
    request: Request,
) -> PredictionResponse:
    inference_service: InferenceService | None = getattr(
        request.app.state,
        "inference_service",
        None,
    )
    if inference_service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Prediction model is not configured.",
        )
    prediction = inference_service.predict(shipment.model_dump(mode="python"))
    if prediction.delay_risk and is_webhook_configured():
        webhook_client: httpx.AsyncClient = request.app.state.webhook_client
        try:
            await send_high_risk_alert(
                shipment.model_dump(mode="json"),
                prediction.model_dump(
                    mode="json",
                    exclude={"feature_contributions"},
                ),
                webhook_client,
            )
        except (httpx.HTTPError, ValueError):
            logger.exception(
                "Could not deliver preventive high-risk webhook; returning prediction"
            )
    return prediction


@app.post(
    "/ingest",
    response_model=IngestResponse,
    status_code=status.HTTP_200_OK,
    tags=["shipments"],
)
async def ingest_shipment(
    shipment: ShipmentFeatures,
    request: Request,
) -> JSONResponse:
    prediction = await _predict(shipment, request)

    try:
        shipment_id = record_shipment(
            request.app.state.db_engine,
            shipment.model_dump(mode="json"),
            prediction.model_dump(mode="json"),
        )
    except SQLAlchemyError:
        logger.exception("No se pudo registrar el pedido recibido")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se pudo registrar el pedido.",
        )

    response = IngestResponse(
        status="processed",
        shipment=shipment,
        prediction=prediction,
        shipment_id=shipment_id,
    )
    return JSONResponse(content=response.model_dump(mode="json", exclude_none=True))


@app.post(
    "/predict",
    response_model=PredictionResponse,
    response_model_exclude_none=True,
    tags=["predictions"],
)
async def predict_shipment(
    shipment: ShipmentFeatures,
    request: Request,
) -> PredictionResponse:
    return await _predict(shipment, request)

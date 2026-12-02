FROM python:3.10-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --create-home app

FROM base AS api

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*
COPY environment/requirements-api.txt .
RUN pip install --no-cache-dir -r requirements-api.txt
COPY --chown=app:app src/__init__.py ./src/__init__.py
COPY --chown=app:app src/api/ ./src/api/
COPY --chown=app:app src/data/ ./src/data/
COPY --chown=app:app src/db/ ./src/db/
RUN mkdir -p src/ml/artifacts && chown -R app:app src/ml
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM base AS dashboard

ENV PYTHONPATH=/app

COPY environment/requirements-dashboard.txt .
RUN pip install --no-cache-dir -r requirements-dashboard.txt
COPY --chown=app:app src/__init__.py ./src/__init__.py
COPY --chown=app:app src/dashboard/ ./src/dashboard/
COPY --chown=app:app src/db/ ./src/db/
COPY --chown=app:app .streamlit/ .streamlit/
RUN mkdir -p /persistent && chown -R app:app /persistent
USER 10001:10001
EXPOSE 8501
CMD ["streamlit", "run", "src/dashboard/app.py", "--server.address=0.0.0.0", "--server.port=8501"]

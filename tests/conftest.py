import os
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, URL, make_url

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def _load_env_file() -> None:
    """Carga `.env` sin sobrescribir variables ya exportadas en la terminal."""
    if not ENV_FILE.is_file():
        return
    for raw_line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if key and key not in os.environ:
            os.environ[key] = value.strip().strip('"').strip("'")


_load_env_file()


@pytest.fixture
def postgres_engine() -> Iterator[Engine]:
    database_url = (
        os.getenv("TEST_DATABASE_URL") or os.getenv("DATABASE_URL") or ""
    ).strip()
    if not database_url:
        pytest.skip(
            "Define TEST_DATABASE_URL o DATABASE_URL con una conexión PostgreSQL "
            "para ejecutar las pruebas de base de datos."
        )

    url = make_url(database_url)
    if url.get_backend_name() != "postgresql":
        pytest.fail("TEST_DATABASE_URL debe apuntar a PostgreSQL.")

    schema = f"test_{uuid4().hex}"
    admin_engine = create_engine(url, pool_pre_ping=True)
    engine = None
    schema_created = False
    try:
        with admin_engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        schema_created = True

        test_url: URL = url.update_query_dict(
            {"options": f"-csearch_path={schema}"}
        )
        engine = create_engine(test_url, pool_pre_ping=True)
        yield engine
    finally:
        if engine is not None:
            engine.dispose()
        if schema_created:
            with admin_engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        admin_engine.dispose()

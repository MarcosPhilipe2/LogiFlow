"""Protege a compatibilidade entre FastAPI e OpenTelemetry na inicialização e nas requisições."""

from importlib.metadata import version

from fastapi import FastAPI
from fastapi.testclient import TestClient
from opentelemetry._logs import get_logger


def test_assinatura_opentelemetry_compativel_com_fastapi():
    # FastAPI 0.162 chama get_logger com versão e provider posicionais.
    logger = get_logger("logiflow-regression", version("fastapi"), None, schema_url="https://opentelemetry.io/schemas/1.11.0")
    assert logger is not None


def test_fastapi_processa_requisicao_sem_erro_de_telemetria():
    app = FastAPI()

    @app.get("/health")
    def health():
        return {"status": "ok"}

    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

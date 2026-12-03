import logging

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.protecao import LimitadorPorCliente
from app.seguranca_http import SegurancaHTTP


@pytest.mark.parametrize("rota,codigo", [("/interface", 200), ("/status", 200), ("/pedidos", 401), ("/inexistente", 404)])
def test_cabecalhos(client, rota, codigo):
    resposta = client.get(rota)
    assert resposta.status_code == codigo
    h = resposta.headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"
    assert h["referrer-policy"] == "no-referrer"
    assert h["cache-control"] == "no-store"
    assert "script-src 'self';" in h["content-security-policy"]
    assert "frame-ancestors 'none'" in h["content-security-policy"]


@pytest.mark.parametrize("rota", ["/docs", "/redoc", "/openapi.json"])
def test_documentacao_desativada(client, rota):
    assert client.get(rota).status_code == 404


def test_status_banco_restrito(client, admin, consulta):
    assert client.get("/database/status").status_code == 401
    assert client.get("/database/status", headers=consulta).status_code == 403
    resposta = client.get("/database/status", headers=admin)
    assert resposta.status_code == 200
    assert "banco" not in resposta.json()


def test_hsts_producao():
    app = FastAPI()
    app.add_middleware(SegurancaHTTP, producao=True)
    assert TestClient(app).get("/inexistente").headers["strict-transport-security"] == "max-age=31536000"


def test_limite_memoria():
    limitador = LimitadorPorCliente(60, 3)
    limitador.MAX_BALDES = 2
    assert limitador.consumir("a") == 0
    assert limitador.consumir("b") == 0
    assert limitador.consumir("c") > 0
    assert len(limitador.baldes) == 2
    assert limitador.consumir("a") == 0


def test_logs_sem_credenciais(client, login, caplog):
    with caplog.at_level(logging.INFO, logger="logiflow.seguranca"):
        resposta = login("admin")
        assert resposta.status_code == 200
        token = resposta.json()["access_token"]
        assert client.post("/auth/logout", headers={"Authorization": "Bearer " + token}).status_code == 200
        assert client.post("/auth/login", data={"username": "nome-ficticio", "password": "senha-ficticia-secreta"}).status_code == 401
    assert "login_sucesso" in caplog.text
    assert "logout usuario_id=" in caplog.text
    assert "acesso_recusado status=401" in caplog.text
    assert token not in caplog.text
    assert "senha-ficticia-secreta" not in caplog.text
    assert "nome-ficticio" not in caplog.text

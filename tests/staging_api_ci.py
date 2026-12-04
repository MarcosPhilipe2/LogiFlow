"""Teste funcional da API com PostgreSQL descartável do GitHub Actions."""
import os
import sys
from pathlib import Path

# Ao executar por caminho, o diretório tests/ vira sys.path[0].
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.engine import make_url


def main():
    url = make_url(os.environ["DATABASE_URL"])
    if (
        os.getenv("GITHUB_ACTIONS") != "true"
        or url.host != "127.0.0.1"
        or url.database != "logiflow_api_ci"
    ):
        raise RuntimeError("Teste permitido somente no PostgreSQL local e descartável do CI")

    from scripts.criar_admin import criar_administrador
    from app.main import app
    from fastapi.testclient import TestClient

    assert criar_administrador(), "Administrador fictício do CI não foi criado"

    with TestClient(app) as client:
        assert client.get("/status").status_code == 200
        assert client.get("/pedidos").status_code == 401
        assert client.post(
            "/auth/login",
            data={
                "username": "ci-admin",
                "password": os.environ["LOGIFLOW_ADMIN_SENHA"] + "-incorreta",
            },
        ).status_code == 401
        login = client.post(
            "/auth/login",
            data={"username": "ci-admin", "password": os.environ["LOGIFLOW_ADMIN_SENHA"]},
        )
        assert login.status_code == 200, login.text[:300]
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        assert client.get("/auth/me", headers=headers).status_code == 200

        pedido = client.post(
            "/pedidos",
            headers=headers,
            json={
                "numero_pedido": "CI-PED-001",
                "cliente": "Cliente Fictício",
                "cidade": "Uberlândia",
                "uf": "MG",
                "peso": 10,
                "valor_total": 125,
            },
        )
        assert pedido.status_code == 201, pedido.text[:300]
        pedido_id = pedido.json()["id"]
        duplicado = client.post(
            "/pedidos",
            headers=headers,
            json={
                "numero_pedido": "CI-PED-001", "cliente": "Cliente Fictício",
                "cidade": "Uberlândia", "uf": "MG", "peso": 10, "valor_total": 125,
            },
        )
        assert duplicado.status_code == 409, duplicado.text[:300]

        carga = client.post(
            "/cargas", headers=headers,
            json={"numero_carga": "CI-CARGA-001", "transportadora": "Transporte CI"},
        )
        assert carga.status_code == 201, carga.text[:300]
        carga_id = carga.json()["id"]
        vinculo = client.post(
            f"/cargas/{carga_id}/pedidos/{pedido_id}", headers=headers,
        )
        assert vinculo.status_code == 200, vinculo.text[:300]
        assert client.get("/dashboard/resumo", headers=headers).status_code == 200
        assert client.get(f"/pedidos/{pedido_id}/historico", headers=headers).status_code == 200

        assert client.post("/auth/logout", headers=headers).status_code == 200
        assert client.get("/auth/me", headers=headers).status_code == 401
    print("API PostgreSQL: login, CRUD, vínculo, dashboard, histórico, logout aprovados")


if __name__ == "__main__":
    main()

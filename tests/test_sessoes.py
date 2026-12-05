import jwt

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY
from app.models.sessao import Sessao


def test_logout_revoga_apenas_sessao_atual(client, login, fabrica_sessao):
    def entrar():
        resposta = login("admin")
        assert resposta.status_code == 200
        return {"Authorization": "Bearer " + resposta.json()["access_token"]}

    primeira, segunda = entrar(), entrar()
    assert primeira != segunda
    token = primeira["Authorization"].split(" ", 1)[1]
    jti = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])["jti"]
    with fabrica_sessao() as db:
        assert db.get(Sessao, jti) is not None

    assert client.post("/auth/logout", headers=primeira).status_code == 200
    assert client.get("/auth/me", headers=primeira).status_code == 401
    assert client.get("/pedidos", headers=primeira).status_code == 401
    assert client.get("/auth/me", headers=segunda).status_code == 200
    with fabrica_sessao() as db:
        assert db.get(Sessao, jti) is None


def test_logout_exige_autenticacao(client):
    assert client.post("/auth/logout").status_code == 401


def test_token_assinado_sem_sessao_registrada(client, admin):
    token = admin["Authorization"].split(" ", 1)[1]
    payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    payload["jti"] = "00000000-0000-4000-8000-000000000000"
    invalido = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    assert client.get("/auth/me", headers={"Authorization": "Bearer " + invalido}).status_code == 401

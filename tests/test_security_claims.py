import jwt
import pytest

from app.config import JWT_ALGORITHM, JWT_SECRET_KEY


@pytest.mark.parametrize("claim", ["exp", "iat", "sub", "sv", "jti"])
def test_token_sem_claim_obrigatoria(client, admin, claim):
    token = admin["Authorization"].split(" ", 1)[1]
    payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    del payload[claim]
    invalido = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    resposta = client.get("/auth/me", headers={"Authorization": f"Bearer {invalido}"})
    assert resposta.status_code == 401

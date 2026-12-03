import pytest

from app.senhas import validar_nova_senha


@pytest.mark.parametrize("senha", ["12345678901", "123456789012", "password1234", "aaaaaaaaaaaa", " " * 12])
def test_senha_previsivel_rejeitada(senha):
    with pytest.raises(ValueError):
        validar_nova_senha(senha)


def test_senha_preserva_espacos():
    assert validar_nova_senha("  frase longa segura  ") == "  frase longa segura  "


def test_cadastro_nao_reflete_senha_invalida(client, admin):
    senha = "123456789012"
    resposta = client.post("/usuarios", headers=admin, json={
        "usuario": "teste-seguranca", "nome": "Teste", "perfil": "Consulta", "senha": senha,
    })
    assert resposta.status_code == 422
    assert senha not in resposta.text


def test_redefinicao_e_troca_rejeitam_senha_previsivel(client, admin):
    usuario_id = client.get("/auth/me", headers=admin).json()["id"]
    assert client.patch(f"/usuarios/{usuario_id}/senha", headers=admin, json={"nova_senha": "password1234"}).status_code == 422
    assert client.patch("/auth/senha", headers=admin, json={"senha_atual": "senha-de-teste", "nova_senha": "password1234"}).status_code == 422


def test_login_nao_permite_cache(login):
    resposta = login("admin")
    assert resposta.status_code == 200
    assert resposta.headers["Cache-Control"] == "no-store"


def test_interface_nao_persiste_token(client):
    js = client.get("/interface/arquivos/app.js").text
    assert "sessionStorage.setItem" not in js
    assert "localStorage.setItem" not in js
    assert "token:null" in js

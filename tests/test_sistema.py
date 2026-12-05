from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.main import app
from app.services.permissoes import exigir_administrador


def test_inicio_e_status(client):
    assert client.get("/").json()["versao"] == app.version
    assert client.get("/status").json() == {"status": "online"}


def test_banco_conectado(client, admin):
    resposta = client.get("/database/status", headers=admin)
    assert resposta.status_code == 200
    assert resposta.json()["status"] == "conectado"


def test_banco_indisponivel_responde_503_sem_expor_detalhes(client, tmp_path, admin):
    engine = create_engine(f"sqlite:///{tmp_path / 'pasta-inexistente' / 'banco.db'}")
    sessao_quebrada = sessionmaker(bind=engine)

    def get_db_quebrado():
        db = sessao_quebrada()
        try:
            yield db
        finally:
            db.close()

    # Isola a falha da consulta de saúde, não a consulta de autenticação.
    app.dependency_overrides[exigir_administrador] = lambda: None
    app.dependency_overrides[get_db] = get_db_quebrado
    resposta = client.get("/database/status")
    engine.dispose()

    assert resposta.status_code == 503
    assert resposta.json()["status"] == "erro"
    assert "detalhes" not in resposta.json()


def test_versao_release_candidate(client):
    assert app.version == "3.0.0rc1"
    assert client.get("/").json()["versao"] == "3.0.0rc1"

"""Integração exclusiva com PostgreSQL descartável do CI."""
import os
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError


@pytest.fixture
def pg():
    url = os.getenv("LOGIFLOW_TEST_POSTGRES_URL")
    if not url:
        pytest.skip("PostgreSQL isolado não configurado")
    destino = make_url(url)
    if destino.host not in {'localhost', '127.0.0.1', '::1'} or destino.database != 'logiflow_ci':
        pytest.fail('Teste permitido apenas no banco local descartável logiflow_ci')
    engine = create_engine(url)
    yield engine
    engine.dispose()


def test_rls_e_grants(pg):
    tabelas = ("usuarios", "pedidos", "cargas", "historico_status", "sessoes", "alembic_version")
    with pg.connect() as db:
        for tabela in tabelas:
            assert db.execute(text("SELECT relrowsecurity FROM pg_class WHERE oid = to_regclass(:t)"), {"t": "public." + tabela}).scalar_one()
            for papel in ("anon", "authenticated", "service_role"):
                for privilegio in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER"):
                    assert not db.execute(text("SELECT has_table_privilege(:r, :t, :p)"), {"r": papel, "t": "public." + tabela, "p": privilegio}).scalar_one()


def test_runtime_sem_ddl_e_com_acesso_a_dados(pg):
    arquivo = Path(__file__).resolve().parents[1] / "scripts" / "permissoes_runtime.sql"
    with pg.connect().execution_options(isolation_level="AUTOCOMMIT") as db:
        # SQL estático: não enviar parâmetros ao Psycopg, preservando %I e %s do PL/pgSQL.
        with db.connection.driver_connection.cursor() as cursor:
            cursor.execute(arquivo.read_text(encoding="utf-8"), prepare=False)
    with pg.begin() as db:
        db.execute(text("SET LOCAL ROLE logiflow_runtime"))
        assert db.execute(text("SELECT count(*) FROM public.usuarios")).scalar_one() >= 0
        assert db.execute(text("SELECT count(*) FROM public.sessoes")).scalar_one() >= 0
        assert db.execute(text("SELECT count(*) FROM public.alembic_version")).scalar_one() == 1
        assert not db.execute(text("SELECT rolbypassrls FROM pg_roles WHERE rolname=current_user")).scalar_one()
        usuario_id = db.execute(text("INSERT INTO public.usuarios (usuario, nome, senha_hash, perfil, ativo, criado_em) VALUES ('ci-runtime', 'CI', 'hash-ficticio', 'Consulta', true, now()) RETURNING id")).scalar_one()
        db.execute(text("INSERT INTO public.sessoes (jti, usuario_id, expira_em) VALUES ('00000000-0000-4000-8000-000000000001', :id, 2000000000)"), {"id": usuario_id})
        assert db.execute(text("DELETE FROM public.sessoes WHERE usuario_id=:id"), {"id": usuario_id}).rowcount == 1
        with pytest.raises(DBAPIError):
            with db.begin_nested():
                db.execute(text("ALTER TABLE public.usuarios ADD COLUMN teste_indevido integer"))



def test_login_dedicado_sem_privilegios_de_proprietario(pg):
    """O login da API deve herdar somente as permissões do papel runtime."""
    from sqlalchemy.engine import make_url

    with pg.begin() as admin:
        admin.exec_driver_sql(
            "CREATE ROLE logiflow_ci_login LOGIN PASSWORD 'ci-only-login-password' "
            "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
        )
        admin.exec_driver_sql("GRANT logiflow_runtime TO logiflow_ci_login")

    url = make_url(os.environ["LOGIFLOW_TEST_POSTGRES_URL"]).set(
        username="logiflow_ci_login", password="ci-only-login-password"
    )
    runtime = create_engine(url)
    try:
        with runtime.begin() as db:
            identidade = db.execute(text("""
                SELECT current_user, r.rolsuper, r.rolcreatedb,
                       r.rolcreaterole, r.rolbypassrls
                FROM pg_roles r WHERE r.rolname = current_user
            """)).one()
            assert identidade[0] == "logiflow_ci_login"
            assert not any(identidade[1:])
            assert not db.execute(text(
                "SELECT has_schema_privilege(current_user, 'public', 'CREATE')"
            )).scalar_one()
            assert db.execute(text(
                "SELECT count(*) FROM public.usuarios"
            )).scalar_one() >= 0
            assert db.execute(text(
                "SELECT count(*) FROM public.alembic_version"
            )).scalar_one() == 1

            id_usuario = db.execute(text("""
                INSERT INTO public.usuarios
                (usuario, nome, senha_hash, perfil, ativo, criado_em)
                VALUES ('ci-login-real', 'CI', 'hash-ficticio', 'Consulta', true, now())
                RETURNING id
            """)).scalar_one()
            assert id_usuario > 0
            db.execute(text(
                "UPDATE public.usuarios SET nome='CI atualizado' WHERE id=:id"
            ), {"id": id_usuario})

            # Somente o administrador da aplicação pode excluir usuários.
            with pytest.raises(DBAPIError):
                with db.begin_nested():
                    db.execute(text(
                        "DELETE FROM public.usuarios WHERE id=:id"
                    ), {"id": id_usuario})
            with pytest.raises(DBAPIError):
                with db.begin_nested():
                    db.execute(text(
                        "ALTER TABLE public.usuarios ADD COLUMN invasao integer"
                    ))
    finally:
        runtime.dispose()

"""Ensaio exclusivo do PostgreSQL descartável do GitHub Actions."""
import os
import re
import subprocess
from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

ORIGEM = "f2b910a81c30"
DESTINO = "e4b19a62d730"
TABELAS = ("usuarios", "cargas", "pedidos", "historico_status")
PAPEIS = ("anon", "authenticated", "service_role")


def executar(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def alembic(*args):
    import sys
    executar(sys.executable, "-m", "alembic", *args)


def snapshot(engine):
    with engine.connect() as db:
        return {
            tabela: db.execute(text(f"SELECT * FROM public.{tabela} ORDER BY id")).all()
            for tabela in TABELAS
        }


def revisao(engine):
    with engine.connect() as db:
        return db.execute(text("SELECT version_num FROM alembic_version")).scalar_one()


def verificar_grants(engine, tabelas):
    with engine.connect() as db:
        for tabela in tabelas:
            assert db.execute(text("SELECT relrowsecurity FROM pg_class WHERE oid=to_regclass(:t)"), {"t": "public." + tabela}).scalar_one()
            for papel in PAPEIS:
                for privilegio in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER"):
                    assert not db.execute(text("SELECT has_table_privilege(:r,:t,:p)"), {"r": papel, "t": "public." + tabela, "p": privilegio}).scalar_one()


def main():
    url = make_url(os.environ["DATABASE_URL"])
    container = os.environ["LOGIFLOW_CI_PG_CONTAINER"]
    if (
        os.getenv("GITHUB_ACTIONS") != "true"
        or url.host != "127.0.0.1"
        or url.database != "logiflow_rc_ci"
        or url.username != "postgres"
        or not re.fullmatch(r"[a-f0-9]{64}", container)
    ):
        raise RuntimeError("Ensaio permitido somente no PostgreSQL descartável do CI")
    engine = create_engine(url)
    restaurado = create_engine(url.set(database="logiflow_rc_restore"))
    try:
        assert not inspect(engine).get_table_names(schema="public"), "Banco de ensaio deve estar vazio"
        with engine.begin() as db:
            for papel in PAPEIS:
                db.exec_driver_sql(f"CREATE ROLE {papel} NOLOGIN")
                db.exec_driver_sql(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON TABLES TO {papel}")
                db.exec_driver_sql(f"ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT ALL ON SEQUENCES TO {papel}")
        alembic("upgrade", ORIGEM)
        assert revisao(engine) == ORIGEM
        with engine.begin() as db:
            uid = db.execute(text("INSERT INTO usuarios (usuario,nome,senha_hash,perfil,ativo,criado_em) VALUES ('rc-ci','CI','hash-ficticio','Consulta',true,now()) RETURNING id")).scalar_one()
            cid = db.execute(text("INSERT INTO cargas (numero_carga,transportadora,status,criado_em) VALUES ('RC-C','CI','Planejada',now()) RETURNING id")).scalar_one()
            pid = db.execute(text("INSERT INTO pedidos (numero_pedido,cliente,cidade,uf,status,peso,valor_total,carga_id,criado_em) VALUES ('RC-P','CI','Uberlandia','MG','Pendente',10,100,:cid,now()) RETURNING id"), {"cid": cid}).scalar_one()
            db.execute(text("INSERT INTO historico_status (tipo_entidade,entidade_id,identificador,status_novo,origem,criado_em) VALUES ('pedido',:pid,'RC-P','Pendente','manual',now())"), {"pid": pid})
        antes = snapshot(engine)
        assert all(len(rows) == 1 for rows in antes.values())
        backup = executar("docker", "exec", container, "pg_dump", "-U", "postgres", "-Fc", "logiflow_rc_ci", stdout=subprocess.PIPE).stdout
        assert backup.startswith(b"PGDMP")
        executar("docker", "exec", container, "createdb", "-U", "postgres", "logiflow_rc_restore")
        executar("docker", "exec", "-i", container, "pg_restore", "-U", "postgres", "--exit-on-error", "-d", "logiflow_rc_restore", input=backup)
        assert revisao(restaurado) == ORIGEM
        assert snapshot(restaurado) == antes
        print("Backup e restauração em banco separado aprovados", flush=True)

        alembic("upgrade", DESTINO)
        assert revisao(engine) == DESTINO
        assert snapshot(engine) == antes
        verificar_grants(engine, TABELAS + ("sessoes", "alembic_version"))
        with engine.begin() as db:
            db.execute(text("INSERT INTO sessoes (jti,usuario_id,expira_em) VALUES ('00000000-0000-4000-8000-000000000001',:uid,2000000000)"), {"uid": uid})
        print("Upgrade com dados e revogação de grants aprovados", flush=True)

        alembic("downgrade", ORIGEM)
        assert revisao(engine) == ORIGEM
        assert not inspect(engine).has_table("sessoes", schema="public")
        assert snapshot(engine) == antes
        verificar_grants(engine, TABELAS + ("alembic_version",))
        print("Downgrade preserva dados e não restaura grants inseguros", flush=True)

        alembic("upgrade", DESTINO)
        assert revisao(engine) == DESTINO
        assert snapshot(engine) == antes
        verificar_grants(engine, TABELAS + ("sessoes", "alembic_version"))
        with engine.connect() as db:
            assert db.execute(text("SELECT count(*) FROM sessoes")).scalar_one() == 0
        print("Reupgrade aprovado; sessões antigas não recuperadas", flush=True)
    finally:
        engine.dispose()
        restaurado.dispose()


if __name__ == "__main__":
    main()

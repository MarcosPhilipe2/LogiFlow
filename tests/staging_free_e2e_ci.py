"""Homologação gratuita, integrada e SEM qualquer acesso à produção.

Somente um runner efêmero do GitHub Actions, usando PostgreSQL 17 com TLS próprio.
Este teste nunca recebe URLs, senhas ou dados reais da aplicação.
"""
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from psycopg import sql
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

RAIZ = Path(__file__).resolve().parents[1]
BANCO = "logiflow_tls_ci"
RESTAURACAO = "logiflow_restore_ci"
CONTAINER_PG = "logiflow-pg-tls"
CONTAINER_API = "logiflow-free-staging-api"
IMAGEM_API = "logiflow-free-staging:ci"
BASE = "http://127.0.0.1:18082"
REVISAO_ANTERIOR = "f2b910a81c30"
REVISAO_CANDIDATA = "e4b19a62d730"


def executar(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)


def conferir_ambiente():
    if os.getenv("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Homologação restrita ao GitHub Actions")
    if not os.getenv("RUNNER_TEMP"):
        raise RuntimeError("Runner temporário indisponível")
    pasta = Path(os.environ["RUNNER_TEMP"]) / "logiflow-tls"
    if not (pasta / "ca.crt").is_file():
        raise RuntimeError("CA temporária do ensaio não localizada")
    estado = executar(
        "docker", "inspect", "--format", "{{.State.Running}}", CONTAINER_PG,
        capture_output=True, text=True,
    ).stdout.strip()
    if estado != "true":
        raise RuntimeError("PostgreSQL de ensaio não está ativo")
    return pasta


def url_pg(usuario, senha, *, banco=BANCO, certificado):
    if banco not in {BANCO, RESTAURACAO}:
        raise RuntimeError("Banco fora da lista de homologação descartável")
    return URL.create(
        "postgresql+psycopg", username=usuario, password=senha,
        host="logiflow-ci.local", port=15432, database=banco,
        query={
            "hostaddr": "127.0.0.1",
            "sslmode": "verify-full",
            "sslrootcert": str(certificado),
        },
    )


def ambiente_python(url, senha_admin):
    ambiente = os.environ.copy()
    ambiente.update({
        "DATABASE_URL": url.render_as_string(hide_password=False),
        "RENDER": "1",
        "LOGIFLOW_DOCS": "0",
        "JWT_SECRET_KEY": secrets.token_hex(32),
        "LOGIFLOW_ADMIN_USUARIO": "ci-admin",
        "LOGIFLOW_ADMIN_NOME": "Administrador do CI",
        "LOGIFLOW_ADMIN_SENHA": senha_admin,
    })
    return ambiente


def migrar(destino, revisao, ambiente):
    executar(
        sys.executable, "-m", "alembic", "upgrade" if destino == "upgrade" else "downgrade",
        revisao, env=ambiente, cwd=RAIZ,
    )


def revisar(engine, revisao):
    with engine.connect() as banco:
        assert banco.execute(text(
            "SELECT version_num FROM public.alembic_version"
        )).scalar_one() == revisao


def configurar_banco(pasta):
    certificado = pasta / "ca.crt"
    proprietario = url_pg("postgres", "ci-only-password", certificado=certificado)
    senha_admin = secrets.token_urlsafe(32)
    ambiente = ambiente_python(proprietario, senha_admin)

    # Primeiro a versão anterior, com um usuário fictício, para ensaiar a atualização.
    migrar("upgrade", REVISAO_ANTERIOR, ambiente)
    executar(
        sys.executable, "-c",
        "from scripts.criar_admin import criar_administrador; "
        "assert criar_administrador(), 'Bootstrap CI falhou'",
        env=ambiente, cwd=RAIZ,
    )
    migrar("upgrade", REVISAO_CANDIDATA, ambiente)

    engine = create_engine(proprietario)
    senha_runtime = secrets.token_urlsafe(32)
    try:
        revisar(engine, REVISAO_CANDIDATA)
        # O script é estático e só pode operar na base local validada acima.
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as conexao:
            with conexao.connection.driver_connection.cursor() as cursor:
                cursor.execute(
                    (RAIZ / "scripts" / "permissoes_runtime.sql").read_text(encoding="utf-8"),
                    prepare=False,
                )
        with engine.begin() as conexao:
            with conexao.connection.driver_connection.cursor() as cursor:
                cursor.execute(
                    sql.SQL("CREATE ROLE {} LOGIN PASSWORD {} "
                            "NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS").format(
                                sql.Identifier("logiflow_ci_runtime"),
                                sql.Literal(senha_runtime),
                            )
                )
            conexao.exec_driver_sql("GRANT logiflow_runtime TO logiflow_ci_runtime")
    finally:
        engine.dispose()

    url_runtime_host = url_pg(
        "logiflow_ci_runtime", senha_runtime, certificado=certificado,
    )
    runtime = create_engine(url_runtime_host)
    try:
        with runtime.connect() as conexao:
            usuario = conexao.execute(text("SELECT current_user")).scalar_one()
            assert usuario == "logiflow_ci_runtime"
            assert conexao.execute(text(
                "SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()"
            )).scalar_one(), "Conexão runtime sem TLS"
            assert not conexao.execute(text(
                "SELECT has_schema_privilege(current_user, 'public', 'CREATE')"
            )).scalar_one(), "Runtime pode executar DDL"
            assert not conexao.execute(text(
                "SELECT rolbypassrls OR rolsuper OR rolcreatedb OR rolcreaterole "
                "FROM pg_roles WHERE rolname = current_user"
            )).scalar_one(), "Runtime possui privilégio excessivo"
            assert conexao.execute(text(
                "SELECT has_table_privilege(current_user, 'public.usuarios', 'SELECT')"
            )).scalar_one()
            assert not conexao.execute(text(
                "SELECT has_table_privilege(current_user, 'public.usuarios', 'DELETE')"
            )).scalar_one()
            revisar(runtime, REVISAO_CANDIDATA)
    finally:
        runtime.dispose()
    print("Staging CI: migração e login PostgreSQL TLS mínimo privilégio aprovados", flush=True)
    return senha_admin, senha_runtime, proprietario


def inicializar_imagem(pasta, senha_runtime):
    # URL renderizada dentro do container: CA montada como somente leitura.
    runtime_container = url_pg(
        "logiflow_ci_runtime", senha_runtime, certificado="/certs/ca.crt",
    )
    env_file = pasta / "staging-api.env"
    env_file.write_text(
        "\n".join([
            "DATABASE_URL=" + runtime_container.render_as_string(hide_password=False),
            "RENDER=1",
            "PORT=18082",
            "LOGIFLOW_DOCS=0",
            "LOGIFLOW_MIGRATIONS_EXTERNAS=1",
            "JWT_SECRET_KEY=" + secrets.token_hex(32),
        ]) + "\n", encoding="utf-8",
    )
    env_file.chmod(0o600)
    executar(
        "docker", "run", "-d", "--name", CONTAINER_API, "--network", "host",
        "--env-file", str(env_file),
        "--mount", f"type=bind,src={pasta / 'ca.crt'},dst=/certs/ca.crt,readonly",
        IMAGEM_API, stdout=subprocess.DEVNULL,
    )
    aguardar_api()
    env_file.unlink(missing_ok=True)


def resposta(caminho, *, metodo="GET", corpo=None, token=None, formulario=False):
    cabecalhos = {}
    dados = None
    if corpo is not None:
        if formulario:
            dados = urlencode(corpo).encode()
            cabecalhos["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            dados = json.dumps(corpo).encode()
            cabecalhos["Content-Type"] = "application/json"
    if token:
        cabecalhos["Authorization"] = "Bearer " + token
    req = Request(BASE + caminho, data=dados, headers=cabecalhos, method=metodo)
    try:
        with urlopen(req, timeout=12) as http:
            return http.status, {k.lower(): v for k, v in http.headers.items()}, http.read().decode()
    except HTTPError as erro:
        return erro.code, {k.lower(): v for k, v in erro.headers.items()}, erro.read().decode()


def verificar(caminho, esperado=200, **kwargs):
    codigo, cabecalhos, texto = resposta(caminho, **kwargs)
    assert codigo == esperado, f"HTTP {codigo} em {caminho}; esperado {esperado}"
    return cabecalhos, texto


def aguardar_api():
    for _ in range(60):
        try:
            codigo, _, _ = resposta("/status")
            if codigo == 200:
                return
        except (URLError, TimeoutError, OSError):
            pass
        time.sleep(1)
    raise AssertionError("Container da API não ficou pronto no banco descartável")


def checar_api(senha_admin):
    _, tela = verificar("/interface")
    assert 'method="post"' in tela.lower()
    cabecalhos, _ = verificar("/status")
    assert cabecalhos.get("content-security-policy")
    assert cabecalhos.get("strict-transport-security") == "max-age=31536000"
    assert "no-store" in cabecalhos.get("cache-control", "")
    verificar("/docs", 404)
    verificar("/database/status", 401)
    verificar("/auth/login", 401, metodo="POST", formulario=True,
              corpo={"username": "ci-admin", "password": senha_admin + "-errada"})
    _, corpo = verificar("/auth/login", metodo="POST", formulario=True,
                        corpo={"username": "ci-admin", "password": senha_admin})
    token = json.loads(corpo)["access_token"]
    verificar("/database/status", token=token)
    verificar("/auth/me", token=token)

    pedido = {"numero_pedido": "CI-LIVRE-001", "cliente": "Cliente Fictício",
              "cidade": "Uberlândia", "uf": "MG", "peso": 12, "valor_total": 110}
    _, criado = verificar("/pedidos", 201, metodo="POST", token=token, corpo=pedido)
    id_pedido = json.loads(criado)["id"]
    verificar("/pedidos", 409, metodo="POST", token=token, corpo=pedido)
    _, carga = verificar("/cargas", 201, metodo="POST", token=token,
                         corpo={"numero_carga": "CI-CARGA-001",
                                "transportadora": "Transportadora Fictícia"})
    id_carga = json.loads(carga)["id"]
    verificar(f"/cargas/{id_carga}/pedidos/{id_pedido}",
             metodo="POST", token=token)
    verificar("/dashboard/resumo", token=token)
    verificar(f"/pedidos/{id_pedido}/historico", token=token)
    verificar("/auth/logout", metodo="POST", token=token)
    verificar("/auth/me", 401, token=token)

    # Reinício real do container, sem executar migrações nem resetar a base.
    executar("docker", "restart", CONTAINER_API, stdout=subprocess.DEVNULL)
    aguardar_api()
    _, novo_login = verificar("/auth/login", metodo="POST", formulario=True,
                              corpo={"username": "ci-admin", "password": senha_admin})
    token_novo = json.loads(novo_login)["access_token"]
    _, persistido = verificar(f"/pedidos/{id_pedido}", token=token_novo)
    assert json.loads(persistido)["carga_id"] == id_carga
    print("API Alpine: TLS verify-full, autenticação, CRUD, headers e reinício aprovados", flush=True)


def dados_banco(engine):
    with engine.connect() as conexao:
        pedido = conexao.execute(text(
            "SELECT id, numero_pedido, carga_id FROM public.pedidos "
            "WHERE numero_pedido = 'CI-LIVRE-001'"
        )).one()
        carga = conexao.execute(text(
            "SELECT id, numero_carga FROM public.cargas "
            "WHERE numero_carga = 'CI-CARGA-001'"
        )).one()
        return tuple(pedido), tuple(carga)


def ensaiar_backup_rollback(pasta, proprietario):
    # pg_dump e pg_restore SOMENTE na instância efêmera criada pelo job.
    engine_original = create_engine(proprietario)
    try:
        antes = dados_banco(engine_original)
        dump = executar(
            "docker", "exec", CONTAINER_PG, "pg_dump", "-U", "postgres", "-Fc", BANCO,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        ).stdout
        assert dump.startswith(b"PGDMP"), "Backup pg_dump inválido"
        executar(
            "docker", "exec", CONTAINER_PG,
            "createdb", "-U", "postgres", RESTAURACAO,
            capture_output=True,
        )
        executar(
            "docker", "exec", "-i", CONTAINER_PG, "pg_restore", "-U", "postgres",
            "--exit-on-error", "-d", RESTAURACAO,
            input=dump, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        destino = proprietario.set(database=RESTAURACAO)
        restaurado = create_engine(destino)
        try:
            assert dados_banco(restaurado) == antes
            revisar(restaurado, REVISAO_CANDIDATA)
            env = ambiente_python(destino, secrets.token_urlsafe(32))
            migrar("downgrade", REVISAO_ANTERIOR, env)
            revisar(restaurado, REVISAO_ANTERIOR)
            assert dados_banco(restaurado) == antes
            migrar("upgrade", REVISAO_CANDIDATA, env)
            revisar(restaurado, REVISAO_CANDIDATA)
            assert dados_banco(restaurado) == antes
        finally:
            restaurado.dispose()
    finally:
        engine_original.dispose()
    print("Backup, restore separado, downgrade e reupgrade com dados aprovados", flush=True)


def main():
    pasta = conferir_ambiente()
    senha_admin, senha_runtime, proprietario = configurar_banco(pasta)
    try:
        inicializar_imagem(pasta, senha_runtime)
        checar_api(senha_admin)
        ensaiar_backup_rollback(pasta, proprietario)
    finally:
        (pasta / "staging-api.env").unlink(missing_ok=True)
    print("HOMOLOGAÇÃO GRATUITA INTEGRADA: APROVADA", flush=True)


if __name__ == "__main__":
    main()

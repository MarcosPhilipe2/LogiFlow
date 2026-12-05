"""Valida TLS PostgreSQL em container descartável com CA e hostname verificados.

Este script é autorizado apenas no GitHub Actions contra o banco local de CI.
Não usa credenciais, hosts ou certificados de produção.
"""
import os
from pathlib import Path

import psycopg


def conectar(*, host, ca):
    return psycopg.connect(
        host=host,
        hostaddr="127.0.0.1",
        port=15432,
        dbname="logiflow_tls_ci",
        user="postgres",
        password="ci-only-password",
        sslmode="verify-full",
        sslrootcert=str(ca),
        connect_timeout=5,
    )


def deve_falhar(nome, *, host, ca):
    try:
        with conectar(host=host, ca=ca):
            pass
    except psycopg.OperationalError:
        print(f"{nome}: certificado/hostname incorreto rejeitado", flush=True)
        return
    raise AssertionError(f"{nome}: conexão indevida foi aceita")


def main():
    if os.getenv("GITHUB_ACTIONS") != "true" or not os.getenv("RUNNER_TEMP"):
        raise RuntimeError("Teste TLS exclusivo do GitHub Actions")
    pasta = Path(os.environ["RUNNER_TEMP"]) / "logiflow-tls"
    if not pasta.is_dir():
        raise RuntimeError("Certificados descartáveis não encontrados")

    ca_correta = pasta / "ca.crt"
    ca_errada = pasta / "ca-invalida.crt"
    with conectar(host="logiflow-ci.local", ca=ca_correta) as conexao:
        with conexao.cursor() as cursor:
            cursor.execute("SELECT current_setting('ssl') = 'on'")
            assert cursor.fetchone()[0], "TLS não habilitado no servidor"
            cursor.execute("SELECT ssl FROM pg_stat_ssl WHERE pid = pg_backend_pid()")
            assert cursor.fetchone()[0], "A conexão não usa TLS"
            cursor.execute("SELECT current_database()")
            assert cursor.fetchone()[0] == "logiflow_tls_ci"
    print("TLS verify-full: CA correta e hostname correto aprovados", flush=True)

    deve_falhar("CA incorreta", host="logiflow-ci.local", ca=ca_errada)
    deve_falhar("Hostname divergente", host="outro-host.local", ca=ca_correta)


if __name__ == "__main__":
    main()

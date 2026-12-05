"""Verifica a disponibilidade HTTP da API somente pelo loopback."""
import os
from http.client import HTTPConnection, HTTPException


def verificar() -> bool:
    conexao = None
    try:
        porta = int(os.getenv("PORT", "8000"))
        if not 1 <= porta <= 65535:
            return False
        conexao = HTTPConnection("127.0.0.1", porta, timeout=4)
        conexao.request("GET", "/status")
        return conexao.getresponse().status == 200
    except (OSError, HTTPException, ValueError):
        return False
    finally:
        if conexao is not None:
            conexao.close()


if __name__ == "__main__":
    raise SystemExit(0 if verificar() else 1)

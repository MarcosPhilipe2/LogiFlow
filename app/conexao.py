"""Normalização da conexão usada tanto pela API quanto pelas migrations."""
from sqlalchemy.engine import make_url


def normalizar_url_banco(valor: str, *, exigir_tls_verificado: bool = False) -> str:
    url = make_url(valor.strip())
    if url.drivername in {'postgres', 'postgresql', 'postgresql+psycopg'}:
        url = url.set(drivername='postgresql+psycopg')
        modo = url.query.get('sslmode', 'verify-full' if exigir_tls_verificado else 'require')
        if exigir_tls_verificado and modo != 'verify-full':
            raise ValueError("A conexão de produção exige sslmode=verify-full.")
        if modo not in {'require', 'verify-ca', 'verify-full'}:
            if modo != 'disable' or url.host not in {'localhost', '127.0.0.1', '::1'}:
                raise ValueError("Modo TLS inseguro ou inválido para PostgreSQL.")
        url = url.update_query_dict({'sslmode': modo})
    return url.render_as_string(hide_password=False)

"""Cabeçalhos defensivos e telemetria sem dados de autenticação."""
import logging
from starlette.datastructures import MutableHeaders

logger = logging.getLogger("logiflow.seguranca")
logger.setLevel(logging.INFO)
CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data:; font-src 'self'; connect-src 'self'; "
    "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)


class SegurancaHTTP:
    def __init__(self, app, *, producao=False, docs=False):
        self.app = app
        self.producao = producao
        self.docs = docs

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        caminho = scope["path"].rstrip("/")
        async def enviar(message):
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                politica = CSP
                if self.docs and caminho in {"/docs", "/redoc"}:
                    politica = ("default-src 'none'; script-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
                                "style-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
                                "img-src 'self' data: https://fastapi.tiangolo.com; font-src 'self' data:; "
                                "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
                headers["Content-Security-Policy"] = politica
                headers["X-Content-Type-Options"] = "nosniff"
                headers["X-Frame-Options"] = "DENY"
                headers["Referrer-Policy"] = "no-referrer"
                headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
                if not (self.docs and caminho in {"/docs", "/redoc"}):
                    headers["Cross-Origin-Embedder-Policy"] = "require-corp"
                    headers["Cross-Origin-Opener-Policy"] = "same-origin"
                    headers["Cross-Origin-Resource-Policy"] = "same-origin"
                if self.producao:
                    headers["Strict-Transport-Security"] = "max-age=31536000"
                if not caminho.startswith("/interface/arquivos/"):
                    headers["Cache-Control"] = "no-store"
                codigo = message["status"]
                if codigo in {401, 403, 429}:
                    logger.warning("acesso_recusado status=%d login=%s", codigo, caminho == "/auth/login")
            await send(message)
        await self.app(scope, receive, enviar)

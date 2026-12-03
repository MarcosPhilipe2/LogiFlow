import hashlib
import hmac
from uuid import uuid4
from datetime import datetime, timedelta, timezone

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.config import JWT_ALGORITHM, JWT_EXPIRE_MINUTES, JWT_SECRET_KEY
from app.database import get_db
from app.models.sessao import Sessao
from app.models.usuario import Usuario

password_hash = PasswordHash.recommended()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

# Usado quando o login não existe, para que a resposta leve o mesmo tempo
# de um login existente com senha errada (evita descobrir usuários pelo tempo).
_HASH_FICTICIO = password_hash.hash("senha-ficticia-para-equalizar-o-tempo")


def normalizar_usuario(usuario: str) -> str:
    return usuario.strip().lower()


def gerar_hash_senha(senha: str) -> str:
    return password_hash.hash(senha)


def verificar_senha(senha: str, senha_hash: str) -> bool:
    return password_hash.verify(senha, senha_hash)


def buscar_usuario_por_login(db: Session, usuario: str) -> Usuario | None:
    login = normalizar_usuario(usuario)
    return db.query(Usuario).filter(Usuario.usuario == login).first()


def autenticar_usuario(db: Session, usuario: str, senha: str) -> Usuario | None:
    usuario_db = buscar_usuario_por_login(db, usuario)
    if usuario_db is None:
        verificar_senha(senha, _HASH_FICTICIO)
        return None
    if not verificar_senha(senha, usuario_db.senha_hash) or not usuario_db.ativo:
        return None
    return usuario_db


def versao_da_senha(usuario: Usuario) -> str:
    """Muda sempre que a senha muda; tokens emitidos antes da troca deixam de valer."""
    return hmac.new(JWT_SECRET_KEY.encode(), usuario.senha_hash.encode(), hashlib.sha256).hexdigest()[:16]


def criar_token_acesso(usuario: Usuario, db: Session) -> str:
    agora = datetime.now(timezone.utc)
    jti = str(uuid4())
    expira_em = agora + timedelta(minutes=JWT_EXPIRE_MINUTES)
    payload = {
        "jti": jti,
        "sub": str(usuario.id),
        "usuario": usuario.usuario,
        "perfil": usuario.perfil,
        "sv": versao_da_senha(usuario),
        "iat": agora,
        "exp": expira_em,
    }
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    db.query(Sessao).filter(Sessao.expira_em <= int(agora.timestamp())).delete(synchronize_session=False)
    db.add(Sessao(jti=jti, usuario_id=usuario.id, expira_em=int(expira_em.timestamp())))
    db.commit()
    return token


def obter_usuario_atual(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> Usuario:
    erro = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Não foi possível validar as credenciais.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM], options={"require": ["exp", "iat", "sub", "sv", "jti"]})
        usuario_id = int(payload["sub"])
        versao_token = str(payload["sv"])
        jti = payload["jti"]
        if not isinstance(jti, str) or len(jti) != 36:
            raise ValueError("Sessão inválida")
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise erro

    usuario = db.get(Usuario, usuario_id)
    if not usuario or not hmac.compare_digest(versao_token, versao_da_senha(usuario)):
        raise erro
    if not usuario.ativo:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Usuário desativado.")
    sessao = db.get(Sessao, jti)
    if not sessao or sessao.usuario_id != usuario_id or sessao.expira_em <= int(datetime.now(timezone.utc).timestamp()):
        raise erro
    return usuario


def revogar_sessao(db: Session, token: str, usuario_id: int) -> None:
    payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM], options={"require": ["exp", "iat", "sub", "sv", "jti"]})
    db.query(Sessao).filter(Sessao.jti == payload["jti"], Sessao.usuario_id == usuario_id).delete(synchronize_session=False)
    db.commit()

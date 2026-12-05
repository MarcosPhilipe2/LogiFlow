import logging
from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.usuario import Usuario
from app.schemas.usuario import MensagemResposta, MinhaSenhaAtualizar, TokenResposta, UsuarioResposta
from app.services.auth import (
    autenticar_usuario,
    criar_token_acesso,
    gerar_hash_senha,
    obter_usuario_atual,
    verificar_senha,
    oauth2_scheme,
    revogar_sessao,
)

logger = logging.getLogger("logiflow.seguranca")
router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post("/login", response_model=TokenResposta)
def login(
    response: Response,
    dados: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    usuario = autenticar_usuario(db, dados.username, dados.password)
    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário ou senha inválidos.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    token = criar_token_acesso(usuario, db)
    logger.info("login_sucesso usuario_id=%d", usuario.id)
    return TokenResposta(
        access_token=token,
        token_type="bearer",
    )


@router.get("/me", response_model=UsuarioResposta)
def meus_dados(usuario: Usuario = Depends(obter_usuario_atual)):
    return usuario


@router.patch("/senha", response_model=MensagemResposta)
def alterar_minha_senha(
    dados: MinhaSenhaAtualizar,
    usuario: Usuario = Depends(obter_usuario_atual),
    db: Session = Depends(get_db),
):
    if not verificar_senha(dados.senha_atual, usuario.senha_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A senha atual está incorreta.")
    if dados.nova_senha == dados.senha_atual:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="A nova senha deve ser diferente da atual.")

    usuario.senha_hash = gerar_hash_senha(dados.nova_senha)
    db.commit()
    logger.warning("senha_alterada usuario_id=%d", usuario.id)
    return MensagemResposta(mensagem="Senha alterada com sucesso. Faça login novamente com a nova senha.")


@router.post("/logout", response_model=MensagemResposta)
def logout(
    usuario: Usuario = Depends(obter_usuario_atual),
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
):
    revogar_sessao(db, token, usuario.id)
    logger.info("logout usuario_id=%d", usuario.id)
    return MensagemResposta(mensagem="Sessão encerrada com sucesso.")

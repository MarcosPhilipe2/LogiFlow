from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.enums.perfil_usuario import PerfilUsuario
from app.senhas import MINIMO_SENHA, MAXIMO_SENHA, validar_nova_senha

NovaSenha = Annotated[str, Field(min_length=MINIMO_SENHA, max_length=MAXIMO_SENHA), AfterValidator(validar_nova_senha)]

Login = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=3, max_length=50)]


class UsuarioCriar(BaseModel):
    # Sem str_strip_whitespace no modelo: espaços na senha fazem parte dela.
    usuario: Login
    nome: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=150)]
    senha: NovaSenha
    perfil: PerfilUsuario


class UsuarioPerfilAtualizar(BaseModel):
    perfil: PerfilUsuario


class UsuarioStatusAtualizar(BaseModel):
    ativo: bool


class UsuarioSenhaAtualizar(BaseModel):
    nova_senha: NovaSenha


class MinhaSenhaAtualizar(BaseModel):
    senha_atual: str = Field(max_length=128)
    nova_senha: NovaSenha


class UsuarioResposta(BaseModel):
    id: int
    usuario: str
    nome: str
    perfil: PerfilUsuario
    ativo: bool
    criado_em: datetime

    model_config = ConfigDict(from_attributes=True)


class TokenResposta(BaseModel):
    access_token: str
    token_type: str


class MensagemResposta(BaseModel):
    mensagem: str

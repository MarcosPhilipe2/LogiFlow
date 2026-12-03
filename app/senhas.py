"""Política local para novas senhas, sem serviços externos."""
MINIMO_SENHA = 12
MAXIMO_SENHA = 128
SENHAS_COMUNS = frozenset({
    "123456789012", "123456789012345", "password1234", "password12345",
    "senha12345678", "admin12345678", "qwerty123456", "logiflow1234",
    "123456789abc", "abcdefghijkl",
})


def validar_nova_senha(senha: str) -> str:
    if not MINIMO_SENHA <= len(senha) <= MAXIMO_SENHA:
        raise ValueError("A senha precisa ter de 12 a 128 caracteres.")
    normalizada = senha.strip().casefold()
    if not normalizada or len(set(normalizada)) == 1 or normalizada in SENHAS_COMUNS:
        raise ValueError("Escolha uma senha menos previsível.")
    return senha

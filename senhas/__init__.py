from ..modulo import Modulo
from .rotas import registrar

MODULO = Modulo(
    chave="senhas",
    rotulo="Senhas",
    descricao="Guarde logins e senhas e encontre-os por busca aproximada.",
    endpoint_inicial="senhas.listar",
    registrar=registrar,
)

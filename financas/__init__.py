from ..modulo import Modulo
from .rotas import registrar

MODULO = Modulo(
    chave="financas",
    rotulo="Finanças",
    descricao="Contas a pagar do mês, contas fixas, gastos e compras parceladas.",
    endpoint_inicial="financas.index",
    registrar=registrar,
)

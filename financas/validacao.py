"""Validadores de entrada compartilhados pelos serviços do módulo Finanças."""
from ..dinheiro import para_centavos
from ..erros import ValidacaoErro

MAX_PARCELAS = 120


def exigir_texto(valor: str | None, nome: str) -> str:
    limpo = (valor or "").strip()
    if not limpo:
        raise ValidacaoErro(f"Informe {nome}.")
    return limpo


def exigir_inteiro(valor: str | int | None, nome: str, minimo: int, maximo: int) -> int:
    try:
        numero = int(str(valor).strip())
    except (TypeError, ValueError):
        raise ValidacaoErro(f"{nome} deve ser um número inteiro.") from None
    if not minimo <= numero <= maximo:
        raise ValidacaoErro(f"{nome} deve estar entre {minimo} e {maximo}.")
    return numero


def exigir_valor_positivo(texto: str | None) -> int:
    centavos = para_centavos(texto)
    if centavos <= 0:
        raise ValidacaoErro("O valor deve ser maior que zero.")
    return centavos

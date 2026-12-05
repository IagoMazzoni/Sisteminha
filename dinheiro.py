"""Conversão e formatação de valores monetários (sempre em centavos inteiros)."""
import re
from decimal import ROUND_HALF_UP, Decimal

from .erros import ValidacaoErro

_PADRAO_MILHAR = re.compile(r"^\d{1,3}(\.\d{3})+$")
_PADRAO_DECIMAL = re.compile(r"^\d+(\.\d+)?$")


def para_centavos(texto: str | None) -> int:
    """Converte '1.234,56', '1234,56', '1234.56', 'R$ 12' etc. para centavos."""
    bruto = (texto or "").strip().upper().replace("R$", "").replace(" ", "")
    if not bruto:
        raise ValidacaoErro("Informe um valor.")

    if "," in bruto:                       # formato brasileiro: ponto = milhar, vírgula = decimal
        normalizado = bruto.replace(".", "").replace(",", ".")
    elif _PADRAO_MILHAR.match(bruto):      # '1.234' só pode ser mil duzentos e trinta e quatro
        normalizado = bruto.replace(".", "")
    else:
        normalizado = bruto

    if not _PADRAO_DECIMAL.match(normalizado):
        raise ValidacaoErro(f"Valor inválido: “{texto}”.")
    return int((Decimal(normalizado) * 100).to_integral_value(rounding=ROUND_HALF_UP))


def brl(centavos: int | None) -> str:
    """12345 -> 'R$ 123,45' (para exibição)."""
    if centavos is None:
        return ""
    reais, cents = divmod(int(centavos), 100)
    return f"R$ {reais:,}".replace(",", ".") + f",{cents:02d}"


def campo_valor(centavos: int | None) -> str:
    """12345 -> '123,45' (para preencher campos de formulário)."""
    if centavos is None:
        return ""
    reais, cents = divmod(int(centavos), 100)
    return f"{reais},{cents:02d}"

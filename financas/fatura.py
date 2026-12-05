"""Regras puras de fatura de cartão de crédito (sem banco, sem Flask).

Modelo
------
Um cartão tem um dia de FECHAMENTO (F) e um dia de VENCIMENTO (V).
Uma compra feita no dia d do mês m entra na fatura que fecha:
    * no mês m, se d <= F;
    * no mês seguinte, se d > F.
Essa fatura VENCE:
    * no mesmo mês em que fecha, se V > F (ex.: fecha dia 5, vence dia 15);
    * no mês seguinte ao fechamento, se V <= F (ex.: fecha dia 25, vence dia 5).
A 1ª parcela cai nessa fatura; cada parcela seguinte, na fatura do mês seguinte.
Tudo aqui é identificado pelo mês de VENCIMENTO, que é o mês em que o dinheiro sai
(e portanto o mês em que a fatura aparece em "Contas a pagar").
"""
from datetime import date

from .. import datas


def mes_do_vencimento_da_primeira_parcela(data_compra: date, dia_fechamento: int, dia_vencimento: int) -> str:
    mes_da_compra = datas.mes_de(data_compra)
    mes_do_fechamento = mes_da_compra if data_compra.day <= dia_fechamento \
        else datas.deslocar_mes(mes_da_compra, 1)
    return mes_do_fechamento if dia_vencimento > dia_fechamento \
        else datas.deslocar_mes(mes_do_fechamento, 1)


def parcela_na_fatura(primeira_fatura: str, total_parcelas: int, mes_da_fatura: str) -> int | None:
    """Número da parcela da compra que está na fatura que vence em `mes_da_fatura`, ou None."""
    return datas.parcela_do_mes(primeira_fatura, total_parcelas, mes_da_fatura)


def ultima_fatura(primeira_fatura: str, total_parcelas: int) -> str:
    return datas.mes_final(primeira_fatura, total_parcelas)

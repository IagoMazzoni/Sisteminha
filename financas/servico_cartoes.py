"""Regras de cartões de crédito: cartões, compras parceladas e faturas mensais.

Ao cadastrar um cartão, o sistema cria sozinho uma CONTA FIXA ligada a ele
("Cartão <nome>", vencendo no dia de vencimento do cartão). O valor dessa conta, em cada mês,
não é digitado: é a soma das parcelas de compras que caem na fatura daquele mês.
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date

from .. import datas
from ..erros import NaoEncontradoErro, ValidacaoErro
from . import fatura as regra
from . import repositorio as repo
from . import repositorio_cartoes as repo_cartoes
from .validacao import MAX_PARCELAS, exigir_inteiro, exigir_texto, exigir_valor_positivo

CATEGORIA_DOS_CARTOES = "Cartão de crédito"
MES_INICIAL_DA_CONTA = "2000-01"      # a conta do cartão "existe desde sempre"; meses sem fatura ficam ocultos


@dataclass(frozen=True)
class ItemFatura:
    compra_id: int
    descricao: str
    data_compra: str
    numero_parcela: int
    total_parcelas: int
    valor_centavos: int


@dataclass(frozen=True)
class Fatura:
    cartao: sqlite3.Row
    mes: str                       # mês de VENCIMENTO (AAAA-MM)
    vencimento: date
    itens: list[ItemFatura]
    total_centavos: int
    pago: bool                     # True só se a conta do mês foi marcada como paga em Contas a pagar


@dataclass(frozen=True)
class CompraNoCartao:
    id: int
    descricao: str
    data_compra: str
    valor_parcela_centavos: int
    total_parcelas: int
    total_centavos: int
    primeira_fatura: str
    ultima_fatura: str


class ServicoCartoes:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    # ================================================================ cartões
    def listar_cartoes(self) -> list[sqlite3.Row]:
        return repo_cartoes.listar_cartoes(self.conn)

    def obter_cartao(self, id_: int) -> sqlite3.Row:
        cartao = repo_cartoes.obter_cartao(self.conn, id_)
        if cartao is None:
            raise NaoEncontradoErro("Cartão não encontrado.")
        return cartao

    def criar_cartao(self, nome: str, dia_fechamento: str, dia_vencimento: str) -> int:
        nome, fechamento, vencimento = self._validar_cartao(nome, dia_fechamento, dia_vencimento)
        try:
            with self.conn:
                categoria = repo_cartoes.obter_ou_criar_categoria(self.conn, CATEGORIA_DOS_CARTOES)
                cartao_id = repo_cartoes.inserir_cartao(self.conn, nome, fechamento, vencimento)
                repo.inserir_conta_fixa(
                    self.conn, self._descricao_da_conta(nome), 0, vencimento, categoria, True,
                    MES_INICIAL_DA_CONTA, None, cartao_id)
        except sqlite3.IntegrityError:
            raise ValidacaoErro(f"Já existe um cartão chamado “{nome}”.") from None
        return cartao_id

    def atualizar_cartao(self, id_: int, nome: str, dia_fechamento: str, dia_vencimento: str) -> None:
        self.obter_cartao(id_)
        nome, fechamento, vencimento = self._validar_cartao(nome, dia_fechamento, dia_vencimento)
        try:
            with self.conn:
                repo_cartoes.atualizar_cartao(self.conn, id_, nome, fechamento, vencimento)
                repo_cartoes.sincronizar_conta_fixa(self.conn, id_, self._descricao_da_conta(nome), vencimento)
        except sqlite3.IntegrityError:
            raise ValidacaoErro(f"Já existe um cartão chamado “{nome}”.") from None

    def excluir_cartao(self, id_: int) -> None:
        """Apaga o cartão, todas as compras dele e o histórico de pagamentos das faturas."""
        self.obter_cartao(id_)
        with self.conn:
            repo_cartoes.excluir_cartao(self.conn, id_)

    @staticmethod
    def _descricao_da_conta(nome: str) -> str:
        return f"Cartão {nome}"

    @staticmethod
    def _validar_cartao(nome: str, dia_fechamento: str, dia_vencimento: str) -> tuple[str, int, int]:
        return (
            exigir_texto(nome, "o nome do cartão"),
            exigir_inteiro(dia_fechamento, "O dia de fechamento", 1, 31),
            exigir_inteiro(dia_vencimento, "O dia de vencimento", 1, 31),
        )

    # ================================================================ compras
    def registrar_compra(
        self, cartao_id: int, descricao: str, valor_parcela: str, parcelas: str, data_compra: str
    ) -> int:
        self.obter_cartao(cartao_id)
        campos = self._validar_compra(descricao, valor_parcela, parcelas, data_compra)
        with self.conn:
            return repo_cartoes.inserir_compra(self.conn, cartao_id, *campos)

    def obter_compra(self, cartao_id: int, compra_id: int) -> sqlite3.Row:
        compra = repo_cartoes.obter_compra(self.conn, compra_id)
        if compra is None or compra["cartao_id"] != cartao_id:
            raise NaoEncontradoErro("Compra não encontrada.")
        return compra

    def atualizar_compra(
        self, cartao_id: int, compra_id: int, descricao: str, valor_parcela: str, parcelas: str, data_compra: str
    ) -> None:
        self.obter_compra(cartao_id, compra_id)
        campos = self._validar_compra(descricao, valor_parcela, parcelas, data_compra)
        with self.conn:
            repo_cartoes.atualizar_compra(self.conn, compra_id, *campos)

    def excluir_compra(self, cartao_id: int, compra_id: int) -> None:
        self.obter_compra(cartao_id, compra_id)
        with self.conn:
            repo_cartoes.excluir_compra(self.conn, compra_id)

    @staticmethod
    def _validar_compra(descricao: str, valor_parcela: str, parcelas: str, data_compra: str) -> tuple[str, int, int, str]:
        return (
            exigir_texto(descricao, "a descrição"),
            exigir_valor_positivo(valor_parcela),
            exigir_inteiro(parcelas or "1", "O número de parcelas", 1, MAX_PARCELAS),
            datas.parse_data(data_compra).isoformat(),
        )

    def listar_compras(self, cartao_id: int) -> list[CompraNoCartao]:
        cartao = self.obter_cartao(cartao_id)
        return [self._visao_da_compra(cartao, compra) for compra in repo_cartoes.listar_compras(self.conn, cartao_id)]

    def visao_da_compra(self, cartao_id: int, compra_id: int) -> CompraNoCartao:
        cartao = self.obter_cartao(cartao_id)
        return self._visao_da_compra(cartao, self.obter_compra(cartao_id, compra_id))

    @staticmethod
    def _primeira_fatura(cartao: sqlite3.Row, compra: sqlite3.Row) -> str:
        return regra.mes_do_vencimento_da_primeira_parcela(
            date.fromisoformat(compra["data_compra"]), cartao["dia_fechamento"], cartao["dia_vencimento"])

    def _visao_da_compra(self, cartao: sqlite3.Row, compra: sqlite3.Row) -> CompraNoCartao:
        primeira = self._primeira_fatura(cartao, compra)
        return CompraNoCartao(
            id=compra["id"], descricao=compra["descricao"], data_compra=compra["data_compra"],
            valor_parcela_centavos=compra["valor_parcela_centavos"], total_parcelas=compra["total_parcelas"],
            total_centavos=compra["valor_parcela_centavos"] * compra["total_parcelas"],
            primeira_fatura=primeira, ultima_fatura=regra.ultima_fatura(primeira, compra["total_parcelas"]),
        )

    # ================================================================ faturas
    def fatura(self, cartao_id: int, mes: str) -> Fatura:
        cartao = self.obter_cartao(cartao_id)
        mes = datas.validar_mes(mes)
        itens = self._itens_do_mes(cartao, repo_cartoes.listar_compras(self.conn, cartao_id), mes)

        conta = repo.obter_conta_fixa_do_cartao(self.conn, cartao_id)
        ocorrencia = repo.obter_ocorrencia_do_mes(self.conn, conta["id"], mes) if conta else None
        return Fatura(
            cartao=cartao, mes=mes, vencimento=datas.dia_no_mes(mes, cartao["dia_vencimento"]),
            itens=itens, total_centavos=sum(i.valor_centavos for i in itens),
            pago=bool(ocorrencia and ocorrencia["pago"]),
        )

    def total_fatura(self, cartao_id: int, mes: str) -> int:
        return self.totais_por_cartao(mes).get(cartao_id, 0)

    def totais_por_cartao(self, mes: str) -> dict[int, int]:
        """{cartao_id: total da fatura que vence em `mes`} (só cartões com algo a pagar)."""
        mes = datas.validar_mes(mes)
        cartoes = {c["id"]: c for c in repo_cartoes.listar_cartoes(self.conn)}
        compras_por_cartao: dict[int, list[sqlite3.Row]] = {}
        for compra in repo_cartoes.listar_todas_compras(self.conn):
            compras_por_cartao.setdefault(compra["cartao_id"], []).append(compra)

        totais = {}
        for cartao_id, compras in compras_por_cartao.items():
            itens = self._itens_do_mes(cartoes[cartao_id], compras, mes)
            if itens:
                totais[cartao_id] = sum(i.valor_centavos for i in itens)
        return totais

    def _itens_do_mes(self, cartao: sqlite3.Row, compras: list[sqlite3.Row], mes: str) -> list[ItemFatura]:
        itens = []
        for compra in compras:
            numero = regra.parcela_na_fatura(self._primeira_fatura(cartao, compra), compra["total_parcelas"], mes)
            if numero is not None:
                itens.append(ItemFatura(
                    compra_id=compra["id"], descricao=compra["descricao"], data_compra=compra["data_compra"],
                    numero_parcela=numero, total_parcelas=compra["total_parcelas"],
                    valor_centavos=compra["valor_parcela_centavos"]))
        itens.sort(key=lambda i: (i.data_compra, i.compra_id))
        return itens

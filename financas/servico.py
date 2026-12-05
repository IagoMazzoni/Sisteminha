"""Regras do módulo Finanças: gastos, parcelamentos, contas fixas e contas a pagar."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import date

from .. import datas
from ..dinheiro import para_centavos
from ..erros import NaoEncontradoErro, ValidacaoErro
from . import repositorio as repo
from .servico_cartoes import ServicoCartoes
from .validacao import MAX_PARCELAS, exigir_inteiro, exigir_texto, exigir_valor_positivo


@dataclass(frozen=True)
class ContaDoMes:
    """Uma conta fixa vista em um mês específico (linha da tela "Contas a pagar")."""
    id: int                  # id da ocorrência
    descricao: str
    categoria: str
    vencimento: date
    valor_centavos: int      # valor pago, se paga; senão o valor esperado
    pago: bool
    data_pagamento: str | None
    status: str              # "paga" | "vencida" | "pendente"
    parcela: str | None = None                 # "3/10" quando a conta tem prazo
    cartao_id: int | None = None               # preenchido quando é a fatura de um cartão
    fatura_atual_centavos: int | None = None   # só cartão: total da fatura HOJE (pode diferir do pago)


@dataclass(frozen=True)
class ResumoMes:
    pago_centavos: int
    pendente_centavos: int
    qtd_pagas: int
    qtd_total: int

    @property
    def total_centavos(self) -> int:
        return self.pago_centavos + self.pendente_centavos


@dataclass(frozen=True)
class ListagemGastos:
    gastos: list[sqlite3.Row]
    total_centavos: int
    por_categoria: list[sqlite3.Row]


@dataclass(frozen=True)
class ContaFixaView:
    """Linha da tela "Contas fixas"."""
    id: int
    descricao: str
    categoria: str
    valor_esperado_centavos: int
    dia_vencimento: int
    mes_inicio: str
    total_parcelas: int | None
    mes_fim: str | None          # último mês de cobrança, quando há prazo
    ativo: bool
    cartao_id: int | None
    situacao: str                # "Ativa" | "Inativa" | "Encerrada" | "Agendada" | "Cartão"


@dataclass(frozen=True)
class ListagemContasFixas:
    contas: list[ContaFixaView]
    previsto_centavos: int       # soma mensal das contas ativas (sem cartões, que variam)


class ServicoFinancas:
    def __init__(self, conn: sqlite3.Connection) -> None:
        self.conn = conn

    # ================================================================ categorias
    def listar_categorias(self) -> list[sqlite3.Row]:
        return repo.listar_categorias(self.conn)

    def criar_categoria(self, nome: str) -> int:
        nome = exigir_texto(nome, "o nome da categoria")
        try:
            with self.conn:
                return repo.inserir_categoria(self.conn, nome)
        except sqlite3.IntegrityError:
            raise ValidacaoErro(f"A categoria “{nome}” já existe.") from None

    def renomear_categoria(self, id_: int, nome: str) -> None:
        self._obter_categoria(id_)
        nome = exigir_texto(nome, "o nome da categoria")
        try:
            with self.conn:
                repo.renomear_categoria(self.conn, id_, nome)
        except sqlite3.IntegrityError:
            raise ValidacaoErro(f"A categoria “{nome}” já existe.") from None

    def excluir_categoria(self, id_: int) -> None:
        categoria = self._obter_categoria(id_)
        uso = repo.contar_uso_categoria(self.conn, id_)
        if uso:
            raise ValidacaoErro(
                f"A categoria “{categoria['nome']}” está em uso por {uso} lançamento(s) e não pode ser excluída."
            )
        with self.conn:
            repo.excluir_categoria(self.conn, id_)

    def _obter_categoria(self, id_: int) -> sqlite3.Row:
        categoria = repo.obter_categoria(self.conn, id_)
        if categoria is None:
            raise NaoEncontradoErro("Categoria não encontrada.")
        return categoria

    def _categoria_valida(self, valor: str | int | None) -> int:
        if valor in (None, ""):
            raise ValidacaoErro("Escolha uma categoria.")
        id_ = exigir_inteiro(valor, "Categoria", 1, 2**31)
        if repo.obter_categoria(self.conn, id_) is None:
            raise ValidacaoErro("Categoria inexistente.")
        return id_

    # ================================================================ gastos
    def registrar_gasto(
        self, descricao: str, valor: str, data: str, categoria_id: str, parcelas: str = "1"
    ) -> list[int]:
        """Registra um gasto avulso (parcelas = 1) ou uma compra parcelada.

        `valor` é o valor de CADA parcela; a data é a da primeira, e as seguintes
        caem no mesmo dia dos meses seguintes (limitado ao fim do mês).
        """
        descricao = exigir_texto(descricao, "a descrição")
        valor_centavos = exigir_valor_positivo(valor)
        primeira = datas.parse_data(data)
        categoria = self._categoria_valida(categoria_id)
        quantidade = exigir_inteiro(parcelas or "1", "O número de parcelas", 1, MAX_PARCELAS)

        with self.conn:
            if quantidade == 1:
                return [repo.inserir_despesa(
                    self.conn, descricao, valor_centavos, primeira.isoformat(), categoria, None, None, None)]
            grupo = repo.proximo_grupo_parcela(self.conn)
            return [
                repo.inserir_despesa(
                    self.conn, descricao, valor_centavos,
                    datas.adicionar_meses(primeira, indice).isoformat(),
                    categoria, grupo, indice + 1, quantidade)
                for indice in range(quantidade)
            ]

    def obter_gasto(self, id_: int) -> sqlite3.Row:
        gasto = repo.obter_despesa(self.conn, id_)
        if gasto is None:
            raise NaoEncontradoErro("Gasto não encontrado.")
        return gasto

    def atualizar_gasto(self, id_: int, descricao: str, valor: str, data: str, categoria_id: str) -> None:
        """Edita um gasto avulso ou UMA parcela (as demais parcelas não mudam)."""
        self.obter_gasto(id_)
        descricao = exigir_texto(descricao, "a descrição")
        valor_centavos = exigir_valor_positivo(valor)
        data_iso = datas.parse_data(data).isoformat()
        categoria = self._categoria_valida(categoria_id)
        with self.conn:
            repo.atualizar_despesa(self.conn, id_, descricao, valor_centavos, data_iso, categoria)

    def excluir_gasto(self, id_: int, escopo: str = "uma") -> int:
        """escopo='grupo' apaga todas as parcelas da mesma compra; qualquer outro, só este lançamento."""
        gasto = self.obter_gasto(id_)
        with self.conn:
            if escopo == "grupo" and gasto["grupo_parcela_id"] is not None:
                return repo.excluir_grupo_parcelas(self.conn, gasto["grupo_parcela_id"])
            repo.excluir_despesa(self.conn, id_)
            return 1

    def listar_gastos(self, mes: str, categoria_id: str | int | None = None) -> ListagemGastos:
        inicio, fim = datas.limites_do_mes(mes)
        filtro = self._categoria_valida(categoria_id) if categoria_id not in (None, "") else None
        gastos = repo.listar_despesas(self.conn, inicio, fim, filtro)
        return ListagemGastos(
            gastos=gastos,
            total_centavos=sum(g["valor_centavos"] for g in gastos),
            por_categoria=repo.totais_por_categoria(self.conn, inicio, fim),
        )

    def parcelamentos_em_andamento(self, hoje: date) -> list[sqlite3.Row]:
        return repo.parcelamentos_em_andamento(self.conn, hoje.isoformat())

    # ================================================================ contas fixas
    def listar_contas_fixas(self, hoje: date | None = None) -> ListagemContasFixas:
        mes_atual = datas.mes_de(hoje or date.today())
        contas = []
        for f in repo.listar_contas_fixas(self.conn):
            total = f["total_parcelas"]
            mes_fim = datas.mes_final(f["mes_inicio"], total) if total else None
            if f["cartao_id"] is not None:
                situacao = "Cartão"
            elif not f["ativo"]:
                situacao = "Inativa"
            elif mes_fim and mes_atual > mes_fim:
                situacao = "Encerrada"
            elif mes_atual < f["mes_inicio"]:
                situacao = "Agendada"
            else:
                situacao = "Ativa"
            contas.append(ContaFixaView(
                id=f["id"], descricao=f["descricao"], categoria=f["categoria_nome"],
                valor_esperado_centavos=f["valor_esperado_centavos"], dia_vencimento=f["dia_vencimento"],
                mes_inicio=f["mes_inicio"], total_parcelas=total, mes_fim=mes_fim, ativo=bool(f["ativo"]),
                cartao_id=f["cartao_id"], situacao=situacao))
        contas.sort(key=lambda c: (c.situacao in ("Inativa", "Encerrada"), c.dia_vencimento, c.descricao.casefold()))
        previsto = sum(c.valor_esperado_centavos for c in contas if c.situacao == "Ativa")
        return ListagemContasFixas(contas=contas, previsto_centavos=previsto)

    def obter_conta_fixa(self, id_: int) -> sqlite3.Row:
        conta = repo.obter_conta_fixa(self.conn, id_)
        if conta is None:
            raise NaoEncontradoErro("Conta fixa não encontrada.")
        return conta

    def criar_conta_fixa(
        self, descricao: str, valor: str, dia_vencimento: str, categoria_id: str,
        mes_inicio: str = "", ativo: bool = True, hoje: date | None = None, total_parcelas: str = "",
    ) -> int:
        """`total_parcelas` vazio = sem fim; N = cobra por N meses a partir de `mes_inicio`
        (ex.: IPTU 2026 em 10 parcelas)."""
        campos = self._validar_conta_fixa(
            descricao, valor, dia_vencimento, categoria_id, mes_inicio, hoje, total_parcelas)
        with self.conn:
            return repo.inserir_conta_fixa(
                self.conn, campos[0], campos[1], campos[2], campos[3], ativo, campos[4], campos[5])

    def atualizar_conta_fixa(
        self, id_: int, descricao: str, valor: str, dia_vencimento: str, categoria_id: str,
        mes_inicio: str = "", ativo: bool = True, hoje: date | None = None, total_parcelas: str = "",
    ) -> None:
        self._exigir_conta_editavel(self.obter_conta_fixa(id_))
        campos = self._validar_conta_fixa(
            descricao, valor, dia_vencimento, categoria_id, mes_inicio, hoje, total_parcelas)
        with self.conn:
            repo.atualizar_conta_fixa(
                self.conn, id_, campos[0], campos[1], campos[2], campos[3], ativo, campos[4], campos[5])

    def excluir_conta_fixa(self, id_: int) -> None:
        """Apaga a conta e todo o histórico mensal dela. Para só parar de cobrar, prefira desativar."""
        self._exigir_conta_editavel(self.obter_conta_fixa(id_))
        with self.conn:
            repo.excluir_conta_fixa(self.conn, id_)

    @staticmethod
    def _exigir_conta_editavel(conta: sqlite3.Row) -> None:
        if conta["cartao_id"] is not None:
            raise ValidacaoErro(
                f"“{conta['descricao']}” é gerada pelo cartão de crédito. "
                "Para alterar ou apagar, use a aba Cartões de crédito.")

    def _validar_conta_fixa(
        self, descricao: str, valor: str, dia_vencimento: str, categoria_id: str,
        mes_inicio: str, hoje: date | None, total_parcelas: str,
    ) -> tuple[str, int, int, int, str, int | None]:
        descricao = exigir_texto(descricao, "a descrição")
        valor_centavos = exigir_valor_positivo(valor)
        dia = exigir_inteiro(dia_vencimento, "O dia de vencimento", 1, 31)
        categoria = self._categoria_valida(categoria_id)
        mes = datas.validar_mes(mes_inicio) if (mes_inicio or "").strip() else datas.mes_de(hoje or date.today())
        prazo = None
        if str(total_parcelas or "").strip():
            prazo = exigir_inteiro(total_parcelas, "O número de parcelas", 1, MAX_PARCELAS)
        return descricao, valor_centavos, dia, categoria, mes, prazo

    # ================================================================ contas a pagar
    def contas_a_pagar(self, mes: str, hoje: date | None = None) -> tuple[list[ContaDoMes], ResumoMes]:
        """Contas fixas de `mes`, com status e totais. Gera as ocorrências que faltarem (idempotente).

        * Conta com prazo só aparece dentro dele (e mostra "parcela k/n").
        * Conta de cartão tem como valor a fatura do mês; sem nada a pagar, fica oculta.
        * Conta já paga continua aparecendo mesmo se o prazo/início foi editado depois (histórico).
        """
        mes = datas.validar_mes(mes)
        hoje = hoje or date.today()
        with self.conn:
            repo.gerar_ocorrencias(self.conn, mes)
        faturas = ServicoCartoes(self.conn).totais_por_cartao(mes)

        contas = []
        for linha in repo.listar_ocorrencias(self.conn, mes):
            pago = bool(linha["pago"])
            cartao_id = linha["cartao_id"]
            total = linha["total_parcelas"]
            parcela = None
            fatura_atual = None

            if cartao_id is not None:
                esperado = fatura_atual = faturas.get(cartao_id, 0)
                if esperado == 0 and not pago:
                    continue
            else:
                numero = datas.parcela_do_mes(linha["mes_inicio"], total, mes)
                dentro_do_periodo = mes >= linha["mes_inicio"] and (not total or numero is not None)
                if not dentro_do_periodo and not pago:
                    continue
                if numero is not None:
                    parcela = f"{numero}/{total}"
                esperado = linha["valor_esperado_centavos"]

            vencimento = datas.dia_no_mes(mes, linha["dia_vencimento"])
            if pago:
                status = "paga"
                valor = linha["valor_pago_centavos"]
                if valor is None:
                    valor = esperado
            else:
                status = "vencida" if vencimento < hoje else "pendente"
                valor = esperado
            contas.append(ContaDoMes(
                id=linha["id"], descricao=linha["descricao"], categoria=linha["categoria_nome"],
                vencimento=vencimento, valor_centavos=valor, pago=pago,
                data_pagamento=linha["data_pagamento"], status=status,
                parcela=parcela, cartao_id=cartao_id, fatura_atual_centavos=fatura_atual,
            ))
        contas.sort(key=lambda c: (c.vencimento, c.descricao.casefold()))

        resumo = ResumoMes(
            pago_centavos=sum(c.valor_centavos for c in contas if c.pago),
            pendente_centavos=sum(c.valor_centavos for c in contas if not c.pago),
            qtd_pagas=sum(1 for c in contas if c.pago),
            qtd_total=len(contas),
        )
        return contas, resumo

    def alternar_pagamento(
        self, ocorrencia_id: int, pago: bool, valor: str = "", hoje: date | None = None
    ) -> str:
        """Marca/desmarca a conta do mês como paga e devolve o mês (AAAA-MM) dela.

        Ao marcar, `valor` (opcional) é o valor efetivamente pago; vazio = valor esperado (RF-F17).
        Para conta de cartão, o valor esperado é a fatura do mês.
        """
        ocorrencia = repo.obter_ocorrencia(self.conn, ocorrencia_id)
        if ocorrencia is None:
            raise NaoEncontradoErro("Conta do mês não encontrada.")

        if pago:
            if (valor or "").strip():
                valor_pago = para_centavos(valor)
            elif ocorrencia["cartao_id"] is not None:
                valor_pago = ServicoCartoes(self.conn).total_fatura(
                    ocorrencia["cartao_id"], ocorrencia["mes_referencia"])
            else:
                valor_pago = ocorrencia["valor_esperado_centavos"]
            with self.conn:
                repo.marcar_pago(self.conn, ocorrencia_id, valor_pago, (hoje or date.today()).isoformat())
        else:
            with self.conn:
                repo.desmarcar_pago(self.conn, ocorrencia_id)
        return ocorrencia["mes_referencia"]

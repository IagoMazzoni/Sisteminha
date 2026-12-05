"""Rotas HTTP do módulo Finanças (camada fina: lê o formulário, chama o serviço, responde)."""
from datetime import date

from flask import Blueprint, Flask, flash, redirect, render_template, request, url_for

from .. import datas
from ..db import get_db
from ..dinheiro import campo_valor
from ..erros import ValidacaoErro
from .servico import ServicoFinancas
from .servico_cartoes import ServicoCartoes

bp = Blueprint("financas", __name__, url_prefix="/financas")


def registrar(app: Flask) -> None:
    app.register_blueprint(bp)


def _servico() -> ServicoFinancas:
    return ServicoFinancas(get_db())


def _servico_cartoes() -> ServicoCartoes:
    return ServicoCartoes(get_db())


def _mes_atual() -> str:
    return datas.mes_de(date.today())


def _mes_da_consulta() -> str:
    """Lê ?mes=AAAA-MM; se vier inválido, avisa e usa o mês atual."""
    bruto = request.args.get("mes", "").strip()
    if not bruto:
        return _mes_atual()
    try:
        return datas.validar_mes(bruto)
    except ValidacaoErro as erro:
        flash(str(erro), "erro")
        return _mes_atual()


@bp.get("/")
def index():
    return redirect(url_for("financas.contas_a_pagar"))


# ===================================================================== contas a pagar
@bp.get("/contas-a-pagar")
def contas_a_pagar():
    mes = _mes_da_consulta()
    contas, resumo = _servico().contas_a_pagar(mes, hoje=date.today())
    return render_template(
        "financas/contas_a_pagar.html", secao="contas_a_pagar",
        mes=mes, mes_rotulo=datas.rotulo_mes(mes),
        mes_anterior=datas.deslocar_mes(mes, -1), mes_proximo=datas.deslocar_mes(mes, 1),
        mes_atual=_mes_atual(), contas=contas, resumo=resumo,
    )


@bp.post("/contas-a-pagar/<int:ocorrencia_id>/pago")
def alternar_pagamento(ocorrencia_id: int):
    pago = request.form.get("pago") == "1"
    mes = request.form.get("mes") or _mes_atual()
    try:
        mes = _servico().alternar_pagamento(
            ocorrencia_id, pago, request.form.get("valor_pago", ""), hoje=date.today())
    except ValidacaoErro as erro:
        flash(str(erro), "erro")
    return redirect(url_for("financas.contas_a_pagar", mes=mes))


# ===================================================================== contas fixas
@bp.get("/contas-fixas")
def contas_fixas():
    return render_template(
        "financas/contas_fixas.html", secao="contas_fixas",
        listagem=_servico().listar_contas_fixas(date.today()))


def _dados_conta_fixa() -> dict:
    return {
        "descricao": request.form.get("descricao", ""),
        "valor": request.form.get("valor", ""),
        "dia_vencimento": request.form.get("dia_vencimento", ""),
        "categoria_id": request.form.get("categoria_id", ""),
        "mes_inicio": request.form.get("mes_inicio", ""),
        "total_parcelas": request.form.get("total_parcelas", ""),
        "ativo": request.form.get("ativo") == "1",
    }


@bp.route("/contas-fixas/nova", methods=["GET", "POST"])
def nova_conta_fixa():
    servico = _servico()
    if request.method == "POST":
        conta = _dados_conta_fixa()
        try:
            servico.criar_conta_fixa(**conta, hoje=date.today())
        except ValidacaoErro as erro:
            flash(str(erro), "erro")
        else:
            flash("Conta fixa cadastrada.")
            return redirect(url_for("financas.contas_fixas"))
    else:
        conta = {"mes_inicio": _mes_atual(), "ativo": True}
    return render_template(
        "financas/conta_fixa_form.html", secao="contas_fixas", titulo="Nova conta fixa",
        conta=conta, categorias=servico.listar_categorias())


@bp.route("/contas-fixas/<int:conta_id>/editar", methods=["GET", "POST"])
def editar_conta_fixa(conta_id: int):
    servico = _servico()
    original = servico.obter_conta_fixa(conta_id)   # 404 se não existir
    if original["cartao_id"] is not None:
        flash("Esta conta é gerada pelo cartão de crédito: altere-a na aba Cartões de crédito.", "erro")
        return redirect(url_for("financas.contas_fixas"))
    if request.method == "POST":
        conta = _dados_conta_fixa()
        try:
            servico.atualizar_conta_fixa(conta_id, **conta, hoje=date.today())
        except ValidacaoErro as erro:
            flash(str(erro), "erro")
        else:
            flash("Conta fixa atualizada.")
            return redirect(url_for("financas.contas_fixas"))
    else:
        conta = {
            "descricao": original["descricao"],
            "valor": campo_valor(original["valor_esperado_centavos"]),
            "dia_vencimento": original["dia_vencimento"],
            "categoria_id": original["categoria_id"],
            "mes_inicio": original["mes_inicio"],
            "total_parcelas": original["total_parcelas"] or "",
            "ativo": bool(original["ativo"]),
        }
    return render_template(
        "financas/conta_fixa_form.html", secao="contas_fixas", titulo="Editar conta fixa",
        conta=conta, categorias=servico.listar_categorias())


@bp.post("/contas-fixas/<int:conta_id>/excluir")
def excluir_conta_fixa(conta_id: int):
    try:
        _servico().excluir_conta_fixa(conta_id)
    except ValidacaoErro as erro:
        flash(str(erro), "erro")
    else:
        flash("Conta fixa excluída (junto com o histórico de pagamentos dela).")
    return redirect(url_for("financas.contas_fixas"))


# ===================================================================== gastos
@bp.get("/gastos")
def gastos():
    mes = _mes_da_consulta()
    categoria = request.args.get("categoria", "")
    servico = _servico()
    try:
        listagem = servico.listar_gastos(mes, categoria)
    except ValidacaoErro as erro:
        flash(str(erro), "erro")
        categoria = ""
        listagem = servico.listar_gastos(mes)
    return render_template(
        "financas/gastos.html", secao="gastos",
        mes=mes, mes_rotulo=datas.rotulo_mes(mes),
        mes_anterior=datas.deslocar_mes(mes, -1), mes_proximo=datas.deslocar_mes(mes, 1),
        mes_atual=_mes_atual(), categoria=str(categoria), listagem=listagem,
        categorias=servico.listar_categorias(),
        parcelamentos=servico.parcelamentos_em_andamento(date.today()),
    )


@bp.route("/gastos/novo", methods=["GET", "POST"])
def novo_gasto():
    servico = _servico()
    if request.method == "POST":
        gasto = request.form.to_dict()
        try:
            ids = servico.registrar_gasto(
                gasto.get("descricao"), gasto.get("valor"), gasto.get("data"),
                gasto.get("categoria_id"), gasto.get("parcelas") or "1")
        except ValidacaoErro as erro:
            flash(str(erro), "erro")
        else:
            flash("Gasto registrado." if len(ids) == 1 else f"Compra parcelada registrada ({len(ids)} parcelas).")
            return redirect(url_for("financas.gastos", mes=gasto["data"][:7]))
    else:
        gasto = {"data": date.today().isoformat(), "parcelas": "1"}
    return render_template(
        "financas/gasto_form.html", secao="gastos", titulo="Novo gasto", editando=False,
        gasto=gasto, parcela=None, categorias=servico.listar_categorias())


@bp.route("/gastos/<int:gasto_id>/editar", methods=["GET", "POST"])
def editar_gasto(gasto_id: int):
    servico = _servico()
    original = servico.obter_gasto(gasto_id)   # 404 se não existir
    if request.method == "POST":
        gasto = request.form.to_dict()
        try:
            servico.atualizar_gasto(
                gasto_id, gasto.get("descricao"), gasto.get("valor"), gasto.get("data"), gasto.get("categoria_id"))
        except ValidacaoErro as erro:
            flash(str(erro), "erro")
        else:
            flash("Gasto atualizado.")
            return redirect(url_for("financas.gastos", mes=gasto["data"][:7]))
    else:
        gasto = {
            "descricao": original["descricao"],
            "valor": campo_valor(original["valor_centavos"]),
            "data": original["data"],
            "categoria_id": original["categoria_id"],
        }
    return render_template(
        "financas/gasto_form.html", secao="gastos", titulo="Editar gasto", editando=True,
        gasto=gasto, parcela=original, categorias=servico.listar_categorias())


@bp.post("/gastos/<int:gasto_id>/excluir")
def excluir_gasto(gasto_id: int):
    servico = _servico()
    mes = servico.obter_gasto(gasto_id)["data"][:7]
    apagados = servico.excluir_gasto(gasto_id, request.form.get("escopo", "uma"))
    flash("Gasto excluído." if apagados == 1 else f"Compra parcelada excluída ({apagados} parcelas).")
    return redirect(url_for("financas.gastos", mes=mes))


# ===================================================================== categorias
@bp.route("/categorias", methods=["GET", "POST"])
def categorias():
    servico = _servico()
    if request.method == "POST":
        try:
            servico.criar_categoria(request.form.get("nome", ""))
        except ValidacaoErro as erro:
            flash(str(erro), "erro")
        else:
            flash("Categoria criada.")
        return redirect(url_for("financas.categorias"))
    return render_template("financas/categorias.html", secao="categorias", categorias=servico.listar_categorias())


@bp.post("/categorias/<int:categoria_id>/renomear")
def renomear_categoria(categoria_id: int):
    try:
        _servico().renomear_categoria(categoria_id, request.form.get("nome", ""))
    except ValidacaoErro as erro:
        flash(str(erro), "erro")
    else:
        flash("Categoria renomeada.")
    return redirect(url_for("financas.categorias"))


@bp.post("/categorias/<int:categoria_id>/excluir")
def excluir_categoria(categoria_id: int):
    try:
        _servico().excluir_categoria(categoria_id)
    except ValidacaoErro as erro:
        flash(str(erro), "erro")
    else:
        flash("Categoria excluída.")
    return redirect(url_for("financas.categorias"))


# ===================================================================== cartões de crédito
@bp.get("/cartoes")
def cartoes():
    servico = _servico_cartoes()
    mes = _mes_atual()
    proximo = datas.deslocar_mes(mes, 1)
    return render_template(
        "financas/cartoes.html", secao="cartoes", cartoes=servico.listar_cartoes(),
        mes=mes, mes_rotulo=datas.rotulo_mes(mes), proximo=proximo, proximo_rotulo=datas.rotulo_mes(proximo),
        totais_mes=servico.totais_por_cartao(mes), totais_proximo=servico.totais_por_cartao(proximo))


def _dados_cartao() -> dict[str, str]:
    return {
        "nome": request.form.get("nome", ""),
        "dia_fechamento": request.form.get("dia_fechamento", ""),
        "dia_vencimento": request.form.get("dia_vencimento", ""),
    }


@bp.route("/cartoes/novo", methods=["GET", "POST"])
def novo_cartao():
    cartao: dict = {}
    if request.method == "POST":
        cartao = _dados_cartao()
        try:
            cartao_id = _servico_cartoes().criar_cartao(**cartao)
        except ValidacaoErro as erro:
            flash(str(erro), "erro")
        else:
            flash("Cartão cadastrado. A conta dele já aparece em Contas a pagar quando houver fatura.")
            return redirect(url_for("financas.cartao", cartao_id=cartao_id))
    return render_template("financas/cartao_form.html", secao="cartoes", titulo="Novo cartão", cartao=cartao)


@bp.route("/cartoes/<int:cartao_id>/editar", methods=["GET", "POST"])
def editar_cartao(cartao_id: int):
    servico = _servico_cartoes()
    cartao = dict(servico.obter_cartao(cartao_id))   # 404 se não existir
    if request.method == "POST":
        cartao = _dados_cartao()
        try:
            servico.atualizar_cartao(cartao_id, **cartao)
        except ValidacaoErro as erro:
            flash(str(erro), "erro")
        else:
            flash("Cartão atualizado.")
            return redirect(url_for("financas.cartao", cartao_id=cartao_id))
    return render_template(
        "financas/cartao_form.html", secao="cartoes", titulo="Editar cartão", cartao=cartao, editando=True)


@bp.post("/cartoes/<int:cartao_id>/excluir")
def excluir_cartao(cartao_id: int):
    _servico_cartoes().excluir_cartao(cartao_id)
    flash("Cartão excluído, junto com as compras e o histórico de faturas dele.")
    return redirect(url_for("financas.cartoes"))


@bp.get("/cartoes/<int:cartao_id>")
def cartao(cartao_id: int):
    servico = _servico_cartoes()
    mes = _mes_da_consulta()
    fatura = servico.fatura(cartao_id, mes)
    return render_template(
        "financas/cartao.html", secao="cartoes", fatura=fatura, cartao=fatura.cartao,
        compras=servico.listar_compras(cartao_id), hoje=date.today(),
        mes=mes, mes_rotulo=datas.rotulo_mes(mes),
        mes_anterior=datas.deslocar_mes(mes, -1), mes_proximo=datas.deslocar_mes(mes, 1), mes_atual=_mes_atual())


@bp.route("/cartoes/<int:cartao_id>/compras/nova", methods=["GET", "POST"])
def nova_compra(cartao_id: int):
    servico = _servico_cartoes()
    cartao = servico.obter_cartao(cartao_id)
    if request.method == "POST":
        compra = request.form.to_dict()
        try:
            compra_id = servico.registrar_compra(
                cartao_id, compra.get("descricao"), compra.get("valor"), compra.get("parcelas") or "1",
                compra.get("data"))
        except ValidacaoErro as erro:
            flash(str(erro), "erro")
        else:
            visao = servico.visao_da_compra(cartao_id, compra_id)
            flash(f"Compra registrada. A 1ª parcela cai na fatura de {datas.rotulo_mes(visao.primeira_fatura)}.")
            return redirect(url_for("financas.cartao", cartao_id=cartao_id, mes=visao.primeira_fatura))
    else:
        compra = {"data": date.today().isoformat(), "parcelas": "1"}
    return render_template(
        "financas/compra_form.html", secao="cartoes", titulo="Nova compra", cartao=cartao, compra=compra)


@bp.route("/cartoes/<int:cartao_id>/compras/<int:compra_id>/editar", methods=["GET", "POST"])
def editar_compra(cartao_id: int, compra_id: int):
    servico = _servico_cartoes()
    cartao = servico.obter_cartao(cartao_id)
    original = servico.obter_compra(cartao_id, compra_id)   # 404 se não for deste cartão
    if request.method == "POST":
        compra = request.form.to_dict()
        try:
            servico.atualizar_compra(
                cartao_id, compra_id, compra.get("descricao"), compra.get("valor"),
                compra.get("parcelas") or "1", compra.get("data"))
        except ValidacaoErro as erro:
            flash(str(erro), "erro")
        else:
            flash("Compra atualizada.")
            return redirect(url_for("financas.cartao", cartao_id=cartao_id))
    else:
        compra = {
            "descricao": original["descricao"], "valor": campo_valor(original["valor_parcela_centavos"]),
            "parcelas": original["total_parcelas"], "data": original["data_compra"],
        }
    return render_template(
        "financas/compra_form.html", secao="cartoes", titulo="Editar compra", cartao=cartao, compra=compra)


@bp.post("/cartoes/<int:cartao_id>/compras/<int:compra_id>/excluir")
def excluir_compra(cartao_id: int, compra_id: int):
    _servico_cartoes().excluir_compra(cartao_id, compra_id)
    flash("Compra excluída.")
    return redirect(url_for("financas.cartao", cartao_id=cartao_id))

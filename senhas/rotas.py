"""Rotas HTTP do módulo Senhas (camada fina: lê o formulário, chama o serviço, responde)."""
from flask import Blueprint, Flask, current_app, flash, redirect, render_template, request, url_for

from ..db import get_db
from ..erros import ValidacaoErro
from .servico import ServicoSenhas, construir_indice

bp = Blueprint("senhas", __name__, url_prefix="/senhas")


def registrar(app: Flask) -> None:
    app.extensions["indice_senhas"] = construir_indice(get_db())
    app.register_blueprint(bp)


def _servico() -> ServicoSenhas:
    return ServicoSenhas(get_db(), current_app.extensions["indice_senhas"])


def _dados_do_formulario() -> dict[str, str]:
    return {
        "servico": request.form.get("servico", ""),
        "login": request.form.get("login", ""),
        "senha": request.form.get("senha", ""),
        "observacoes": request.form.get("observacoes", ""),
    }


@bp.get("/")
def listar():
    termo = request.args.get("q", "").strip()
    servico = _servico()
    grupos = servico.agrupar_por_servico(servico.listar(termo))
    return render_template("senhas/lista.html", grupos=grupos, termo=termo)


@bp.route("/nova", methods=["GET", "POST"])
def nova():
    credencial: dict = {}
    if request.method == "POST":
        credencial = _dados_do_formulario()
        try:
            _servico().criar(**credencial)
        except ValidacaoErro as erro:
            flash(str(erro), "erro")
        else:
            flash("Credencial cadastrada.")
            return redirect(url_for("senhas.listar", q=credencial["servico"]))
    return render_template("senhas/form.html", titulo="Nova credencial", cred=credencial)


@bp.route("/<int:credencial_id>/editar", methods=["GET", "POST"])
def editar(credencial_id: int):
    servico = _servico()
    credencial = dict(servico.obter(credencial_id))   # 404 se não existir
    if request.method == "POST":
        credencial = _dados_do_formulario()
        try:
            servico.atualizar(credencial_id, **credencial)
        except ValidacaoErro as erro:
            flash(str(erro), "erro")
        else:
            flash("Credencial atualizada.")
            return redirect(url_for("senhas.listar", q=credencial["servico"]))
    return render_template("senhas/form.html", titulo="Editar credencial", cred=credencial)


@bp.post("/<int:credencial_id>/excluir")
def excluir(credencial_id: int):
    _servico().excluir(credencial_id)
    flash("Credencial excluída.")
    return redirect(url_for("senhas.listar"))

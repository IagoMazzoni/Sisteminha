"""Sisteminha — sistema pessoal local (Flask + SQLite)."""
import logging
from pathlib import Path

from flask import Flask, render_template

from . import db
from .datas import data_br, mes_br
from .dinheiro import brl, campo_valor
from .erros import NaoEncontradoErro


def create_app(config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY="uso-local-sem-seguranca",  # só para as mensagens flash
        DATABASE=str(Path(app.instance_path) / "sisteminha.db"),
    )
    if config:
        app.config.update(config)
    app.logger.setLevel(logging.INFO)   # mostra no terminal avisos de migração/backup
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    app.jinja_env.filters.update(brl=brl, campo_valor=campo_valor, data_br=data_br, mes_br=mes_br)

    with app.app_context():
        db.inicializar_banco()

    # Import tardio: os módulos importam `sisteminha.modulo`, `.db` etc.
    from .registro import MODULOS

    ativos = []
    for modulo in MODULOS:
        try:
            with app.app_context():
                modulo.registrar(app)
            ativos.append(modulo)
        except Exception:  # um módulo quebrado não derruba os demais (RF-SYS03)
            app.logger.exception("Falha ao carregar o módulo %r", modulo.chave)

    @app.context_processor
    def injetar_modulos():
        return {"modulos": ativos}

    @app.get("/")
    def inicio():
        return render_template("index.html")

    @app.errorhandler(NaoEncontradoErro)
    def _nao_encontrado(erro):
        return render_template("404.html", mensagem=str(erro)), 404

    @app.errorhandler(404)
    def _pagina_inexistente(_erro):
        return render_template("404.html", mensagem="Página não encontrada."), 404

    return app

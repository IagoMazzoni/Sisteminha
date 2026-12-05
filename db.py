"""Acesso ao SQLite: uma conexão por requisição, guardada em `flask.g`."""
import sqlite3
from pathlib import Path

from flask import Flask, current_app, g

from .migracoes import migrar


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        conexao = sqlite3.connect(current_app.config["DATABASE"])
        conexao.row_factory = sqlite3.Row
        conexao.execute("PRAGMA foreign_keys = ON")
        g.db = conexao
    return g.db


def fechar_db(_erro=None) -> None:
    conexao = g.pop("db", None)
    if conexao is not None:
        conexao.close()


def inicializar_banco() -> None:
    """Aplica as migrações pendentes (com backup antes, se o banco já tinha dados)."""
    pasta_backup = Path(current_app.config["DATABASE"]).parent / "backups"
    for mensagem in migrar(get_db(), pasta_backup):
        current_app.logger.info(mensagem)


def init_app(app: Flask) -> None:
    app.teardown_appcontext(fechar_db)

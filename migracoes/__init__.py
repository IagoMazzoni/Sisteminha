"""Migrações versionadas do banco SQLite.

Como funciona
-------------
* Cada mudança no esquema é um arquivo `NNN_descricao.sql` nesta pasta (001, 002, 003...).
* A versão do banco fica no próprio arquivo .db (`PRAGMA user_version`).
* Ao iniciar, o programa aplica, em ordem, só as migrações com número maior que a versão do banco.
* Antes de aplicar qualquer uma, se o banco já tem dados, é feita uma CÓPIA em
  `instance/backups/` (as 10 mais recentes são mantidas).
* Cada migração roda numa transação: se der erro, tudo é desfeito, o banco fica como estava
  e o programa não sobe (melhor parar do que trabalhar com um banco pela metade).
* Um banco de versão mais NOVA que o programa nunca é alterado (evita rodar código antigo
  sobre dados novos).

Para mudar o banco no futuro: crie `003_alguma_coisa.sql`. Nunca edite uma migração já entregue.
"""
from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

PASTA_SQL = Path(__file__).parent
MANTER_BACKUPS = 10
_NOME_ARQUIVO = re.compile(r"^(\d{3})_(.+)\.sql$")


class MigracaoErro(Exception):
    """Falha ao migrar o banco. O banco foi preservado no estado anterior."""


@dataclass(frozen=True)
class Migracao:
    versao: int
    nome: str
    sql: str


def carregar(pasta: Path = PASTA_SQL) -> list[Migracao]:
    migracoes = []
    for caminho in sorted(pasta.glob("*.sql")):
        correspondencia = _NOME_ARQUIVO.match(caminho.name)
        if not correspondencia:
            raise MigracaoErro(f"Nome de migração inválido: {caminho.name} (use NNN_descricao.sql)")
        migracoes.append(
            Migracao(int(correspondencia[1]), correspondencia[2], caminho.read_text(encoding="utf-8")))
    for esperado, migracao in enumerate(migracoes, start=1):
        if migracao.versao != esperado:
            raise MigracaoErro(f"Sequência de migrações quebrada: esperava {esperado:03d}, achei {migracao.versao:03d}.")
    return migracoes


def versao_atual(conn: sqlite3.Connection) -> int:
    return conn.execute("PRAGMA user_version").fetchone()[0]


def _tem_tabelas(conn: sqlite3.Connection) -> bool:
    return conn.execute(
        "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
    ).fetchone()[0] > 0


def fazer_backup(conn: sqlite3.Connection, pasta: Path, versao: int) -> Path:
    pasta.mkdir(parents=True, exist_ok=True)
    carimbo = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    destino = pasta / f"backup-{carimbo}-v{versao}.db"
    copia = sqlite3.connect(destino)
    try:
        conn.backup(copia)          # cópia consistente, mesmo com o banco aberto
    finally:
        copia.close()
    for antigo in sorted(pasta.glob("backup-*.db"))[:-MANTER_BACKUPS]:
        antigo.unlink(missing_ok=True)
    return destino


def migrar(conn: sqlite3.Connection, pasta_backup: Path, migracoes: list[Migracao] | None = None) -> list[str]:
    """Leva o banco até a última versão. Devolve mensagens para o log (vazio = nada a fazer)."""
    migracoes = carregar() if migracoes is None else migracoes
    atual = versao_atual(conn)
    ultima = migracoes[-1].versao if migracoes else 0

    if atual > ultima:
        raise MigracaoErro(
            f"O banco está na versão {atual}, mais nova que a deste programa ({ultima}). "
            "Atualize o programa; o banco não foi alterado.")

    pendentes = [m for m in migracoes if m.versao > atual]
    if not pendentes:
        return []

    mensagens = []
    if _tem_tabelas(conn):
        backup = fazer_backup(conn, pasta_backup, atual)
        mensagens.append(f"Backup do banco (versão {atual}) salvo em {backup}")

    conn.execute("PRAGMA foreign_keys = OFF")
    if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 0:
        raise MigracaoErro("Não foi possível desligar as chaves estrangeiras; migração cancelada por segurança.")
    try:
        for migracao in pendentes:
            _aplicar(conn, migracao)
            mensagens.append(f"Banco atualizado para a versão {migracao.versao} ({migracao.nome})")
    finally:
        conn.execute("PRAGMA foreign_keys = ON")
    return mensagens


def _aplicar(conn: sqlite3.Connection, migracao: Migracao) -> None:
    try:
        conn.executescript("BEGIN;\n" + migracao.sql)      # transação fica aberta até o commit abaixo
        problemas = conn.execute("PRAGMA foreign_key_check").fetchall()
        if problemas:
            raise MigracaoErro(f"A migração {migracao.versao:03d} deixaria {len(problemas)} referência(s) quebrada(s).")
        conn.execute(f"PRAGMA user_version = {int(migracao.versao)}")
        conn.commit()
    except BaseException as erro:
        if conn.in_transaction:
            conn.rollback()
        if isinstance(erro, MigracaoErro):
            raise
        raise MigracaoErro(
            f"Falha na migração {migracao.versao:03d} ({migracao.nome}): {erro}. "
            "O banco foi mantido como estava.") from erro

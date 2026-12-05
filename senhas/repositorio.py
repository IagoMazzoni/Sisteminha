"""Acesso a dados de credenciais (somente SQL; sem regras de negócio)."""
import sqlite3


def inserir(conn: sqlite3.Connection, servico: str, login: str, senha: str, observacoes: str) -> int:
    cursor = conn.execute(
        "INSERT INTO credencial (servico, login, senha, observacoes) VALUES (?, ?, ?, ?)",
        (servico, login, senha, observacoes),
    )
    return cursor.lastrowid


def atualizar(conn: sqlite3.Connection, id_: int, servico: str, login: str, senha: str, observacoes: str) -> None:
    conn.execute(
        "UPDATE credencial SET servico = ?, login = ?, senha = ?, observacoes = ?, "
        "atualizado_em = datetime('now') WHERE id = ?",
        (servico, login, senha, observacoes, id_),
    )


def excluir(conn: sqlite3.Connection, id_: int) -> None:
    conn.execute("DELETE FROM credencial WHERE id = ?", (id_,))


def obter(conn: sqlite3.Connection, id_: int) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM credencial WHERE id = ?", (id_,)).fetchone()


def listar(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM credencial ORDER BY servico COLLATE NOCASE, login COLLATE NOCASE"
    ).fetchall()


def listar_por_ids(conn: sqlite3.Connection, ids: list[int]) -> list[sqlite3.Row]:
    if not ids:
        return []
    marcadores = ",".join("?" * len(ids))
    return conn.execute(f"SELECT * FROM credencial WHERE id IN ({marcadores})", ids).fetchall()

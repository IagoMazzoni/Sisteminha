"""Acesso a dados de cartões e compras no cartão (somente SQL)."""
import sqlite3

Linha = sqlite3.Row


# ------------------------------------------------------------------ cartões
def inserir_cartao(conn: sqlite3.Connection, nome: str, dia_fechamento: int, dia_vencimento: int) -> int:
    return conn.execute(
        "INSERT INTO cartao (nome, dia_fechamento, dia_vencimento) VALUES (?, ?, ?)",
        (nome, dia_fechamento, dia_vencimento),
    ).lastrowid


def atualizar_cartao(conn: sqlite3.Connection, id_: int, nome: str, dia_fechamento: int, dia_vencimento: int) -> None:
    conn.execute(
        "UPDATE cartao SET nome = ?, dia_fechamento = ?, dia_vencimento = ? WHERE id = ?",
        (nome, dia_fechamento, dia_vencimento, id_),
    )


def excluir_cartao(conn: sqlite3.Connection, id_: int) -> None:
    """Apaga o cartão; compras, conta fixa e histórico de pagamentos saem em cascata."""
    conn.execute("DELETE FROM cartao WHERE id = ?", (id_,))


def obter_cartao(conn: sqlite3.Connection, id_: int) -> Linha | None:
    return conn.execute("SELECT * FROM cartao WHERE id = ?", (id_,)).fetchone()


def listar_cartoes(conn: sqlite3.Connection) -> list[Linha]:
    return conn.execute("SELECT * FROM cartao ORDER BY nome COLLATE NOCASE").fetchall()


def sincronizar_conta_fixa(conn: sqlite3.Connection, cartao_id: int, descricao: str, dia_vencimento: int) -> None:
    conn.execute(
        "UPDATE despesa_fixa SET descricao = ?, dia_vencimento = ? WHERE cartao_id = ?",
        (descricao, dia_vencimento, cartao_id),
    )


def obter_ou_criar_categoria(conn: sqlite3.Connection, nome: str) -> int:
    conn.execute("INSERT OR IGNORE INTO categoria (nome) VALUES (?)", (nome,))
    return conn.execute("SELECT id FROM categoria WHERE nome = ?", (nome,)).fetchone()[0]


# ------------------------------------------------------------------ compras
def inserir_compra(
    conn: sqlite3.Connection, cartao_id: int, descricao: str, valor_parcela_centavos: int,
    total_parcelas: int, data_compra: str,
) -> int:
    return conn.execute(
        "INSERT INTO compra_cartao (cartao_id, descricao, valor_parcela_centavos, total_parcelas, data_compra) "
        "VALUES (?, ?, ?, ?, ?)",
        (cartao_id, descricao, valor_parcela_centavos, total_parcelas, data_compra),
    ).lastrowid


def atualizar_compra(
    conn: sqlite3.Connection, id_: int, descricao: str, valor_parcela_centavos: int,
    total_parcelas: int, data_compra: str,
) -> None:
    conn.execute(
        "UPDATE compra_cartao SET descricao = ?, valor_parcela_centavos = ?, total_parcelas = ?, "
        "data_compra = ? WHERE id = ?",
        (descricao, valor_parcela_centavos, total_parcelas, data_compra, id_),
    )


def excluir_compra(conn: sqlite3.Connection, id_: int) -> None:
    conn.execute("DELETE FROM compra_cartao WHERE id = ?", (id_,))


def obter_compra(conn: sqlite3.Connection, id_: int) -> Linha | None:
    return conn.execute("SELECT * FROM compra_cartao WHERE id = ?", (id_,)).fetchone()


def listar_compras(conn: sqlite3.Connection, cartao_id: int) -> list[Linha]:
    return conn.execute(
        "SELECT * FROM compra_cartao WHERE cartao_id = ? ORDER BY data_compra DESC, id DESC", (cartao_id,)
    ).fetchall()


def listar_todas_compras(conn: sqlite3.Connection) -> list[Linha]:
    return conn.execute("SELECT * FROM compra_cartao").fetchall()

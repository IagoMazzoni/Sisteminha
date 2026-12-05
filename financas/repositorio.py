"""Acesso a dados do módulo Finanças (somente SQL; sem regras de negócio)."""
import sqlite3

Linha = sqlite3.Row


# ------------------------------------------------------------------ categorias
def listar_categorias(conn: sqlite3.Connection) -> list[Linha]:
    return conn.execute("SELECT * FROM categoria ORDER BY nome COLLATE NOCASE").fetchall()


def obter_categoria(conn: sqlite3.Connection, id_: int) -> Linha | None:
    return conn.execute("SELECT * FROM categoria WHERE id = ?", (id_,)).fetchone()


def inserir_categoria(conn: sqlite3.Connection, nome: str) -> int:
    return conn.execute("INSERT INTO categoria (nome) VALUES (?)", (nome,)).lastrowid


def renomear_categoria(conn: sqlite3.Connection, id_: int, nome: str) -> None:
    conn.execute("UPDATE categoria SET nome = ? WHERE id = ?", (nome, id_))


def excluir_categoria(conn: sqlite3.Connection, id_: int) -> None:
    conn.execute("DELETE FROM categoria WHERE id = ?", (id_,))


def contar_uso_categoria(conn: sqlite3.Connection, id_: int) -> int:
    return conn.execute(
        "SELECT (SELECT COUNT(*) FROM despesa WHERE categoria_id = ?)"
        "     + (SELECT COUNT(*) FROM despesa_fixa WHERE categoria_id = ?)",
        (id_, id_),
    ).fetchone()[0]


# ------------------------------------------------------------------ despesas
_SELECT_DESPESA = (
    "SELECT d.*, c.nome AS categoria_nome FROM despesa d "
    "JOIN categoria c ON c.id = d.categoria_id"
)


def proximo_grupo_parcela(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COALESCE(MAX(grupo_parcela_id), 0) + 1 FROM despesa").fetchone()[0]


def inserir_despesa(
    conn: sqlite3.Connection, descricao: str, valor_centavos: int, data: str, categoria_id: int,
    grupo_parcela_id: int | None, numero_parcela: int | None, total_parcelas: int | None,
) -> int:
    return conn.execute(
        "INSERT INTO despesa (descricao, valor_centavos, data, categoria_id, "
        "grupo_parcela_id, numero_parcela, total_parcelas) VALUES (?, ?, ?, ?, ?, ?, ?)",
        (descricao, valor_centavos, data, categoria_id, grupo_parcela_id, numero_parcela, total_parcelas),
    ).lastrowid


def obter_despesa(conn: sqlite3.Connection, id_: int) -> Linha | None:
    return conn.execute(f"{_SELECT_DESPESA} WHERE d.id = ?", (id_,)).fetchone()


def atualizar_despesa(
    conn: sqlite3.Connection, id_: int, descricao: str, valor_centavos: int, data: str, categoria_id: int
) -> None:
    conn.execute(
        "UPDATE despesa SET descricao = ?, valor_centavos = ?, data = ?, categoria_id = ? WHERE id = ?",
        (descricao, valor_centavos, data, categoria_id, id_),
    )


def excluir_despesa(conn: sqlite3.Connection, id_: int) -> None:
    conn.execute("DELETE FROM despesa WHERE id = ?", (id_,))


def excluir_grupo_parcelas(conn: sqlite3.Connection, grupo_parcela_id: int) -> int:
    return conn.execute("DELETE FROM despesa WHERE grupo_parcela_id = ?", (grupo_parcela_id,)).rowcount


def listar_despesas(
    conn: sqlite3.Connection, inicio: str, fim: str, categoria_id: int | None = None
) -> list[Linha]:
    sql = f"{_SELECT_DESPESA} WHERE d.data BETWEEN ? AND ?"
    parametros: list = [inicio, fim]
    if categoria_id is not None:
        sql += " AND d.categoria_id = ?"
        parametros.append(categoria_id)
    return conn.execute(sql + " ORDER BY d.data DESC, d.id DESC", parametros).fetchall()


def totais_por_categoria(conn: sqlite3.Connection, inicio: str, fim: str) -> list[Linha]:
    return conn.execute(
        "SELECT c.id AS categoria_id, c.nome, SUM(d.valor_centavos) AS total_centavos "
        "FROM despesa d JOIN categoria c ON c.id = d.categoria_id "
        "WHERE d.data BETWEEN ? AND ? GROUP BY c.id ORDER BY total_centavos DESC",
        (inicio, fim),
    ).fetchall()


def parcelamentos_em_andamento(conn: sqlite3.Connection, hoje: str) -> list[Linha]:
    """Compras parceladas que ainda têm parcelas por vencer (data > hoje)."""
    return conn.execute(
        """
        SELECT grupo_parcela_id                                      AS grupo,
               MIN(descricao)                                        AS descricao,
               COUNT(*)                                              AS total,
               SUM(CASE WHEN data <= :hoje THEN 1 ELSE 0 END)        AS vencidas,
               SUM(CASE WHEN data >  :hoje THEN 1 ELSE 0 END)        AS restantes,
               SUM(CASE WHEN data >  :hoje THEN valor_centavos ELSE 0 END) AS restante_centavos,
               MAX(valor_centavos)                                   AS valor_parcela,
               MAX(data)                                             AS ultima_data
          FROM despesa
         WHERE grupo_parcela_id IS NOT NULL
         GROUP BY grupo_parcela_id
        HAVING restantes > 0
         ORDER BY ultima_data, grupo
        """,
        {"hoje": hoje},
    ).fetchall()


# ------------------------------------------------------------------ contas fixas
_SELECT_FIXA = (
    "SELECT f.*, c.nome AS categoria_nome FROM despesa_fixa f "
    "JOIN categoria c ON c.id = f.categoria_id"
)


def inserir_conta_fixa(
    conn: sqlite3.Connection, descricao: str, valor_esperado_centavos: int, dia_vencimento: int,
    categoria_id: int, ativo: bool, mes_inicio: str,
    total_parcelas: int | None = None, cartao_id: int | None = None,
) -> int:
    return conn.execute(
        "INSERT INTO despesa_fixa (descricao, valor_esperado_centavos, dia_vencimento, "
        "categoria_id, ativo, mes_inicio, total_parcelas, cartao_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (descricao, valor_esperado_centavos, dia_vencimento, categoria_id, int(ativo), mes_inicio,
         total_parcelas, cartao_id),
    ).lastrowid


def atualizar_conta_fixa(
    conn: sqlite3.Connection, id_: int, descricao: str, valor_esperado_centavos: int,
    dia_vencimento: int, categoria_id: int, ativo: bool, mes_inicio: str, total_parcelas: int | None = None,
) -> None:
    conn.execute(
        "UPDATE despesa_fixa SET descricao = ?, valor_esperado_centavos = ?, dia_vencimento = ?, "
        "categoria_id = ?, ativo = ?, mes_inicio = ?, total_parcelas = ? WHERE id = ?",
        (descricao, valor_esperado_centavos, dia_vencimento, categoria_id, int(ativo), mes_inicio,
         total_parcelas, id_),
    )


def obter_conta_fixa_do_cartao(conn: sqlite3.Connection, cartao_id: int) -> Linha | None:
    return conn.execute(f"{_SELECT_FIXA} WHERE f.cartao_id = ?", (cartao_id,)).fetchone()


def excluir_conta_fixa(conn: sqlite3.Connection, id_: int) -> None:
    conn.execute("DELETE FROM despesa_fixa WHERE id = ?", (id_,))   # ocorrências saem em cascata


def obter_conta_fixa(conn: sqlite3.Connection, id_: int) -> Linha | None:
    return conn.execute(f"{_SELECT_FIXA} WHERE f.id = ?", (id_,)).fetchone()


def listar_contas_fixas(conn: sqlite3.Connection) -> list[Linha]:
    return conn.execute(f"{_SELECT_FIXA} ORDER BY f.ativo DESC, f.dia_vencimento, f.descricao COLLATE NOCASE").fetchall()


# ------------------------------------------------------------------ ocorrências mensais
def gerar_ocorrencias(conn: sqlite3.Connection, mes: str) -> None:
    """Cria a ocorrência de `mes` para cada conta fixa ativa que existe nele (já começou e,
    se tem prazo, ainda não terminou). Idempotente."""
    indice = _indice_mes(mes)
    conn.execute(
        "INSERT OR IGNORE INTO despesa_fixa_ocorrencia (despesa_fixa_id, mes_referencia) "
        "SELECT id, :mes FROM despesa_fixa "
        " WHERE ativo = 1 AND mes_inicio <= :mes "
        "   AND (total_parcelas IS NULL "
        "        OR :indice < CAST(substr(mes_inicio, 1, 4) AS INTEGER) * 12 "
        "                     + CAST(substr(mes_inicio, 6, 2) AS INTEGER) - 1 + total_parcelas)",
        {"mes": mes, "indice": indice},
    )


def _indice_mes(mes: str) -> int:
    ano, numero = mes.split("-")
    return int(ano) * 12 + int(numero) - 1


def listar_ocorrencias(conn: sqlite3.Connection, mes: str) -> list[Linha]:
    return conn.execute(
        "SELECT o.id, o.mes_referencia, o.pago, o.valor_pago_centavos, o.data_pagamento, "
        "       f.id AS despesa_fixa_id, f.mes_inicio, f.total_parcelas, f.cartao_id, "
        "       f.descricao, f.valor_esperado_centavos, f.dia_vencimento, c.nome AS categoria_nome "
        "  FROM despesa_fixa_ocorrencia o "
        "  JOIN despesa_fixa f ON f.id = o.despesa_fixa_id "
        "  JOIN categoria c ON c.id = f.categoria_id "
        " WHERE o.mes_referencia = ?",
        (mes,),
    ).fetchall()


def obter_ocorrencia(conn: sqlite3.Connection, id_: int) -> Linha | None:
    return conn.execute(
        "SELECT o.*, f.valor_esperado_centavos, f.cartao_id FROM despesa_fixa_ocorrencia o "
        "JOIN despesa_fixa f ON f.id = o.despesa_fixa_id WHERE o.id = ?",
        (id_,),
    ).fetchone()


def obter_ocorrencia_do_mes(conn: sqlite3.Connection, despesa_fixa_id: int, mes: str) -> Linha | None:
    return conn.execute(
        "SELECT * FROM despesa_fixa_ocorrencia WHERE despesa_fixa_id = ? AND mes_referencia = ?",
        (despesa_fixa_id, mes),
    ).fetchone()


def marcar_pago(conn: sqlite3.Connection, id_: int, valor_pago_centavos: int, data_pagamento: str) -> None:
    conn.execute(
        "UPDATE despesa_fixa_ocorrencia SET pago = 1, valor_pago_centavos = ?, data_pagamento = ? WHERE id = ?",
        (valor_pago_centavos, data_pagamento, id_),
    )


def desmarcar_pago(conn: sqlite3.Connection, id_: int) -> None:
    conn.execute(
        "UPDATE despesa_fixa_ocorrencia SET pago = 0, valor_pago_centavos = NULL, data_pagamento = NULL WHERE id = ?",
        (id_,),
    )

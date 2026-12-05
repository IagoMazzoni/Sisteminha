-- Migração 001 — esquema original do Sisteminha (versão 1 do programa).
-- Idempotente de propósito: bancos criados antes de existir o controle de versão
-- (PRAGMA user_version = 0) já têm estas tabelas, e este script não altera nada neles.
--
-- Valores monetários são guardados em CENTAVOS (INTEGER) para evitar erros de ponto flutuante.
-- Datas são texto ISO (AAAA-MM-DD); meses são texto AAAA-MM.

CREATE TABLE IF NOT EXISTS categoria (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    nome TEXT NOT NULL UNIQUE COLLATE NOCASE
);

CREATE TABLE IF NOT EXISTS credencial (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    servico       TEXT NOT NULL,
    login         TEXT NOT NULL,
    senha         TEXT NOT NULL,
    observacoes   TEXT NOT NULL DEFAULT '',
    criado_em     TEXT NOT NULL DEFAULT (datetime('now')),
    atualizado_em TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Gasto avulso (colunas de parcela nulas) ou uma parcela de compra parcelada
-- (todas as parcelas da mesma compra compartilham grupo_parcela_id).
CREATE TABLE IF NOT EXISTS despesa (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    descricao        TEXT    NOT NULL,
    valor_centavos   INTEGER NOT NULL CHECK (valor_centavos > 0),
    data             TEXT    NOT NULL,
    categoria_id     INTEGER NOT NULL REFERENCES categoria(id),
    grupo_parcela_id INTEGER,
    numero_parcela   INTEGER,
    total_parcelas   INTEGER,
    CHECK (
        (grupo_parcela_id IS NULL AND numero_parcela IS NULL AND total_parcelas IS NULL)
        OR
        (grupo_parcela_id IS NOT NULL AND numero_parcela BETWEEN 1 AND total_parcelas)
    )
);
CREATE INDEX IF NOT EXISTS idx_despesa_data  ON despesa(data);
CREATE INDEX IF NOT EXISTS idx_despesa_grupo ON despesa(grupo_parcela_id);

-- Cadastro da conta recorrente ("o molde"): plano de saúde, IPTU, internet...
CREATE TABLE IF NOT EXISTS despesa_fixa (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    descricao               TEXT    NOT NULL,
    valor_esperado_centavos INTEGER NOT NULL CHECK (valor_esperado_centavos > 0),
    dia_vencimento          INTEGER NOT NULL CHECK (dia_vencimento BETWEEN 1 AND 31),
    categoria_id            INTEGER NOT NULL REFERENCES categoria(id),
    ativo                   INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    mes_inicio              TEXT    NOT NULL  -- primeiro mês (AAAA-MM) em que a conta existe
);

-- Instância mensal de uma conta fixa: é aqui que fica o "pago / não pago".
CREATE TABLE IF NOT EXISTS despesa_fixa_ocorrencia (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    despesa_fixa_id     INTEGER NOT NULL REFERENCES despesa_fixa(id) ON DELETE CASCADE,
    mes_referencia      TEXT    NOT NULL,
    valor_pago_centavos INTEGER,
    data_pagamento      TEXT,
    pago                INTEGER NOT NULL DEFAULT 0 CHECK (pago IN (0, 1)),
    UNIQUE (despesa_fixa_id, mes_referencia)
);
CREATE INDEX IF NOT EXISTS idx_ocorrencia_mes ON despesa_fixa_ocorrencia(mes_referencia);

-- Categorias iniciais: só quando a tabela está vazia (banco novo).
INSERT INTO categoria (nome)
SELECT nome FROM (
    SELECT 'Moradia' AS nome
    UNION ALL SELECT 'Saúde'
    UNION ALL SELECT 'Transporte'
    UNION ALL SELECT 'Alimentação'
    UNION ALL SELECT 'Lazer'
    UNION ALL SELECT 'Educação'
    UNION ALL SELECT 'Serviços'
    UNION ALL SELECT 'Outros'
)
WHERE (SELECT COUNT(*) FROM categoria) = 0;

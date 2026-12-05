-- Migração 002 — cartões de crédito e contas fixas com prazo.
--
-- 1) cartao / compra_cartao: novas tabelas (não tocam em dados existentes).
-- 2) despesa_fixa ganha:
--      total_parcelas  (NULL = sem fim; N = cobra por N meses a partir de mes_inicio, ex.: IPTU 2026 em 10x)
--      cartao_id       (preenchido nas contas criadas automaticamente por um cartão)
--    e o valor esperado passa a aceitar 0 quando a conta é de cartão (o valor vem da fatura).
--    Relaxar um CHECK no SQLite exige recriar a tabela (procedimento oficial de 12 passos):
--    cria a nova, copia TODAS as linhas mantendo os ids, apaga a antiga, renomeia.
--    O executor desliga as chaves estrangeiras durante a migração (para o DROP não apagar as
--    ocorrências em cascata) e confere `PRAGMA foreign_key_check` antes de confirmar.

CREATE TABLE cartao (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    nome           TEXT    NOT NULL UNIQUE COLLATE NOCASE,
    dia_fechamento INTEGER NOT NULL CHECK (dia_fechamento BETWEEN 1 AND 31),
    dia_vencimento INTEGER NOT NULL CHECK (dia_vencimento BETWEEN 1 AND 31)
);

-- Uma linha por COMPRA (não por parcela). As parcelas são calculadas a partir da data da compra
-- e do fechamento do cartão; ver sisteminha/financas/fatura.py.
CREATE TABLE compra_cartao (
    id                     INTEGER PRIMARY KEY AUTOINCREMENT,
    cartao_id              INTEGER NOT NULL REFERENCES cartao(id) ON DELETE CASCADE,
    descricao              TEXT    NOT NULL,
    valor_parcela_centavos INTEGER NOT NULL CHECK (valor_parcela_centavos > 0),
    total_parcelas         INTEGER NOT NULL CHECK (total_parcelas BETWEEN 1 AND 120),
    data_compra            TEXT    NOT NULL
);
CREATE INDEX idx_compra_cartao ON compra_cartao(cartao_id);

CREATE TABLE despesa_fixa_nova (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    descricao               TEXT    NOT NULL,
    valor_esperado_centavos INTEGER NOT NULL CHECK (valor_esperado_centavos >= 0),
    dia_vencimento          INTEGER NOT NULL CHECK (dia_vencimento BETWEEN 1 AND 31),
    categoria_id            INTEGER NOT NULL REFERENCES categoria(id),
    ativo                   INTEGER NOT NULL DEFAULT 1 CHECK (ativo IN (0, 1)),
    mes_inicio              TEXT    NOT NULL,
    total_parcelas          INTEGER CHECK (total_parcelas IS NULL OR total_parcelas BETWEEN 1 AND 120),
    cartao_id               INTEGER REFERENCES cartao(id) ON DELETE CASCADE,
    CHECK (cartao_id IS NOT NULL OR valor_esperado_centavos > 0)
);

INSERT INTO despesa_fixa_nova
        (id, descricao, valor_esperado_centavos, dia_vencimento, categoria_id, ativo, mes_inicio)
SELECT   id, descricao, valor_esperado_centavos, dia_vencimento, categoria_id, ativo, mes_inicio
  FROM despesa_fixa;

DROP TABLE despesa_fixa;
ALTER TABLE despesa_fixa_nova RENAME TO despesa_fixa;

-- No máximo uma conta fixa por cartão.
CREATE UNIQUE INDEX ux_despesa_fixa_cartao ON despesa_fixa(cartao_id) WHERE cartao_id IS NOT NULL;

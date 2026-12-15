-- Modelo do banco: postos (dimensão), coletas (fato) e registro de execuções do pipeline.

CREATE TABLE IF NOT EXISTS postos (
    cnpj          TEXT PRIMARY KEY,
    revenda       TEXT NOT NULL,
    bandeira      TEXT NOT NULL,
    regiao        TEXT,
    uf            TEXT NOT NULL,
    municipio     TEXT NOT NULL,
    bairro        TEXT,
    cep           TEXT,
    atualizado_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS coletas (
    cnpj         TEXT NOT NULL REFERENCES postos (cnpj),
    produto      TEXT NOT NULL,
    data_coleta  TEXT NOT NULL,          -- AAAA-MM-DD
    valor_venda  REAL NOT NULL CHECK (valor_venda > 0),
    unidade      TEXT,
    PRIMARY KEY (cnpj, produto, data_coleta)
) WITHOUT ROWID;

CREATE INDEX IF NOT EXISTS idx_coletas_produto_data ON coletas (produto, data_coleta);
CREATE INDEX IF NOT EXISTS idx_postos_uf_municipio ON postos (uf, municipio);

-- Agregado semanal por município: é o histórico permanente do projeto.
-- O detalhe por posto vem do arquivo das últimas 4 semanas; o agregado guarda as somas
-- (e não só a média) para que médias, desvios e extremos possam ser recalculados em qualquer nível.
CREATE TABLE IF NOT EXISTS agregado_semanal (
    produto         TEXT NOT NULL,
    semana          TEXT NOT NULL,       -- sábado que encerra a semana, AAAA-MM-DD
    uf              TEXT NOT NULL,
    municipio       TEXT NOT NULL,
    coletas         INTEGER NOT NULL,
    soma            REAL NOT NULL,
    soma_quadrados  REAL NOT NULL,
    minimo          REAL NOT NULL,
    maximo          REAL NOT NULL,
    PRIMARY KEY (produto, semana, uf, municipio)
) WITHOUT ROWID;

CREATE TABLE IF NOT EXISTS execucoes (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    iniciado_em   TEXT NOT NULL,
    finalizado_em TEXT,
    fontes        TEXT NOT NULL,
    linhas_lidas  INTEGER DEFAULT 0,
    aceitas       INTEGER DEFAULT 0,
    rejeitadas    INTEGER DEFAULT 0,
    duplicadas    INTEGER DEFAULT 0,
    inseridas     INTEGER DEFAULT 0,
    atualizadas   INTEGER DEFAULT 0,
    status        TEXT NOT NULL,         -- em_andamento | sucesso | falha
    detalhes      TEXT                   -- JSON com rejeições por motivo ou mensagem de erro
);

-- Semana da coleta, terminando no sábado (mesmo recorte da síntese semanal da ANP).
CREATE VIEW IF NOT EXISTS vw_coletas AS
SELECT c.cnpj, p.revenda, p.bandeira, p.regiao, p.uf, p.municipio, p.bairro,
       c.produto, c.data_coleta, date(c.data_coleta, 'weekday 6') AS semana, c.valor_venda
FROM coletas c
JOIN postos p ON p.cnpj = c.cnpj;

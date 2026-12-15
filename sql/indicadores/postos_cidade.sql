-- Postos mais baratos da cidade em destaque: último preço de cada posto nos 30 dias anteriores à coleta mais recente.
WITH referencia AS (
    SELECT MAX(data_coleta) AS ultima FROM vw_coletas WHERE uf = :uf AND municipio = :cidade
),
recentes AS (
    SELECT v.*,
           ROW_NUMBER() OVER (PARTITION BY v.cnpj, v.produto ORDER BY v.data_coleta DESC) AS ordem
    FROM vw_coletas v, referencia r
    WHERE v.uf = :uf AND v.municipio = :cidade
      AND v.data_coleta >= date(r.ultima, '-30 days')
),
ranqueados AS (
    SELECT produto, revenda, bandeira, bairro, valor_venda, data_coleta,
           ROW_NUMBER() OVER (PARTITION BY produto ORDER BY valor_venda, data_coleta DESC) AS posicao
    FROM recentes
    WHERE ordem = 1
)
SELECT produto, posicao, revenda, bandeira, bairro, valor_venda, data_coleta
FROM ranqueados
WHERE posicao <= :limite
ORDER BY produto, posicao;

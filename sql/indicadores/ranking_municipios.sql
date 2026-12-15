-- Municípios mais baratos e mais caros na semana mais recente de cada produto.
-- Só entram municípios com um mínimo de coletas, para a média não depender de um único posto.
WITH ultima_semana AS (
    SELECT produto, MAX(semana) AS semana
    FROM agregado_semanal
    GROUP BY produto
),
medias AS (
    SELECT a.produto, a.uf, a.municipio,
           a.soma / a.coletas AS preco_medio,
           a.coletas
    FROM agregado_semanal a
    JOIN ultima_semana u ON u.produto = a.produto AND u.semana = a.semana
    WHERE a.coletas >= :min_coletas
),
ranqueados AS (
    SELECT *,
           RANK() OVER (PARTITION BY produto ORDER BY preco_medio ASC)  AS posicao_barato,
           RANK() OVER (PARTITION BY produto ORDER BY preco_medio DESC) AS posicao_caro
    FROM medias
)
SELECT produto, uf, municipio, ROUND(preco_medio, 3) AS preco_medio, coletas, 'barato' AS grupo,
       posicao_barato AS posicao
FROM ranqueados WHERE posicao_barato <= :limite
UNION ALL
SELECT produto, uf, municipio, ROUND(preco_medio, 3), coletas, 'caro', posicao_caro
FROM ranqueados WHERE posicao_caro <= :limite
ORDER BY produto, grupo, posicao;

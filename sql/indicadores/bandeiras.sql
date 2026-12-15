-- Preço médio por bandeira nas últimas 4 semanas, comparado à média nacional do produto.
WITH semanas AS (
    SELECT DISTINCT semana FROM vw_coletas ORDER BY semana DESC LIMIT 4
),
base AS (
    SELECT produto, bandeira, valor_venda
    FROM vw_coletas
    WHERE semana IN (SELECT semana FROM semanas)
),
por_bandeira AS (
    SELECT produto, bandeira, AVG(valor_venda) AS preco_medio, COUNT(*) AS coletas
    FROM base
    GROUP BY produto, bandeira
    HAVING COUNT(*) >= :min_coletas
),
nacional AS (
    SELECT produto, AVG(valor_venda) AS media FROM base GROUP BY produto
)
SELECT b.produto, b.bandeira, ROUND(b.preco_medio, 3) AS preco_medio, b.coletas,
       ROUND(100.0 * (b.preco_medio - n.media) / n.media, 2) AS diferenca_pct
FROM por_bandeira b
JOIN nacional n ON n.produto = b.produto
ORDER BY b.produto, b.preco_medio;

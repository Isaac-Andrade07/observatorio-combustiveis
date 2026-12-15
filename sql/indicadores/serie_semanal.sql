-- Preço médio semanal por produto, no Brasil e em cada UF, com a variação sobre a semana anterior.
-- Usa o agregado permanente, então a série cresce a cada execução do pipeline.
WITH por_uf AS (
    SELECT produto, uf AS escopo, semana,
           SUM(soma) / SUM(coletas) AS preco_medio,
           SUM(coletas)             AS coletas
    FROM agregado_semanal
    GROUP BY produto, uf, semana
),
brasil AS (
    SELECT produto, 'BR' AS escopo, semana,
           SUM(soma) / SUM(coletas) AS preco_medio,
           SUM(coletas)             AS coletas
    FROM agregado_semanal
    GROUP BY produto, semana
),
todas AS (
    SELECT * FROM por_uf
    UNION ALL
    SELECT * FROM brasil
)
SELECT produto, escopo, semana,
       ROUND(preco_medio, 3) AS preco_medio,
       coletas,
       ROUND(100.0 * (preco_medio - LAG(preco_medio) OVER janela)
             / LAG(preco_medio) OVER janela, 2) AS variacao_pct
FROM todas
WINDOW janela AS (PARTITION BY produto, escopo ORDER BY semana)
ORDER BY produto, escopo, semana;

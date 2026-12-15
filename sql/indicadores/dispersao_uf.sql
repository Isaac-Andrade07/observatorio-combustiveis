-- Dispersão de preços por UF na semana mais recente: menor, maior, amplitude e coeficiente de variação.
-- O desvio padrão sai das somas guardadas no agregado: variância = E[x²] - (E[x])².
WITH ultima_semana AS (
    SELECT produto, MAX(semana) AS semana FROM agregado_semanal GROUP BY produto
),
estatisticas AS (
    SELECT a.produto, a.uf,
           SUM(a.coletas)                      AS coletas,
           MIN(a.minimo)                       AS minimo,
           MAX(a.maximo)                       AS maximo,
           SUM(a.soma) / SUM(a.coletas)        AS media,
           SUM(a.soma_quadrados) / SUM(a.coletas) AS media_quadrados
    FROM agregado_semanal a
    JOIN ultima_semana u ON u.produto = a.produto AND u.semana = a.semana
    GROUP BY a.produto, a.uf
)
SELECT produto, uf, coletas,
       ROUND(minimo, 3)          AS minimo,
       ROUND(maximo, 3)          AS maximo,
       ROUND(media, 3)           AS media,
       ROUND(maximo - minimo, 3) AS amplitude,
       ROUND(100.0 * sqrt(MAX(media_quadrados - media * media, 0)) / media, 2) AS coef_variacao_pct
FROM estatisticas
ORDER BY produto, media;

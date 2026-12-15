-- Relação etanol/gasolina por UF nas últimas 4 semanas com dados.
-- Abaixo de 0,70 o etanol tende a compensar, considerando o menor rendimento por litro.
WITH semanas AS (
    SELECT DISTINCT semana FROM agregado_semanal ORDER BY semana DESC LIMIT 4
),
medias AS (
    SELECT uf,
           SUM(CASE WHEN produto = 'ETANOL'   THEN soma END) / SUM(CASE WHEN produto = 'ETANOL'   THEN coletas END) AS etanol,
           SUM(CASE WHEN produto = 'GASOLINA' THEN soma END) / SUM(CASE WHEN produto = 'GASOLINA' THEN coletas END) AS gasolina
    FROM agregado_semanal
    WHERE semana IN (SELECT semana FROM semanas)
    GROUP BY uf
)
SELECT uf,
       ROUND(etanol, 3)            AS etanol,
       ROUND(gasolina, 3)          AS gasolina,
       ROUND(etanol / gasolina, 3) AS relacao,
       CASE WHEN etanol / gasolina <= :paridade THEN 'ETANOL' ELSE 'GASOLINA' END AS compensa
FROM medias
WHERE etanol IS NOT NULL AND gasolina IS NOT NULL
ORDER BY relacao;

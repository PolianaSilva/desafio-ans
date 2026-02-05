USE ans_desafio;

-- Query 1:
-- Top 5 operadoras com maior crescimento percentual entre o primeiro e último trimestre disponível.
-- Tratamento: usa o primeiro e o último período disponível por operadora (mesmo se não tiver todos os trimestres).
WITH periodos AS (
  SELECT
    cnpj,
    ano,
    trimestre,
    valor_despesas,
    (ano * 10 + trimestre) AS periodo_ord
  FROM despesas_consolidadas
),
bounds AS (
  SELECT cnpj, MIN(periodo_ord) AS p_ini, MAX(periodo_ord) AS p_fim
  FROM periodos
  GROUP BY cnpj
),
vals AS (
  SELECT
    b.cnpj,
    p1.valor_despesas AS valor_inicial,
    p2.valor_despesas AS valor_final
  FROM bounds b
  JOIN periodos p1 ON p1.cnpj = b.cnpj AND p1.periodo_ord = b.p_ini
  JOIN periodos p2 ON p2.cnpj = b.cnpj AND p2.periodo_ord = b.p_fim
)
SELECT
  COALESCE(o.razao_social, v.cnpj) AS operadora,
  o.uf,
  v.valor_inicial,
  v.valor_final,
  ROUND(((v.valor_final - v.valor_inicial) / v.valor_inicial) * 100, 2) AS crescimento_percentual
FROM vals v
LEFT JOIN operadoras o ON o.cnpj = v.cnpj
WHERE v.valor_inicial > 0
ORDER BY crescimento_percentual DESC
LIMIT 5;


-- Query 2:
-- Distribuição de despesas por UF (Top 5 UFs) + média de despesas por operadora dentro da UF.
WITH base AS (
  SELECT o.uf, d.cnpj, d.valor_despesas
  FROM despesas_consolidadas d
  JOIN operadoras o ON o.cnpj = d.cnpj
  WHERE o.uf IS NOT NULL AND o.uf <> ''
),
totais_uf AS (
  SELECT uf, SUM(valor_despesas) AS total_uf
  FROM base
  GROUP BY uf
),
total_por_operadora_uf AS (
  SELECT uf, cnpj, SUM(valor_despesas) AS total_operadora_uf
  FROM base
  GROUP BY uf, cnpj
),
media_uf AS (
  SELECT uf, AVG(total_operadora_uf) AS media_por_operadora_na_uf
  FROM total_por_operadora_uf
  GROUP BY uf
)
SELECT
  t.uf,
  t.total_uf,
  m.media_por_operadora_na_uf
FROM totais_uf t
JOIN media_uf m ON m.uf = t.uf
ORDER BY t.total_uf DESC
LIMIT 5;


-- Query 3:
-- Quantas operadoras ficaram acima da média geral em pelo menos 2 dos 3 trimestres analisados?
WITH media_periodo AS (
  SELECT ano, trimestre, AVG(valor_despesas) AS media_geral
  FROM despesas_consolidadas
  GROUP BY ano, trimestre
),
marcacao AS (
  SELECT
    d.cnpj,
    d.ano,
    d.trimestre,
    CASE WHEN d.valor_despesas > mp.media_geral THEN 1 ELSE 0 END AS acima_media
  FROM despesas_consolidadas d
  JOIN media_periodo mp ON mp.ano = d.ano AND mp.trimestre = d.trimestre
),
contagem AS (
  SELECT cnpj, SUM(acima_media) AS trimestres_acima
  FROM marcacao
  GROUP BY cnpj
)
SELECT COUNT(*) AS qtd_operadoras
FROM contagem
WHERE trimestres_acima >= 2;
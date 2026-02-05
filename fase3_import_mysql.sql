USE ans_desafio;

SET GLOBAL local_infile = 1;

-- Limpa staging
TRUNCATE TABLE stg_operadoras;
TRUNCATE TABLE stg_agregadas;

-- =========================
-- 1) IMPORT CADOP (Relatorio_cadop.csv)
-- =========================
LOAD DATA INFILE 'C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/Relatorio_cadop.csv'
INTO TABLE stg_operadoras
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ';'
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 LINES
(cnpj_raw, registro_ans_raw, razao_social_raw, modalidade_raw, uf_raw);

-- Insere/atualiza operadoras (cnpj limpo com 14 dígitos)
INSERT INTO operadoras (cnpj, registro_ans, razao_social, modalidade, uf)
SELECT
  cnpj_limpo,
  NULLIF(TRIM(registro_ans_raw), ''),
  NULLIF(TRIM(razao_social_raw), ''),
  NULLIF(TRIM(modalidade_raw), ''),
  NULLIF(UPPER(TRIM(uf_raw)), '')
FROM (
  SELECT
    REGEXP_REPLACE(cnpj_raw, '[^0-9]', '') AS cnpj_limpo,
    registro_ans_raw, razao_social_raw, modalidade_raw, uf_raw
  FROM stg_operadoras
) x
WHERE CHAR_LENGTH(cnpj_limpo) = 14
ON DUPLICATE KEY UPDATE
  registro_ans = VALUES(registro_ans),
  razao_social = COALESCE(VALUES(razao_social), operadoras.razao_social),
  modalidade  = COALESCE(VALUES(modalidade), operadoras.modalidade),
  uf          = COALESCE(VALUES(uf), operadoras.uf);

-- Auditoria: CNPJ inválido
INSERT INTO import_erros (origem, linha_json, motivo)
SELECT
  'cadop',
  JSON_OBJECT('cnpj_raw', cnpj_raw, 'registro_ans_raw', registro_ans_raw,
              'razao_social_raw', razao_social_raw, 'modalidade_raw', modalidade_raw, 'uf_raw', uf_raw),
  'CNPJ inválido (não possui 14 dígitos após limpar)'
FROM stg_operadoras
WHERE CHAR_LENGTH(REGEXP_REPLACE(cnpj_raw, '[^0-9]', '')) <> 14;


-- =========================
-- 2) IMPORT CONSOLIDADO (consolidado_despesas.csv)
-- =========================
DROP TABLE IF EXISTS stg_consolidado;

CREATE TABLE stg_consolidado (
  cnpj_raw TEXT,
  razao_social_raw TEXT,
  trimestre_raw TEXT,
  ano_raw TEXT,
  valor_raw TEXT
);

LOAD DATA INFILE 'C:/ProgramData/MySQL/MySQL Server 8.0/Uploads/consolidado_despesas.csv'
INTO TABLE stg_consolidado
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ';'
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 LINES
(cnpj_raw, razao_social_raw, trimestre_raw, ano_raw, valor_raw);

-- Garante operadora mínima para manter FK (se consolidado tiver CNPJ que não está no CADOP)
INSERT INTO operadoras (cnpj)
SELECT DISTINCT REGEXP_REPLACE(cnpj_raw, '[^0-9]', '')
FROM stg_consolidado
WHERE CHAR_LENGTH(REGEXP_REPLACE(cnpj_raw, '[^0-9]', '')) = 14
ON DUPLICATE KEY UPDATE cnpj = cnpj;

-- Insere despesas válidas
INSERT INTO despesas_consolidadas (cnpj, razao_social, ano, trimestre, valor_despesas)
SELECT
  x.cnpj_limpo,
  x.razao_ok,
  x.ano_int,
  x.tri_int,
  x.valor_dec
FROM (
  SELECT
    REGEXP_REPLACE(cnpj_raw, '[^0-9]', '') AS cnpj_limpo,
    TRIM(razao_social_raw) AS razao_ok,
    CAST(NULLIF(TRIM(ano_raw), '') AS UNSIGNED) AS ano_int,
    CAST(NULLIF(REGEXP_SUBSTR(UPPER(TRIM(trimestre_raw)), '[1-4]'), '') AS UNSIGNED) AS tri_int,
    CASE
      WHEN TRIM(valor_raw) REGEXP '^[0-9.,-]+$'
      THEN CAST(REPLACE(REPLACE(TRIM(valor_raw), '.', ''), ',', '.') AS DECIMAL(30,2))
      ELSE NULL
    END AS valor_dec
  FROM stg_consolidado
) x
WHERE
  CHAR_LENGTH(x.cnpj_limpo) = 14
  AND x.razao_ok <> ''
  AND x.ano_int IS NOT NULL
  AND x.tri_int IN (1,2,3,4)
  AND x.valor_dec IS NOT NULL
ON DUPLICATE KEY UPDATE
  valor_despesas = VALUES(valor_despesas),
  razao_social   = VALUES(razao_social);

-- Auditoria: linhas inválidas no consolidado
INSERT INTO import_erros (origem, linha_json, motivo)
SELECT
  'consolidado',
  JSON_OBJECT('cnpj_raw', cnpj_raw, 'razao_social_raw', razao_social_raw,
              'trimestre_raw', trimestre_raw, 'ano_raw', ano_raw, 'valor_raw', valor_raw),
  'Linha inválida (CNPJ/razão/ano/trimestre/valor)'
FROM stg_consolidado
WHERE NOT (
  CHAR_LENGTH(REGEXP_REPLACE(cnpj_raw, '[^0-9]', '')) = 14
  AND TRIM(IFNULL(razao_social_raw,'')) <> ''
  AND TRIM(IFNULL(ano_raw,'')) REGEXP '^[0-9]{4}$'
  AND REGEXP_SUBSTR(UPPER(TRIM(IFNULL(trimestre_raw,''))), '[1-4]') IS NOT NULL
  AND CAST(NULLIF(REPLACE(REPLACE(TRIM(IFNULL(valor_raw,'')), '.', ''), ',', '.'), '') AS DECIMAL(18,2)) IS NOT NULL
  AND CAST(NULLIF(REPLACE(REPLACE(TRIM(IFNULL(valor_raw,'')), '.', ''), ',', '.'), '') AS DECIMAL(18,2)) > 0
);


-- =========================
-- 3) IMPORT AGREGADAS (despesas_agregadas.csv)
-- =========================
LOAD DATA LOCAL INFILE 'C:/Users/Samsung/Desktop/Nova pasta/DESAFIO/despesas_agregadas.csv'
INTO TABLE stg_agregadas
CHARACTER SET utf8mb4
FIELDS TERMINATED BY ';'
OPTIONALLY ENCLOSED BY '"'
LINES TERMINATED BY '\r\n'
IGNORE 1 LINES
(razao_social_raw, uf_raw, total_raw, media_raw, desvio_raw, qtde_periodos_raw);

INSERT INTO despesas_agregadas (
  razao_social, uf, total_despesas, media_despesas_por_trimestre, desvio_padrao_despesas, qtde_periodos
)
SELECT
  TRIM(razao_social_raw),
  UPPER(TRIM(uf_raw)),
  CAST(NULLIF(REPLACE(REPLACE(TRIM(total_raw), '.', ''), ',', '.'), '') AS DECIMAL(18,2)),
  CAST(NULLIF(REPLACE(REPLACE(TRIM(media_raw), '.', ''), ',', '.'), '') AS DECIMAL(18,2)),
  CAST(NULLIF(REPLACE(REPLACE(TRIM(desvio_raw), '.', ''), ',', '.'), '') AS DECIMAL(18,2)),
  CAST(NULLIF(TRIM(qtde_periodos_raw), '') AS UNSIGNED)
FROM stg_agregadas
WHERE
  TRIM(IFNULL(razao_social_raw,'')) <> ''
  AND TRIM(IFNULL(uf_raw,'')) <> ''
  AND CAST(NULLIF(TRIM(IFNULL(qtde_periodos_raw,'')), '') AS UNSIGNED) IS NOT NULL;

INSERT INTO import_erros (origem, linha_json, motivo)
SELECT
  'agregadas',
  JSON_OBJECT('razao_social_raw', razao_social_raw, 'uf_raw', uf_raw,
              'total_raw', total_raw, 'media_raw', media_raw, 'desvio_raw', desvio_raw,
              'qtde_periodos_raw', qtde_periodos_raw),
  'Linha inválida (razão/uf/qtde_periodos)'
FROM stg_agregadas
WHERE NOT (
  TRIM(IFNULL(razao_social_raw,'')) <> ''
  AND TRIM(IFNULL(uf_raw,'')) <> ''
  AND CAST(NULLIF(TRIM(IFNULL(qtde_periodos_raw,'')), '') AS UNSIGNED) IS NOT NULL
);
CREATE DATABASE IF NOT EXISTS ans_desafio
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_0900_ai_ci;

USE ans_desafio;

-- =========================
-- Opção B: modelagem normalizada (cadastro separado + despesas + agregadas)
-- =========================

CREATE TABLE IF NOT EXISTS operadoras (
  cnpj CHAR(14) NOT NULL,
  registro_ans VARCHAR(20) NULL,
  razao_social VARCHAR(255) NULL,
  modalidade VARCHAR(120) NULL,
  uf CHAR(2) NULL,
  PRIMARY KEY (cnpj),
  KEY idx_operadoras_uf (uf),
  KEY idx_operadoras_registro (registro_ans)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS despesas_consolidadas (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  cnpj CHAR(14) NOT NULL,
  razao_social VARCHAR(255) NOT NULL,
  ano SMALLINT NOT NULL,
  trimestre TINYINT NOT NULL,            -- 1..4
  valor_despesas DECIMAL(18,2) NOT NULL, -- dinheiro com precisão
  PRIMARY KEY (id),
  UNIQUE KEY uq_cnpj_periodo (cnpj, ano, trimestre),
  KEY idx_periodo (ano, trimestre),
  KEY idx_razao (razao_social),
  CONSTRAINT fk_despesas_operadora
    FOREIGN KEY (cnpj) REFERENCES operadoras(cnpj)
    ON UPDATE CASCADE
    ON DELETE RESTRICT
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS despesas_agregadas (
  id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  razao_social VARCHAR(255) NOT NULL,
  uf CHAR(2) NOT NULL,
  total_despesas DECIMAL(18,2) NOT NULL,
  media_despesas_por_trimestre DECIMAL(18,2) NOT NULL,
  desvio_padrao_despesas DECIMAL(18,2) NOT NULL,
  qtde_periodos INT NOT NULL,
  PRIMARY KEY (id),
  KEY idx_agg_uf (uf),
  KEY idx_agg_total (total_despesas),
  KEY idx_agg_razao_uf (razao_social, uf)
) ENGINE=InnoDB;

-- =========================
-- STAGING: entrada crua (tudo texto) para tratar inconsistências
-- =========================
CREATE TABLE IF NOT EXISTS stg_operadoras (
  cnpj_raw VARCHAR(50),
  registro_ans_raw VARCHAR(50),
  razao_social_raw VARCHAR(255),
  modalidade_raw VARCHAR(255),
  uf_raw VARCHAR(10)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stg_consolidado (
  cnpj_raw VARCHAR(50),
  razao_social_raw VARCHAR(255),
  trimestre_raw VARCHAR(50),
  ano_raw VARCHAR(50),
  valor_raw VARCHAR(80)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS stg_agregadas (
  razao_social_raw VARCHAR(255),
  uf_raw VARCHAR(10),
  total_raw VARCHAR(80),
  media_raw VARCHAR(80),
  desvio_raw VARCHAR(80),
  qtde_periodos_raw VARCHAR(50)
) ENGINE=InnoDB;

-- Auditoria das importações (linhas rejeitadas)
CREATE TABLE IF NOT EXISTS import_erros (
  origem VARCHAR(30) NOT NULL,
  linha_json JSON NULL,
  motivo VARCHAR(255) NOT NULL,
  criado_em TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
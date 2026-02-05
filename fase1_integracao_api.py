import os
import re
import zipfile
import unicodedata
from pathlib import Path

import pandas as pd

# ========= CONFIG =========
BASE_DIR = Path(__file__).resolve().parent


PASTA_EXTRAIDOS = BASE_DIR / "extraidos"


ARQUIVOS_TRIMESTRAIS = [
    BASE_DIR / "1T2025.csv",
    BASE_DIR / "2T2025.csv",
    BASE_DIR / "3T2025.csv",
]

ARQ_CADOP = BASE_DIR / "Relatorio_cadop.csv"

OUT_CSV = BASE_DIR / "consolidado_despesas.csv"
OUT_ZIP = BASE_DIR / "consolidado_despesas.zip"
OUT_SUSPEITOS = BASE_DIR / "suspeitos.csv"

print("📌 Pasta do projeto:", BASE_DIR)

# ========= NORMALIZAÇÃO =========
def normalizar(txt: str) -> str:
    txt = str(txt).lower().strip()
    txt = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode("ascii")
    txt = re.sub(r"\s+", " ", txt)
    return txt

def norm_col(c: str) -> str:
    return normalizar(c).replace(" ", "_").replace("-", "_")

# ========= ESCOLHA DE COLUNAS (COM PRIORIDADE) =========
def achar_coluna_prioritaria(cols_norm: dict[str, str], candidatos_em_ordem: list[str]) -> str | None:
    """
    Prioriza o candidato (ex: 'descricao') antes de 'conta'.
    Ou seja: primeiro tenta achar colunas que contenham 'descricao', depois 'historico', etc.
    """
    for cand in candidatos_em_ordem:
        for col, ncol in cols_norm.items():
            if cand in ncol:
                return col
    return None

def parse_valor_brl(x):
    if x is None:
        return pd.NA
    s = str(x).strip()
    if s == "" or s.lower() == "nan":
        return pd.NA

    s = re.sub(r"\s+", "", s)

    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s and "." not in s:
        s = s.replace(",", ".")

    s = re.sub(r"[^0-9\.\-]", "", s)
    try:
        return float(s)
    except:
        return pd.NA

# ========= FILTRO EVENTOS/SINISTROS =========
PALAVRAS = [
    # termos gerais
    "sinistros",
    "sinistro",
    "eventos",
    "evento",
    "eventos/sinistros",
    "eventos / sinistros",
    "indeniz",
    "reembolso",
    "cobertura assistencial",
    "assistencia",
    "medico",
    "hospitalar",
    "peona",
    "provisao de eventos",
    "provisao de sinistros",
]
PADRAO = "|".join(map(re.escape, PALAVRAS))

def filtrar_eventos(df: pd.DataFrame, col_desc: str) -> pd.DataFrame:
    desc_norm = df[col_desc].map(normalizar)
    return df[desc_norm.str.contains(PADRAO, na=False, regex=True)].copy()

# ========= CARREGAR CADOP =========
def carregar_cadop(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, sep=";", encoding="latin1", dtype=str)
    df.columns = [str(c).strip() for c in df.columns]
    cols_norm = {c: norm_col(c) for c in df.columns}

    col_reg = achar_coluna_prioritaria(cols_norm, ["reg_ans", "registro_operadora", "registro_ans", "ans"])
    col_cnpj = achar_coluna_prioritaria(cols_norm, ["cnpj"])
    col_rs = achar_coluna_prioritaria(cols_norm, ["razao_social", "razao", "nome_empresarial", "nome_da_operadora"])

    if not col_reg or not col_cnpj or not col_rs:
        raise KeyError(
            f"Não consegui identificar colunas no CADOP.\n"
            f"REG={col_reg}, CNPJ={col_cnpj}, RAZAO={col_rs}\n"
            f"Colunas: {df.columns.tolist()}"
        )

    df = df.rename(columns={col_reg: "REG_ANS", col_cnpj: "CNPJ", col_rs: "RAZAO_SOCIAL"})
    df["REG_ANS"] = df["REG_ANS"].astype(str).str.strip()
    df["CNPJ"] = df["CNPJ"].astype(str).str.strip()
    df["RAZAO_SOCIAL"] = df["RAZAO_SOCIAL"].astype(str).str.strip()

    return df[["REG_ANS", "CNPJ", "RAZAO_SOCIAL"]].copy()

# ========= ANO/TRIMESTRE =========
def extrair_ano_tri(nome: str):
    s = str(nome).replace(" ", "")
    m = re.search(r"([1-4])T(\d{4})", s, flags=re.I)
    if m:
        tri = int(m.group(1))
        ano = int(m.group(2))
        return ano, tri
    return None, None

# ========= LEITURA DOS TRIMESTRES =========
def ler_trimestre(path_csv: Path) -> pd.DataFrame:
    df = pd.read_csv(path_csv, sep=";", encoding="latin1", dtype=str)
    df.columns = [c.strip() for c in df.columns]
    cols_norm = {c: norm_col(c) for c in df.columns}

    # prioridade correta: DESCRICAO primeiro!
    col_desc = achar_coluna_prioritaria(cols_norm, ["descricao", "historico", "ds_conta"])
    col_reg = achar_coluna_prioritaria(cols_norm, ["reg_ans", "registro_ans", "registro_operadora", "ans"])
    col_val = achar_coluna_prioritaria(cols_norm, ["vl_saldo_final", "valor", "vl", "saldo"])

    if not col_desc or not col_reg or not col_val:
        raise KeyError(
            f"Colunas insuficientes em {path_csv.name}.\n"
            f"DESC={col_desc}, REG={col_reg}, VAL={col_val}\n"
            f"Colunas: {df.columns.tolist()}"
        )

    df_fil = filtrar_eventos(df, col_desc)
    df_fil["REG_ANS"] = df_fil[col_reg].astype(str).str.strip()
    df_fil["ValorDespesas"] = df_fil[col_val].map(parse_valor_brl)

    # Ano/Trimestre pelo nome do arquivo (1T2025, 2T2025, 3T2025)
    ano, tri = extrair_ano_tri(path_csv.stem)
    df_fil["Ano"] = ano
    df_fil["Trimestre"] = tri

    return df_fil[["REG_ANS", "Ano", "Trimestre", "ValorDespesas"]].copy()

# ========= MAIN =========
def main():
    df_cadop = carregar_cadop(ARQ_CADOP)

    suspeitos = []
    partes = []

    arquivos = [p for p in ARQUIVOS_TRIMESTRAIS if p.exists()]

    if not arquivos:
        arquivos = list(PASTA_EXTRAIDOS.glob("**/*.csv"))
        print("📌 Lendo arquivos em extraidos:", len(arquivos))
    else:
        print("📌 Lendo arquivos trimestrais:", [a.name for a in arquivos])

    for arq in arquivos:
        print("➡️ Processando:", arq.name)
        df_tri = ler_trimestre(arq)

        # valores inválidos/<=0
        inv = df_tri[df_tri["ValorDespesas"].isna() | (df_tri["ValorDespesas"] <= 0)]
        if not inv.empty:
            suspeitos.append({
                "Arquivo": arq.name,
                "Tipo": "VALOR_ZERO_NEGATIVO_OU_INVALIDO",
                "Detalhe": f"Exemplo REG_ANS={inv.iloc[0]['REG_ANS']} valor={inv.iloc[0]['ValorDespesas']}"
            })

        partes.append(df_tri)

    if not partes:
        raise RuntimeError("Não encontrei nenhum arquivo trimestral para processar.")

    base = pd.concat(partes, ignore_index=True)

    # merge com cadop para pegar CNPJ e RazaoSocial
    base = base.merge(df_cadop, on="REG_ANS", how="left")

    sem_cnpj = base[base["CNPJ"].isna() | (base["CNPJ"].astype(str).str.strip() == "")]
    if not sem_cnpj.empty:
        suspeitos.append({
            "Arquivo": "-",
            "Tipo": "REG_ANS_SEM_CNPJ_NO_CADOP",
            "Detalhe": f"Exemplo REG_ANS={sem_cnpj.iloc[0]['REG_ANS']}"
        })

    # CNPJ duplicado com razão social diferente
    rs_count = base.dropna(subset=["CNPJ", "RAZAO_SOCIAL"]).groupby("CNPJ")["RAZAO_SOCIAL"].nunique()
    conflitos = rs_count[rs_count > 1]
    for cnpj in conflitos.index[:5000]:
        suspeitos.append({
            "Arquivo": "-",
            "Tipo": "CNPJ_COM_RAZAO_SOCIAL_DIFERENTE",
            "Detalhe": f"CNPJ={cnpj}"
        })

    # decisão: manter só valores positivos no consolidado final
    base_ok = base[base["ValorDespesas"].notna() & (base["ValorDespesas"] > 0)].copy()

    saida = (base_ok
             .groupby(["CNPJ", "RAZAO_SOCIAL", "Trimestre", "Ano"], as_index=False)["ValorDespesas"]
             .sum())

    saida.columns = ["CNPJ", "RazaoSocial", "Trimestre", "Ano", "ValorDespesas"]

    saida.to_csv(OUT_CSV, index=False, sep=";", encoding="utf-8-sig")
    print(f"✅ {OUT_CSV.name} gerado! Linhas: {len(saida)}")

    if suspeitos:
        pd.DataFrame(suspeitos).to_csv(OUT_SUSPEITOS, index=False, sep=";", encoding="utf-8-sig")
        print(f"⚠️ {OUT_SUSPEITOS.name} gerado com {len(suspeitos)} apontamentos.")

    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as z:
        z.write(OUT_CSV, arcname=OUT_CSV.name)

    print(f"✅ {OUT_ZIP.name} gerado!")

if __name__ == "__main__":
    main()
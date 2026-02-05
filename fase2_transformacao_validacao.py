"""
FASE 2 - Transformação e Validação de Dados (ANS)

Entrada:
- consolidado_despesas.csv  (gerado na fase 1.3)

Saídas:
- consolidado_enriquecido.csv
- despesas_agregadas.csv
- auditoria_invalidos.csv
- auditoria_sem_match.csv
- auditoria_cadastro_duplicado.csv
- Teste_Poliana_Lopes_da_Silva.zip  (ajuste seu nome, se quiser)

Requisitos:
- pip install pandas requests
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path

import pandas as pd
import requests


# =========================
# CONFIG
# =========================
INPUT_CONSOLIDADO = Path("consolidado_despesas.csv")

CADOP_URL = (
    "https://dadosabertos.ans.gov.br/FTP/PDA/operadoras_de_plano_de_saude_ativas/Relatorio_cadop.csv"
)

OUT_ENRIQUECIDO = Path("consolidado_enriquecido.csv")
OUT_AGREGADO = Path("despesas_agregadas.csv")

OUT_AUDITORIA_INVALIDOS = Path("auditoria_invalidos.csv")
OUT_AUDITORIA_SEM_MATCH = Path("auditoria_sem_match.csv")
OUT_AUDITORIA_CAD_DUP = Path("auditoria_cadastro_duplicado.csv")

ZIP_NAME = Path("Teste_Poliana_Lopes_da_Silva.zip")  # <- troque se quiser


# =========================
# UTIL: CNPJ
# =========================
def somente_digitos(s: str) -> str:
    return re.sub(r"\D", "", str(s) if s is not None else "")


def cnpj_valido(cnpj: str) -> bool:
    """
    Valida CNPJ (14 dígitos) pelos dígitos verificadores.
    Regras:
    - precisa ter 14 dígitos
    - não pode ser sequência repetida (ex: 000.., 111..)
    """
    cnpj = somente_digitos(cnpj)

    if len(cnpj) != 14:
        return False
    if cnpj == cnpj[0] * 14:
        return False

    def calc_dv(base: str) -> str:
        pesos = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]  # para 1º DV
        if len(base) == 13:
            pesos = [6] + pesos  # para 2º DV

        soma = 0
        for dig, peso in zip(base, pesos):
            soma += int(dig) * peso

        resto = soma % 11
        return "0" if resto < 2 else str(11 - resto)

    base12 = cnpj[:12]
    dv1 = calc_dv(base12)
    base13 = base12 + dv1
    dv2 = calc_dv(base13)

    return cnpj == base12 + dv1 + dv2


# =========================
# UTIL: números
# =========================
def parse_numero(x) -> float | None:
    """
    Converte valores que podem vir como:
    - "1234.56"
    - "1.234,56"
    - "1234,56"
    Retorna float ou None.
    """
    if x is None or (isinstance(x, float) and pd.isna(x)):
        return None

    s = str(x).strip()
    if s == "":
        return None

    # Remove espaços
    s = s.replace(" ", "")

    # Caso típico BR: 1.234,56 -> remove milhar e troca vírgula por ponto
    if "," in s:
        s = s.replace(".", "")
        s = s.replace(",", ".")

    try:
        return float(s)
    except ValueError:
        return None


# =========================
# LEITURA: CSV consolidado
# =========================
def ler_consolidado(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Não encontrei {path.resolve()}")

    df = pd.read_csv(path, sep=";", encoding="utf-8-sig", dtype=str)


    if "Ano" not in df.columns:
        df["Ano"] = ""

    obrig = {"CNPJ", "RazaoSocial", "Trimestre", "Ano", "ValorDespesas"}
    faltando = obrig - set(df.columns)
    if faltando:
        raise ValueError(f"Colunas faltando no consolidado: {sorted(faltando)}")

    return df


# =========================
# DOWNLOAD/LEITURA: CADOP
# =========================
def baixar_cadop_csv(url: str) -> bytes:
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    return r.content


def ler_cadop(conteudo: bytes) -> pd.DataFrame:
  
    for enc in ("utf-8-sig", "latin-1"):
        try:
            df = pd.read_csv(
                pd.io.common.BytesIO(conteudo),
                sep=";",
                dtype=str,
                encoding=enc,
                engine="python",
            )
            return df
        except UnicodeDecodeError:
            continue

    raise UnicodeDecodeError("Não consegui decodificar o CADOP (utf-8/latin-1).")


def normalizar_colunas_cadop(df: pd.DataFrame) -> pd.DataFrame:
    """
    Precisamos extrair:
    - RegistroANS
    - Modalidade
    - UF
    - CNPJ (chave)

    Como nomes de colunas podem variar 
    """
    cols = {c: c.strip() for c in df.columns}
    df = df.rename(columns=cols)

    # Tentativas comuns
    possiveis_cnpj = ["CNPJ", "Cnpj", "cnpj"]
    possiveis_reg = ["Registro_ANS", "Registro ANS", "REGISTRO_ANS", "REG_ANS", "RegistroANS"]
    possiveis_mod = ["Modalidade", "MODALIDADE"]
    possiveis_uf = ["UF", "Uf", "uf"]

    def achar_col(lista):
        for c in lista:
            if c in df.columns:
                return c
        return None

    cnpj_col = achar_col(possiveis_cnpj)
    reg_col = achar_col(possiveis_reg)
    mod_col = achar_col(possiveis_mod)
    uf_col = achar_col(possiveis_uf)

   
    if cnpj_col is None:
        for c in df.columns:
            if "cnpj" in c.lower():
                cnpj_col = c
                break
    if reg_col is None:
        for c in df.columns:
            if "registro" in c.lower() and "ans" in c.lower():
                reg_col = c
                break
    if mod_col is None:
        for c in df.columns:
            if "modal" in c.lower():
                mod_col = c
                break
    if uf_col is None:
        for c in df.columns:
            if c.strip().lower() == "uf":
                uf_col = c
                break

    if not all([cnpj_col, reg_col, mod_col, uf_col]):
        raise ValueError(
            "Não consegui identificar colunas essenciais no CADOP. "
            f"Encontrei: cnpj={cnpj_col}, registro={reg_col}, modalidade={mod_col}, uf={uf_col}. "
            f"Colunas disponíveis: {list(df.columns)}"
        )

    df_out = df[[cnpj_col, reg_col, mod_col, uf_col]].copy()
    df_out.columns = ["CNPJ", "RegistroANS", "Modalidade", "UF"]
    return df_out


# =========================
# FASE 2.1 - VALIDAÇÕES
# =========================
def aplicar_validacoes(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
   
    df = df.copy()

    # Normalizações básicas
    df["CNPJ_LIMPO"] = df["CNPJ"].apply(somente_digitos)
    df["RazaoSocial"] = df["RazaoSocial"].astype(str).str.strip()

    df["ValorDespesas_num"] = df["ValorDespesas"].apply(parse_numero)

    # Regras
    df["cnpj_ok"] = df["CNPJ_LIMPO"].apply(cnpj_valido)
    df["razao_ok"] = df["RazaoSocial"].fillna("").str.strip().ne("")
    df["valor_ok"] = df["ValorDespesas_num"].notna() & (df["ValorDespesas_num"] > 0)

    # Marca motivo(s)
    motivos = []
    for i, row in df.iterrows():
        ms = []
        if not row["cnpj_ok"]:
            ms.append("CNPJ_INVALIDO")
        if not row["razao_ok"]:
            ms.append("RAZAO_VAZIA")
        if not row["valor_ok"]:
            ms.append("VALOR_NAO_POSITIVO")
        motivos.append("|".join(ms) if ms else "OK")
    df["status_validacao"] = motivos

    df_invalidos = df[df["status_validacao"] != "OK"].copy()
    df_validos = df[df["status_validacao"] == "OK"].copy()

    # Ajusta coluna final de valor
    df_validos["ValorDespesas"] = df_validos["ValorDespesas_num"].astype(float)

    # Limpa colunas auxiliares
    df_validos = df_validos.drop(columns=["ValorDespesas_num"])
    df_invalidos = df_invalidos.drop(columns=["ValorDespesas_num"])

    return df_validos, df_invalidos


# =========================
# FASE 2.2 - ENRIQUECIMENTO (JOIN)
# =========================
def resolver_duplicados_cadastro(df_cad: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    
    df_cad = df_cad.copy()

    df_cad["CNPJ_LIMPO"] = df_cad["CNPJ"].apply(somente_digitos)
    df_cad["RegistroANS_sort"] = pd.to_numeric(df_cad["RegistroANS"], errors="coerce")

    # acha duplicados
    dup_mask = df_cad.duplicated(subset=["CNPJ_LIMPO"], keep=False)
    df_dup = df_cad[dup_mask].copy()

    # resolve mantendo 1
    df_cad = df_cad.sort_values(by=["CNPJ_LIMPO", "RegistroANS_sort"], ascending=[True, True])
    df_cad_1 = df_cad.drop_duplicates(subset=["CNPJ_LIMPO"], keep="first")

    df_cad_1 = df_cad_1.drop(columns=["RegistroANS_sort"])
    df_dup = df_dup.drop(columns=["RegistroANS_sort"])

    # remove a coluna CNPJ original da chave, vamos usar CNPJ_LIMPO
    df_cad_1 = df_cad_1.drop(columns=["CNPJ"]).rename(columns={"CNPJ_LIMPO": "CNPJ"})
    df_dup = df_dup.rename(columns={"CNPJ_LIMPO": "CNPJ_LIMPO"})

    return df_cad_1, df_dup


def enriquecer_com_cadastro(df_validos: pd.DataFrame, df_cad: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
   
    df = df_validos.copy()
    df["CNPJ_LIMPO"] = df["CNPJ_LIMPO"].astype(str)

    df_join = df.merge(
        df_cad,
        how="left",
        left_on="CNPJ_LIMPO",
        right_on="CNPJ",
        suffixes=("", "_cad"),
    )

   
    df_join = df_join.drop(columns=["CNPJ"])  # CNPJ da direita
    df_join = df_join.rename(columns={"RegistroANS": "RegistroANS", "Modalidade": "Modalidade", "UF": "UF"})

    sem_match = df_join[df_join["UF"].isna() | df_join["RegistroANS"].isna()].copy()
    sem_match["motivo"] = "SEM_MATCH_NO_CADASTRO"

    # Preenche campos sem match com string vazia (pra CSV ficar legível)
    for c in ["RegistroANS", "Modalidade", "UF"]:
        df_join[c] = df_join[c].fillna("")

    return df_join, sem_match


# =========================
# FASE 2.3 - AGREGAÇÃO
# =========================
def agregar(df_enriq: pd.DataFrame) -> pd.DataFrame:

    df = df_enriq.copy()

    # Se UF vazia, agrupamos como "SEM_UF" (pra não virar NaN)
    df["UF"] = df["UF"].replace("", "SEM_UF")

    # Soma por período
    por_periodo = (
        df.groupby(["RazaoSocial", "UF", "Ano", "Trimestre"], as_index=False)["ValorDespesas"]
        .sum()
        .rename(columns={"ValorDespesas": "DespesaPeriodo"})
    )

    # Agrega por operadora/UF
    agg = por_periodo.groupby(["RazaoSocial", "UF"], as_index=False).agg(
        TotalDespesas=("DespesaPeriodo", "sum"),
        MediaDespesasPorTrimestre=("DespesaPeriodo", "mean"),
        DesvioPadraoDespesas=("DespesaPeriodo", "std"),
        QtdePeriodos=("DespesaPeriodo", "count"),
    )

    # std vira NaN quando só tem 1 período; preencher com 0 facilita leitura
    agg["DesvioPadraoDespesas"] = agg["DesvioPadraoDespesas"].fillna(0.0)

    # Ordenação: do maior para o menor
    # Estratégia: sort_values interno do pandas (eficiente para volume moderado).
    agg = agg.sort_values(by="TotalDespesas", ascending=False, kind="mergesort")

    return agg


# =========================
# MAIN
# =========================
def main() -> None:
    # 1) Ler consolidado
    df = ler_consolidado(INPUT_CONSOLIDADO)

    # 2) Validar (gera auditoria)
    df_validos, df_invalidos = aplicar_validacoes(df)

    # Salva auditoria de inválidos (inclui motivo)
    if not df_invalidos.empty:
        df_invalidos.to_csv(OUT_AUDITORIA_INVALIDOS, index=False, sep=";", encoding="utf-8-sig")

    # 3) Baixar e ler cadastro (CADOP)
    cadop_bytes = baixar_cadop_csv(CADOP_URL)
    df_cad_raw = ler_cadop(cadop_bytes)
    df_cad_min = normalizar_colunas_cadop(df_cad_raw)

    # 4) Resolver duplicados no cadastro (auditoria)
    df_cad_ok, df_cad_dup = resolver_duplicados_cadastro(df_cad_min)
    if not df_cad_dup.empty:
        df_cad_dup.to_csv(OUT_AUDITORIA_CAD_DUP, index=False, sep=";", encoding="utf-8-sig")

    # 5) Enriquecer com LEFT JOIN
    df_enriq, df_sem_match = enriquecer_com_cadastro(df_validos, df_cad_ok)
    if not df_sem_match.empty:
        df_sem_match.to_csv(OUT_AUDITORIA_SEM_MATCH, index=False, sep=";", encoding="utf-8-sig")

    # 6) Salvar consolidado enriquecido
    # Colunas finais pedidas: + RegistroANS, Modalidade, UF
    # Mantemos também CNPJ_LIMPO e status_validacao porque ajudam na rastreabilidade (opcional).
    df_enriq.to_csv(OUT_ENRIQUECIDO, index=False, sep=";", encoding="utf-8-sig")

    # 7) Agregar e salvar despesas_agregadas.csv
    df_agg = agregar(df_enriq)
    df_agg.to_csv(OUT_AGREGADO, index=False, sep=";", encoding="utf-8-sig")

    # 8) Compactar em ZIP
    arquivos_para_zip = [
        OUT_AGREGADO,
        OUT_ENRIQUECIDO,
        OUT_AUDITORIA_INVALIDOS,
        OUT_AUDITORIA_SEM_MATCH,
        OUT_AUDITORIA_CAD_DUP,
    ]

    with zipfile.ZipFile(ZIP_NAME, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for f in arquivos_para_zip:
            if f.exists():
                z.write(f, arcname=f.name)

    print("✅ Fase 2 concluída!")
    print(f"- Gerado: {OUT_AGREGADO}")
    print(f"- ZIP: {ZIP_NAME}")


if __name__ == "__main__":
    main()
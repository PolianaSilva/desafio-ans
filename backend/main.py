from fastapi import FastAPI, Query
from sqlalchemy import text
from db import engine

app = FastAPI()


# ------------------------------
# ROTA 1 - LISTAR OPERADORAS
# ------------------------------
@app.get("/api/operadoras")
def listar_operadoras(page: int = 1, limit: int = 10):
    offset = (page - 1) * limit

    with engine.connect() as conn:
        total = conn.execute(text("SELECT COUNT(*) FROM operadoras")).scalar()

        rows = conn.execute(text(f"""
            SELECT cnpj, razao_social, uf
            FROM operadoras
            ORDER BY razao_social
            LIMIT {limit} OFFSET {offset}
        """)).fetchall()

    return {
        "data": [dict(r._mapping) for r in rows],
        "total": total,
        "page": page,
        "limit": limit
    }


# ------------------------------
# ROTA 2 - DETALHE OPERADORA
# ------------------------------
@app.get("/api/operadoras/{cnpj}")
def detalhe_operadora(cnpj: str):
    with engine.connect() as conn:
        row = conn.execute(text("""
            SELECT cnpj, razao_social, uf
            FROM operadoras
            WHERE cnpj = :cnpj
        """), {"cnpj": cnpj}).fetchone()

    return dict(row._mapping) if row else {"erro": "Operadora não encontrada"}


# ------------------------------
# ROTA 3 - DESPESAS DA OPERADORA
# ------------------------------
@app.get("/api/operadoras/{cnpj}/despesas")
def despesas_operadora(cnpj: str):
    with engine.connect() as conn:
        rows = conn.execute(text("""
            SELECT ano, trimestre, valor_despesas
            FROM despesas_consolidadas
            WHERE cnpj = :cnpj
            ORDER BY ano, trimestre
        """), {"cnpj": cnpj}).fetchall()

    return [dict(r._mapping) for r in rows]


# ------------------------------
# ROTA 4 - ESTATÍSTICAS
# ------------------------------
@app.get("/api/estatisticas")
def estatisticas():
    with engine.connect() as conn:
        total = conn.execute(text("""
            SELECT SUM(valor_despesas) FROM despesas_consolidadas
        """)).scalar()

        media = conn.execute(text("""
            SELECT AVG(valor_despesas) FROM despesas_consolidadas
        """)).scalar()

        top5 = conn.execute(text("""
            SELECT cnpj, SUM(valor_despesas) AS total
            FROM despesas_consolidadas
            GROUP BY cnpj
            ORDER BY total DESC
            LIMIT 5
        """)).fetchall()

        por_uf = conn.execute(text("""
            SELECT o.uf, SUM(d.valor_despesas) AS total
            FROM despesas_consolidadas d
            JOIN operadoras o ON o.cnpj = d.cnpj
            GROUP BY o.uf
        """)).fetchall()

    return {
        "total_despesas": float(total or 0),
        "media_despesas": float(media or 0),
        "top5_operadoras": [dict(r._mapping) for r in top5],
        "despesas_por_uf": [dict(r._mapping) for r in por_uf]
    }
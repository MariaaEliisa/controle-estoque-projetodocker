import os
from datetime import datetime
from typing import Optional

import psycopg2
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field


def _pg_conn():
    return psycopg2.connect(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        dbname=os.environ.get("POSTGRES_DB", "estoque"),
        user=os.environ.get("POSTGRES_USER", "estoque"),
        password=os.environ.get("POSTGRES_PASSWORD", "estoque"),
    )


def _init_db():
    with _pg_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS produtos (
                  id SERIAL PRIMARY KEY,
                  nome TEXT NOT NULL,
                  sku TEXT UNIQUE NOT NULL,
                  preco NUMERIC(12,2) NOT NULL DEFAULT 0,
                  ativo BOOLEAN NOT NULL DEFAULT TRUE,
                  criado_em TIMESTAMP NOT NULL DEFAULT NOW(),
                  atualizado_em TIMESTAMP NOT NULL DEFAULT NOW()
                );
                """
            )
            conn.commit()


app = FastAPI(title="API Produtos - Controle de Estoque")


class ProdutoIn(BaseModel):
    nome: str = Field(min_length=1, max_length=200)
    sku: str = Field(min_length=1, max_length=64)
    preco: float = Field(ge=0)
    ativo: bool = True


class ProdutoOut(BaseModel):
    id: int
    nome: str
    sku: str
    preco: float
    ativo: bool
    criado_em: datetime
    atualizado_em: datetime


class ProdutoUpdate(BaseModel):
    nome: Optional[str] = Field(default=None, min_length=1, max_length=200)
    sku: Optional[str] = Field(default=None, min_length=1, max_length=64)
    preco: Optional[float] = Field(default=None, ge=0)
    ativo: Optional[bool] = None


@app.on_event("startup")
def startup():
    _init_db()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/produtos", response_model=ProdutoOut, status_code=201)
def criar_produto(body: ProdutoIn):
    try:
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO produtos (nome, sku, preco, ativo)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id, nome, sku, preco, ativo, criado_em, atualizado_em;
                    """,
                    (body.nome, body.sku, body.preco, body.ativo),
                )
                row = cur.fetchone()
                conn.commit()
                return {
                    "id": row[0],
                    "nome": row[1],
                    "sku": row[2],
                    "preco": float(row[3]),
                    "ativo": row[4],
                    "criado_em": row[5],
                    "atualizado_em": row[6],
                }
    except psycopg2.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="SKU já existe")


@app.get("/produtos", response_model=list[ProdutoOut])
def listar_produtos():
    with _pg_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nome, sku, preco, ativo, criado_em, atualizado_em
                FROM produtos
                ORDER BY id;
                """
            )
            rows = cur.fetchall()
            return [
                {
                    "id": r[0],
                    "nome": r[1],
                    "sku": r[2],
                    "preco": float(r[3]),
                    "ativo": r[4],
                    "criado_em": r[5],
                    "atualizado_em": r[6],
                }
                for r in rows
            ]


@app.get("/produtos/{produto_id}", response_model=ProdutoOut)
def obter_produto(produto_id: int):
    with _pg_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT id, nome, sku, preco, ativo, criado_em, atualizado_em
                FROM produtos
                WHERE id = %s;
                """,
                (produto_id,),
            )
            r = cur.fetchone()
            if not r:
                raise HTTPException(status_code=404, detail="Produto não encontrado")
            return {
                "id": r[0],
                "nome": r[1],
                "sku": r[2],
                "preco": float(r[3]),
                "ativo": r[4],
                "criado_em": r[5],
                "atualizado_em": r[6],
            }


@app.put("/produtos/{produto_id}", response_model=ProdutoOut)
def atualizar_produto(produto_id: int, body: ProdutoUpdate):
    patch = body.model_dump(exclude_unset=True)
    if not patch:
        return obter_produto(produto_id)

    fields = []
    values = []
    for k, v in patch.items():
        fields.append(f"{k} = %s")
        values.append(v)

    values.append(produto_id)

    try:
        with _pg_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    f"""
                    UPDATE produtos
                    SET {", ".join(fields)}, atualizado_em = NOW()
                    WHERE id = %s
                    RETURNING id, nome, sku, preco, ativo, criado_em, atualizado_em;
                    """,
                    tuple(values),
                )
                r = cur.fetchone()
                if not r:
                    raise HTTPException(status_code=404, detail="Produto não encontrado")
                conn.commit()
                return {
                    "id": r[0],
                    "nome": r[1],
                    "sku": r[2],
                    "preco": float(r[3]),
                    "ativo": r[4],
                    "criado_em": r[5],
                    "atualizado_em": r[6],
                }
    except psycopg2.errors.UniqueViolation:
        raise HTTPException(status_code=409, detail="SKU já existe")


@app.delete("/produtos/{produto_id}", status_code=204)
def remover_produto(produto_id: int):
    with _pg_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM produtos WHERE id = %s;", (produto_id,))
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Produto não encontrado")
            conn.commit()
    return None


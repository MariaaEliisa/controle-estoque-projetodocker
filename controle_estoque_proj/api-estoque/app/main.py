import os
from datetime import datetime, timezone
from typing import Optional

from bson import ObjectId
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from pymongo import MongoClient


def _mongo():
    url = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
    db_name = os.environ.get("MONGO_DB", "estoque")
    client = MongoClient(url)
    return client[db_name]


app = FastAPI(title="API Estoque - Controle de Estoque")


class MovimentacaoIn(BaseModel):
    produto_id: int = Field(ge=1)
    tipo: str = Field(pattern="^(entrada|saida)$")
    quantidade: int = Field(ge=1)


class MovimentacaoOut(BaseModel):
    id: str
    produto_id: int
    tipo: str
    quantidade: int
    criado_em: datetime


class MovimentacaoUpdate(BaseModel):
    produto_id: Optional[int] = Field(default=None, ge=1)
    tipo: Optional[str] = Field(default=None, pattern="^(entrada|saida)$")
    quantidade: Optional[int] = Field(default=None, ge=1)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/movimentacoes", response_model=MovimentacaoOut, status_code=201)
def criar_movimentacao(body: MovimentacaoIn):
    db = _mongo()
    doc = {
        "produto_id": body.produto_id,
        "tipo": body.tipo,
        "quantidade": body.quantidade,
        "criado_em": datetime.now(timezone.utc),
    }
    res = db.movimentacoes.insert_one(doc)
    doc["_id"] = res.inserted_id
    return {
        "id": str(doc["_id"]),
        "produto_id": doc["produto_id"],
        "tipo": doc["tipo"],
        "quantidade": doc["quantidade"],
        "criado_em": doc["criado_em"],
    }


@app.get("/movimentacoes", response_model=list[MovimentacaoOut])
def listar_movimentacoes(produto_id: Optional[int] = None):
    db = _mongo()
    q = {}
    if produto_id is not None:
        q["produto_id"] = produto_id
    docs = list(db.movimentacoes.find(q).sort("criado_em", 1))
    return [
        {
            "id": str(d["_id"]),
            "produto_id": d["produto_id"],
            "tipo": d["tipo"],
            "quantidade": d["quantidade"],
            "criado_em": d["criado_em"],
        }
        for d in docs
    ]


@app.get("/movimentacoes/{mov_id}", response_model=MovimentacaoOut)
def obter_movimentacao(mov_id: str):
    db = _mongo()
    try:
        oid = ObjectId(mov_id)
    except Exception:
        raise HTTPException(status_code=400, detail="ID inválido")
    d = db.movimentacoes.find_one({"_id": oid})
    if not d:
        raise HTTPException(status_code=404, detail="Movimentação não encontrada")
    return {
        "id": str(d["_id"]),
        "produto_id": d["produto_id"],
        "tipo": d["tipo"],
        "quantidade": d["quantidade"],
        "criado_em": d["criado_em"],
    }


@app.put("/movimentacoes/{mov_id}", response_model=MovimentacaoOut)
def atualizar_movimentacao(mov_id: str, body: MovimentacaoUpdate):
    patch = body.model_dump(exclude_unset=True)
    if not patch:
        return obter_movimentacao(mov_id)

    db = _mongo()
    try:
        oid = ObjectId(mov_id)
    except Exception:
        raise HTTPException(status_code=400, detail="ID inválido")

    res = db.movimentacoes.update_one({"_id": oid}, {"$set": patch})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Movimentação não encontrada")
    d = db.movimentacoes.find_one({"_id": oid})
    return {
        "id": str(d["_id"]),
        "produto_id": d["produto_id"],
        "tipo": d["tipo"],
        "quantidade": d["quantidade"],
        "criado_em": d["criado_em"],
    }


@app.delete("/movimentacoes/{mov_id}", status_code=204)
def remover_movimentacao(mov_id: str):
    db = _mongo()
    try:
        oid = ObjectId(mov_id)
    except Exception:
        raise HTTPException(status_code=400, detail="ID inválido")
    res = db.movimentacoes.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Movimentação não encontrada")
    return None


@app.get("/saldo/{produto_id}")
def saldo_por_produto(produto_id: int):
    db = _mongo()
    docs = db.movimentacoes.find({"produto_id": produto_id})
    saldo = 0
    for d in docs:
        if d["tipo"] == "entrada":
            saldo += int(d["quantidade"])
        else:
            saldo -= int(d["quantidade"])
    return {"produto_id": produto_id, "saldo": saldo}


@app.get("/saldos")
def saldos():
    db = _mongo()
    pipeline = [
        {
            "$project": {
                "produto_id": 1,
                "delta": {
                    "$cond": [
                        {"$eq": ["$tipo", "entrada"]},
                        "$quantidade",
                        {"$multiply": ["$quantidade", -1]},
                    ]
                },
            }
        },
        {"$group": {"_id": "$produto_id", "saldo": {"$sum": "$delta"}}},
        {"$sort": {"_id": 1}},
    ]
    out = list(db.movimentacoes.aggregate(pipeline))
    return [{"produto_id": x["_id"], "saldo": int(x["saldo"])} for x in out]


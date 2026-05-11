import os
from datetime import datetime, timezone
from typing import Optional

import httpx
from bson import ObjectId
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from pymongo import MongoClient


def _mongo():
    url = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
    db_name = os.environ.get("MONGO_DB", "estoque")
    client = MongoClient(url)
    return client[db_name]


PRODUTOS_API_URL = os.environ.get("PRODUTOS_API_URL", "http://localhost:8001").rstrip("/")
ESTOQUE_API_URL = os.environ.get("ESTOQUE_API_URL", "http://localhost:8002").rstrip("/")

app = FastAPI(title="API Relatórios - Controle de Estoque")


class AlertaIn(BaseModel):
    titulo: str = Field(min_length=1, max_length=120)
    mensagem: str = Field(min_length=1, max_length=500)
    nivel: str = Field(pattern="^(info|atencao|critico)$")


class AlertaOut(BaseModel):
    id: str
    titulo: str
    mensagem: str
    nivel: str
    criado_em: datetime


class AlertaUpdate(BaseModel):
    titulo: Optional[str] = Field(default=None, min_length=1, max_length=120)
    mensagem: Optional[str] = Field(default=None, min_length=1, max_length=500)
    nivel: Optional[str] = Field(default=None, pattern="^(info|atencao|critico)$")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/dashboard")
def dashboard():
    with httpx.Client(timeout=5.0) as client:
        produtos = client.get(f"{PRODUTOS_API_URL}/produtos").json()
        saldos = client.get(f"{ESTOQUE_API_URL}/saldos").json()

    saldo_por_id = {int(x["produto_id"]): int(x["saldo"]) for x in saldos}
    for p in produtos:
        p["saldo"] = saldo_por_id.get(int(p["id"]), 0)
        p["valor_em_estoque"] = round(float(p["preco"]) * int(p["saldo"]), 2)

    total_itens = sum(int(p["saldo"]) for p in produtos)
    total_valor = round(sum(float(p["valor_em_estoque"]) for p in produtos), 2)

    return {
        "total_itens": total_itens,
        "total_valor": total_valor,
        "produtos": produtos,
    }


@app.post("/alertas", response_model=AlertaOut, status_code=201)
def criar_alerta(body: AlertaIn):
    db = _mongo()
    doc = {
        "titulo": body.titulo,
        "mensagem": body.mensagem,
        "nivel": body.nivel,
        "criado_em": datetime.now(timezone.utc),
    }
    res = db.alertas.insert_one(doc)
    doc["_id"] = res.inserted_id
    return {
        "id": str(doc["_id"]),
        "titulo": doc["titulo"],
        "mensagem": doc["mensagem"],
        "nivel": doc["nivel"],
        "criado_em": doc["criado_em"],
    }


@app.get("/alertas", response_model=list[AlertaOut])
def listar_alertas(nivel: Optional[str] = None):
    db = _mongo()
    q = {}
    if nivel is not None:
        if nivel not in ("info", "atencao", "critico"):
            raise HTTPException(status_code=400, detail="Nível inválido")
        q["nivel"] = nivel
    docs = list(db.alertas.find(q).sort("criado_em", -1))
    return [
        {
            "id": str(d["_id"]),
            "titulo": d["titulo"],
            "mensagem": d["mensagem"],
            "nivel": d["nivel"],
            "criado_em": d["criado_em"],
        }
        for d in docs
    ]


@app.get("/alertas/{alerta_id}", response_model=AlertaOut)
def obter_alerta(alerta_id: str):
    db = _mongo()
    try:
        oid = ObjectId(alerta_id)
    except Exception:
        raise HTTPException(status_code=400, detail="ID inválido")
    d = db.alertas.find_one({"_id": oid})
    if not d:
        raise HTTPException(status_code=404, detail="Alerta não encontrado")
    return {
        "id": str(d["_id"]),
        "titulo": d["titulo"],
        "mensagem": d["mensagem"],
        "nivel": d["nivel"],
        "criado_em": d["criado_em"],
    }


@app.put("/alertas/{alerta_id}", response_model=AlertaOut)
def atualizar_alerta(alerta_id: str, body: AlertaUpdate):
    patch = body.model_dump(exclude_unset=True)
    if not patch:
        return obter_alerta(alerta_id)

    db = _mongo()
    try:
        oid = ObjectId(alerta_id)
    except Exception:
        raise HTTPException(status_code=400, detail="ID inválido")

    res = db.alertas.update_one({"_id": oid}, {"$set": patch})
    if res.matched_count == 0:
        raise HTTPException(status_code=404, detail="Alerta não encontrado")
    return obter_alerta(alerta_id)


@app.delete("/alertas/{alerta_id}", status_code=204)
def remover_alerta(alerta_id: str):
    db = _mongo()
    try:
        oid = ObjectId(alerta_id)
    except Exception:
        raise HTTPException(status_code=400, detail="ID inválido")
    res = db.alertas.delete_one({"_id": oid})
    if res.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Alerta não encontrado")
    return None


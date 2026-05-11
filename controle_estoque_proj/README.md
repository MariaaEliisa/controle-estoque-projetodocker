# Controle de estoque

Sistema pequeno para cadastrar produtos, registrar entradas e saídas no estoque e ver um resumo com saldos e valor aproximado em estoque. Tudo roda em containers com **Docker Compose**: três APIs em **Python (FastAPI)** e dois bancos (**PostgreSQL** e **MongoDB**).

## O que tem aqui

- **API de produtos** — mantém o catálogo (nome, SKU, preço, se está ativo). Os dados ficam no PostgreSQL.
- **API de estoque** — registra movimentações de **entrada** ou **saída** por produto e calcula o saldo. Os dados ficam no MongoDB.
- **API de relatórios** — junta informações das duas APIs acima (painel) e guarda **alertas** opcionais no MongoDB.

Cada API expõe documentação interativa em `/docs` (Swagger).

## Pré-requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) instalado e em execução.

## Como subir o ambiente

Na pasta raiz do projeto:

```bash
docker compose up --build
```

Quando terminar de subir, acesse:

| Serviço    | URL                         |
|-----------|-----------------------------|
| Produtos  | http://localhost:8001/docs  |
| Estoque   | http://localhost:8002/docs  |
| Relatórios| http://localhost:8003/docs  |

Os bancos também ficam expostos na máquina local: PostgreSQL na porta **5432** e MongoDB na **27017** (útil para ferramentas como DBeaver ou Compass).

## Uso rápido

1. Crie um produto em **Produtos** (`POST /produtos`).
2. Em **Estoque**, registre movimentações (`POST /movimentacoes`) com `"tipo": "entrada"` ou `"tipo": "saida"` e o `produto_id` correspondente.
3. Em **Relatórios**, abra `GET /dashboard` para ver produtos com saldo e valor estimado em estoque.

Opcional: em **Relatórios**, use `POST /alertas` para gravar avisos (por exemplo, estoque baixo).

## Estrutura das pastas

```
controle_estoque_proj/
├── docker-compose.yml
├── api-produtos/      # FastAPI + Dockerfile
├── api-estoque/
├── api-relatorios/
└── README.md
```

## Parar os containers

No terminal onde o Compose está rodando, use `Ctrl+C`. Para remover também os volumes dos bancos (apaga dados locais do Docker):

```bash
docker compose down -v
```

"""Rotas do contrato. `uv run --env-file .env esteira-api` sobe em http://localhost:8000."""

import logging

import uvicorn
from fastapi import FastAPI
from google.adk.models.base_llm import BaseLlm

from esteira import config
from esteira.agente.pedido import modelo_gemini
from esteira.api import modelos
from esteira.api.servico import Esteira


def criar_app(esteira: Esteira) -> FastAPI:
    app = FastAPI(title="Esteira de acessos da Nimbus")

    @app.post("/pedidos", status_code=201)
    async def abrir(corpo: modelos.NovoPedido) -> modelos.Pedido:
        return await esteira.abrir(corpo.texto)

    return app


def servir(modelo: BaseLlm) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app = criar_app(Esteira(modelo, config.VAR))
    uvicorn.run(app, host="127.0.0.1", port=config.PORTA_API)


def main() -> None:
    servir(modelo_gemini())

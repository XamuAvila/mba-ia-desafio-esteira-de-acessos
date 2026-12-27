"""Rotas do contrato. `uv run --env-file .env esteira-api` sobe em http://localhost:8000."""

import logging

import uvicorn
from fastapi import FastAPI, HTTPException
from google.adk.models.base_llm import BaseLlm
from pydantic import ValidationError

from esteira import config
from esteira.agente.pedido import modelo_gemini
from esteira.api import modelos
from esteira.api.servico import Esteira, montar_pedido, pendencia_aberta


def criar_app(esteira: Esteira) -> FastAPI:
    app = FastAPI(title="Esteira de acessos da Nimbus")

    async def sessao_ou_404(pedido_id: str):
        sessao = await esteira.sessao(pedido_id)
        if sessao is None:
            raise HTTPException(404, "pedido não encontrado")
        return sessao

    @app.post("/pedidos", status_code=201)
    async def abrir(corpo: modelos.NovoPedido) -> modelos.Pedido:
        return await esteira.abrir(corpo.texto)

    @app.post("/pedidos/{pedido_id}/respostas")
    async def responder(pedido_id: str, corpo: modelos.Resposta) -> modelos.Pedido:
        await sessao_ou_404(pedido_id)
        # A trava impede que a mesma resposta, enviada duas vezes juntas, passe duas vezes.
        async with esteira.travas[pedido_id]:
            pendencia = pendencia_aberta(await sessao_ou_404(pedido_id))
            if pendencia is None or pendencia["id"] != corpo.pendencia_id:
                raise HTTPException(409, "não existe pendência com esse id neste pedido")
            try:
                resposta = modelos.FORMATO_DA_RESPOSTA[pendencia["tipo"]](**corpo.resposta)
            except ValidationError as erro:
                raise HTTPException(422, erro.errors(include_url=False)) from erro
            return await esteira.responder(pedido_id, corpo.pendencia_id, resposta.model_dump())

    @app.get("/pedidos/{pedido_id}")
    async def consultar(pedido_id: str) -> modelos.Pedido:
        await sessao_ou_404(pedido_id)
        # Espera a resposta em processamento: no meio dela o pedido ainda não tem situação final.
        async with esteira.travas[pedido_id]:
            return montar_pedido(await sessao_ou_404(pedido_id))

    @app.get("/pedidos/{pedido_id}/trilha")
    async def trilha(pedido_id: str) -> list[dict]:
        await sessao_ou_404(pedido_id)
        return esteira.trilha.listar(pedido_id)

    return app


def servir(modelo: BaseLlm) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    app = criar_app(Esteira(modelo, config.VAR))
    uvicorn.run(app, host="127.0.0.1", port=config.PORTA_API)


def main() -> None:
    servir(modelo_gemini())

"""Roda o workflow pelo Runner e monta o pedido a partir da sessão persistida."""

import asyncio
import logging
import uuid
from collections import defaultdict
from pathlib import Path

from google.adk.apps import App
from google.adk.models.base_llm import BaseLlm
from google.adk.runners import Runner
from google.adk.sessions.session import Session
from google.adk.sessions.sqlite_session_service import SqliteSessionService
from google.genai import types

from esteira.api import modelos
from esteira.conectores import CONECTORES
from esteira.trilha.plugin import TrilhaPlugin
from esteira.trilha.repositorio import Trilha
from esteira.workflow.grafo import criar_workflow

APP = "esteira"
USUARIO = "rh"
PAUSA = "adk_request_input"

logger = logging.getLogger(__name__)


def pendencia_aberta(sessao: Session) -> dict | None:
    """A pausa sem resposta, lida dos eventos: por isso sobrevive ao reinício."""
    abertas = {}
    for evento in sessao.events:
        for chamada in evento.get_function_calls():
            if chamada.name == PAUSA:
                abertas[chamada.id] = chamada.args
        for resposta in evento.get_function_responses():
            abertas.pop(resposta.id, None)
    for pendencia_id, args in abertas.items():
        return {"id": pendencia_id, "mensagem": args["message"], **args["payload"]}
    return None


def montar_pedido(sessao: Session) -> modelos.Pedido:
    estado = sessao.state
    pendencia = pendencia_aberta(sessao)
    if pendencia:
        situacao = "aguardando_resposta"
    else:
        situacao = "concluido" if estado.get("situacao") == "concluido" else "falhou"
    criados = [a for s in (*CONECTORES, "sensiveis") for a in estado.get(f"criados_{s}", [])]
    revogados = [a for s in CONECTORES for a in estado.get(f"revogados_{s}", [])]
    return modelos.Pedido(
        pedido_id=sessao.id,
        situacao=situacao,
        pendencia=pendencia,
        pedido=estado.get("pedido") or estado.get("extracao"),
        acessos=modelos.Acessos(criados=criados, revogados=revogados),
    )


class Esteira:
    def __init__(self, modelo: BaseLlm, var: Path):
        self.trilha = Trilha(var / "trilha.db")
        self._sessoes = SqliteSessionService(str(var / "sessoes.db"))
        app = App(
            name=APP,
            root_agent=criar_workflow(modelo, self.trilha),
            plugins=[TrilhaPlugin(self.trilha)],
        )
        self._runner = Runner(app=app, session_service=self._sessoes)
        self.travas: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def sessao(self, pedido_id: str) -> Session | None:
        return await self._sessoes.get_session(app_name=APP, user_id=USUARIO, session_id=pedido_id)

    async def abrir(self, texto: str) -> modelos.Pedido:
        pedido_id = uuid.uuid4().hex
        await self._sessoes.create_session(app_name=APP, user_id=USUARIO, session_id=pedido_id)
        return await self._rodar(pedido_id, types.Part(text=texto))

    async def responder(self, pedido_id: str, pendencia_id: str, resposta: dict) -> modelos.Pedido:
        """Retoma a execução pausada com a resposta, como um cliente do ADK faz."""
        parte = types.Part(
            function_response=types.FunctionResponse(id=pendencia_id, name=PAUSA, response=resposta)
        )
        return await self._rodar(pedido_id, parte)

    async def _rodar(self, pedido_id: str, parte: types.Part) -> modelos.Pedido:
        mensagem = types.Content(role="user", parts=[parte])
        try:
            async for _ in self._runner.run_async(
                user_id=USUARIO, session_id=pedido_id, new_message=mensagem
            ):
                pass
        except Exception as erro:
            logger.exception("pedido %s falhou", pedido_id)
            detalhe = {"erro": type(erro).__name__, "mensagem": str(erro)[:500]}
            self.trilha.registrar(pedido_id, "falha", detalhe)
        return montar_pedido(await self.sessao(pedido_id))

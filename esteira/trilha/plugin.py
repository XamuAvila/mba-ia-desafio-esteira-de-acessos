"""Plugin do ADK que escreve a trilha a partir das mensagens e dos eventos.

A saída do agente não chega ao plugin como saída de nó, por isso tudo aqui é lido
do `state_delta` dos eventos (o agente grava o dele com `output_key`).
"""

from google.adk.plugins.base_plugin import BasePlugin

from esteira.trilha.repositorio import Trilha

ETAPA_DO_ESTADO = {
    "extracao": "agente_extraiu",
    "pedido": "pedido_estruturado",
    "acessos": "acessos_previstos",
    "a_revogar": "acessos_a_revogar",
    "situacao": "pedido_concluido",
}


class TrilhaPlugin(BasePlugin):
    def __init__(self, trilha: Trilha):
        super().__init__(name="trilha")
        self._trilha = trilha

    async def on_user_message_callback(self, *, invocation_context, user_message):
        sessao = invocation_context.session
        for parte in user_message.parts or []:
            resposta = parte.function_response
            if resposta is None:
                self._trilha.registrar(sessao.id, "pedido_recebido", {"texto": parte.text})
                continue
            detalhe = {"pendencia_id": resposta.id, "resposta": resposta.response}
            self._trilha.registrar(sessao.id, "resposta_recebida", detalhe)
            if "aprovado" in resposta.response:
                decisao = {
                    "aprovado": resposta.response["aprovado"],
                    "gestor": sessao.state.get("gestor"),
                }
                self._trilha.registrar(sessao.id, "decisao_gestor", decisao)

    async def on_event_callback(self, *, invocation_context, event):
        pedido_id = invocation_context.session.id
        for chamada in event.get_function_calls():
            if chamada.name == "adk_request_input":
                tipo = chamada.args["payload"]["tipo"]
                etapa = "aprovacao_solicitada" if tipo == "aprovacao" else "pergunta_rh"
                detalhe = {"mensagem": chamada.args["message"], **chamada.args["payload"]}
                self._trilha.registrar(pedido_id, etapa, detalhe)
        for chave, etapa in ETAPA_DO_ESTADO.items():
            if chave in event.actions.state_delta:
                self._trilha.registrar(pedido_id, etapa, event.actions.state_delta[chave])

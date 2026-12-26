"""Entrada do grafo e a pausa para perguntar ao RH."""

from google.adk.events import Event, RequestInput


async def receber(ctx, node_input):
    """Acumula as falas do RH. Recebe a mensagem inicial ou a resposta a uma pergunta."""
    if isinstance(node_input, dict):
        texto, autor = node_input["texto"], "Resposta do RH"
    else:
        texto = "".join(parte.text or "" for parte in node_input.parts)
        autor = "Pedido do RH"
    texto = " ".join(texto.split())
    conversa = "\n".join(filter(None, [ctx.state.get("conversa"), f"{autor}: {texto}"]))
    falas = [*ctx.state.get("falas_rh", []), texto]
    return Event(output=conversa, state={"conversa": conversa, "falas_rh": falas})


async def perguntar_rh(node_input):
    """Pausa o fluxo; a resposta vira a entrada de `receber`."""
    yield RequestInput(message=node_input, payload={"tipo": "dado_faltante"})

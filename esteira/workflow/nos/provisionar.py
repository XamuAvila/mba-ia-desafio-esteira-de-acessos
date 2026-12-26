"""A política vira a lista de acessos, e cada sistema tem o seu ramo."""

from google.adk.events import Event
from google.adk.workflow import node

from esteira import config
from esteira.conectores import CONECTORES
from esteira.politica import acessos
from esteira.trilha.repositorio import Trilha
from esteira.workflow.nos.sistemas import REPETICAO, sistemas


async def aplicar_politica(ctx):
    """Só time e nível, já conferidos, entram na conta. O modelo não participa."""
    pedido = ctx.state["pedido"]
    politica = acessos.carregar(config.POLITICA)
    previstos = acessos.calcular(politica, pedido["time"], pedido["nivel"])
    comuns, sensiveis = acessos.separar_sensiveis(politica, previstos)
    return Event(output=None, state={"acessos": {"comuns": comuns, "sensiveis": sensiveis}})


def no_criar(sistema: str, trilha: Trilha):
    """Cria os acessos não sensíveis de um sistema."""

    async def criar(ctx):
        desejados = [a for a in ctx.state["acessos"]["comuns"] if a["sistema"] == sistema]
        async with sistemas(ctx, trilha) as api:
            for acesso in desejados:
                await CONECTORES[sistema].criar(
                    api, ctx.state["email"], acesso["recurso"], ctx.session.id
                )
        return Event(output=desejados, state={f"criados_{sistema}": desejados})

    return node(criar, name=f"criar_{sistema}", retry_config=REPETICAO)

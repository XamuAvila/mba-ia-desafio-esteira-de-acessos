"""Desligamento: levanta o que a pessoa tem e revoga, um ramo por sistema."""

from google.adk.events import Event
from google.adk.workflow import node

from esteira import config
from esteira.conectores import CONECTORES
from esteira.politica import acessos
from esteira.trilha.repositorio import Trilha
from esteira.workflow.nos.sistemas import REPETICAO, sistemas


def no_levantar(trilha: Trilha):
    """Guarda a lista antes de revogar, para a repetição de um ramo não perder o registro."""

    async def levantar_acessos(ctx):
        recursos = acessos.todos_os_recursos(acessos.carregar(config.POLITICA))
        encontrados = []
        async with sistemas(ctx, trilha) as api:
            for sistema, conector in CONECTORES.items():
                possiveis = [a["recurso"] for a in recursos if a["sistema"] == sistema]
                for recurso in await conector.listar(api, ctx.state["email"], possiveis):
                    encontrados.append({"sistema": sistema, "recurso": recurso})
        return Event(output=encontrados, state={"a_revogar": encontrados})

    return node(levantar_acessos, name="levantar_acessos", retry_config=REPETICAO)


def no_revogar(sistema: str, trilha: Trilha):
    async def revogar(ctx):
        alvos = [a for a in ctx.state["a_revogar"] if a["sistema"] == sistema]
        async with sistemas(ctx, trilha) as api:
            for acesso in alvos:
                await CONECTORES[sistema].remover(api, ctx.state["email"], acesso["recurso"])
        return Event(output=alvos, state={f"revogados_{sistema}": alvos})

    return node(revogar, name=f"revogar_{sistema}", retry_config=REPETICAO)

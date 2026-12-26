"""Acesso sensível só existe depois do `aprovado: true` do gestor do time."""

from google.adk.events import Event, RequestInput
from google.adk.workflow import node

from esteira.conectores import CONECTORES
from esteira.trilha.repositorio import Trilha
from esteira.workflow.nos.sistemas import REPETICAO, sistemas


async def pedir_aprovacao(ctx):
    """Pausa só este ramo; os ramos dos sistemas seguem criando o que não é sensível."""
    sensiveis = ctx.state["acessos"]["sensiveis"]
    if not sensiveis:
        yield Event(output={"aprovado": False})
        return
    gestor = ctx.state["gestor"]
    lista = ", ".join(f"{a['recurso']} ({a['sistema']})" for a in sensiveis)
    pessoa = ctx.state["pedido"]["pessoa"]
    yield RequestInput(
        message=f"{gestor['nome']}, aprova para {pessoa} os acessos sensíveis: {lista}?",
        payload={"tipo": "aprovacao", "gestor": gestor, "acessos": sensiveis},
    )


def no_criar_sensiveis(trilha: Trilha):
    async def criar_sensiveis(ctx, node_input):
        aprovados = ctx.state["acessos"]["sensiveis"] if node_input.get("aprovado") is True else []
        async with sistemas(ctx, trilha) as api:
            for acesso in aprovados:
                await CONECTORES[acesso["sistema"]].criar(
                    api, ctx.state["email"], acesso["recurso"], ctx.session.id
                )
        return Event(output=aprovados, state={"criados_sensiveis": aprovados})

    return node(criar_sensiveis, name="criar_sensiveis", retry_config=REPETICAO)

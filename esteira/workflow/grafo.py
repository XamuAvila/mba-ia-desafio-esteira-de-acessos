"""O grafo da esteira."""

from google.adk.models.base_llm import BaseLlm
from google.adk.workflow import START, JoinNode, Workflow, node

from esteira.agente.pedido import criar_agente
from esteira.conectores import CONECTORES
from esteira.trilha.repositorio import Trilha
from esteira.workflow.nos import aprovacao, concluir, conferir, interpretar, provisionar


def criar_workflow(modelo: BaseLlm, trilha: Trilha) -> Workflow:
    receber = node(interpretar.receber, name="receber")
    agente = criar_agente(modelo)
    conferencia = node(conferir.conferir, name="conferir")
    perguntar = node(interpretar.perguntar_rh, name="perguntar_rh")

    politica = node(provisionar.aplicar_politica, name="aplicar_politica")
    criar = tuple(provisionar.no_criar(sistema, trilha) for sistema in CONECTORES)
    pedir = node(aprovacao.pedir_aprovacao, name="pedir_aprovacao")
    sensiveis = aprovacao.no_criar_sensiveis(trilha)
    juntar_admissao = JoinNode(name="juntar_admissao")

    fim = node(concluir.concluir, name="concluir")

    return Workflow(
        name="esteira",
        edges=[
            (START, receber, agente, conferencia),
            (
                conferencia,
                {
                    "repetir": agente,
                    "perguntar": perguntar,
                    "admissao": politica,
                },
            ),
            (perguntar, receber),
            # Admissão: os quatro sistemas e o pedido de aprovação saem juntos.
            (politica, (*criar, pedir)),
            (pedir, sensiveis),
            ((*criar, sensiveis), juntar_admissao, fim),
        ],
    )

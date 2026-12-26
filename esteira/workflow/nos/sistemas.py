"""Acesso aos conectores a partir de um nó, com a trilha do pedido e a política de repetição."""

from google.adk.workflow import RetryConfig

from esteira.conectores.http import FalhaTransitoria, Sistemas
from esteira.trilha.repositorio import Trilha

# Insiste enquanto o sistema estiver fora (cerca de um minuto). Repetir o nó é seguro:
# cada conector consulta ou usa a idempotência do sistema antes de criar.
REPETICAO = RetryConfig(
    max_attempts=15,
    initial_delay=0.5,
    max_delay=5.0,
    jitter=0,
    exceptions=[FalhaTransitoria],
)


def sistemas(ctx, trilha: Trilha) -> Sistemas:
    pedido_id = ctx.session.id
    return Sistemas(lambda detalhe: trilha.registrar(pedido_id, "chamada_sistema", detalhe))

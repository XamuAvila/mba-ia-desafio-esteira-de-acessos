"""Último nó: só roda depois que a junção recebeu todos os ramos."""

from google.adk.events import Event


async def concluir():
    return Event(state={"situacao": "concluido"})

"""GitHub interno: o PUT e o DELETE já são idempotentes."""

from esteira.conectores.http import Sistemas


def _membro(time: str, email: str) -> str:
    return f"/github/times/{time}/membros/{email}"


async def listar(api: Sistemas, email: str, recursos: list[str]) -> list[str]:
    presentes = []
    for time in recursos:
        resposta = await api.chamar(
            "github", "GET", f"/github/times/{time}/membros", {200: "consultado"}
        )
        if email in resposta.json()["membros"]:
            presentes.append(time)
    return presentes


async def criar(api: Sistemas, email: str, recurso: str, pedido_id: str) -> None:
    await api.chamar("github", "PUT", _membro(recurso, email), {200: "confirmado"})


async def remover(api: Sistemas, email: str, recurso: str) -> None:
    await api.chamar("github", "DELETE", _membro(recurso, email), {204: "removido"})

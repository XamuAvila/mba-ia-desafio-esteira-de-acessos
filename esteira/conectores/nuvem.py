"""Nuvem: duplica e não tem chave. Consulta antes de criar, inclusive depois de um 504."""

from esteira.conectores.http import Sistemas


async def _atribuicoes(api: Sistemas, email: str) -> list[dict]:
    resposta = await api.chamar(
        "nuvem", "GET", "/nuvem/papeis", {200: "consultado"}, parametros={"email": email}
    )
    return resposta.json()["atribuicoes"]


async def listar(api: Sistemas, email: str, recursos: list[str]) -> list[str]:
    papeis = {a["papel"] for a in await _atribuicoes(api, email)}
    return [papel for papel in recursos if papel in papeis]


async def criar(api: Sistemas, email: str, recurso: str, pedido_id: str) -> None:
    # Na nova tentativa este GET mostra o que um POST com erro já tinha gravado.
    if await listar(api, email, [recurso]):
        return
    await api.chamar(
        "nuvem",
        "POST",
        "/nuvem/papeis",
        {201: "criado"},
        corpo={"email": email, "papel": recurso},
    )


async def remover(api: Sistemas, email: str, recurso: str) -> None:
    for atribuicao in await _atribuicoes(api, email):
        if atribuicao["papel"] == recurso:
            await api.chamar(
                "nuvem",
                "DELETE",
                f"/nuvem/papeis/{atribuicao['id']}",
                {204: "removido", 404: "nao_encontrado"},
            )

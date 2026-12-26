"""Chat: duplica a cada POST. Consulta antes e manda Idempotency-Key determinística."""

from esteira.conectores.http import Sistemas


async def listar(api: Sistemas, email: str, recursos: list[str]) -> list[str]:
    presentes = []
    for canal in recursos:
        resposta = await api.chamar(
            "chat", "GET", f"/chat/canais/{canal}/membros", {200: "consultado"}
        )
        if any(r["email"] == email for r in resposta.json()["registros"]):
            presentes.append(canal)
    return presentes


async def criar(api: Sistemas, email: str, recurso: str, pedido_id: str) -> None:
    if await listar(api, email, [recurso]):
        return
    await api.chamar(
        "chat",
        "POST",
        f"/chat/canais/{recurso}/membros",
        {201: "criado", 200: "ja_existia"},
        corpo={"email": email},
        cabecalhos={"Idempotency-Key": f"{pedido_id}:{recurso}:{email}"},
    )


async def remover(api: Sistemas, email: str, recurso: str) -> None:
    await api.chamar("chat", "DELETE", f"/chat/canais/{recurso}/membros/{email}", {204: "removido"})

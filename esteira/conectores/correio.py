"""E-mail: a segunda criação responde 409, que conta como já existe."""

from esteira.conectores.http import Sistemas


async def listar(api: Sistemas, email: str, recursos: list[str]) -> list[str]:
    resposta = await api.chamar("email", "GET", "/email/contas", {200: "consultado"})
    return recursos if email in resposta.json()["contas"] else []


async def criar(api: Sistemas, email: str, recurso: str, pedido_id: str) -> None:
    await api.chamar(
        "email",
        "POST",
        "/email/contas",
        {201: "criado", 409: "ja_existia"},
        corpo={"email": email},
    )


async def remover(api: Sistemas, email: str, recurso: str) -> None:
    await api.chamar(
        "email", "DELETE", f"/email/contas/{email}", {204: "removido", 404: "nao_encontrado"}
    )

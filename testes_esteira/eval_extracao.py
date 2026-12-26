"""Eval da extração com o modelo real. Precisa de GOOGLE_API_KEY.

uv run --env-file .env python -m testes_esteira.eval_extracao
"""

import asyncio
import os
import sys

from google.adk.runners import InMemoryRunner
from google.genai import types

from esteira import config
from esteira.agente.pedido import PedidoExtraido, criar_agente, modelo_gemini
from esteira.politica.acessos import normalizar
from esteira.workflow.nos.conferir import nivel_citado


def admissao(pessoa, time, cargo, nivel):
    return {"tipo": "admissao", "pessoa": pessoa, "time": time, "cargo": cargo, "nivel": nivel}


ENG, ANALISTA = "engenheiro de software", "analista de produto"
CASOS = {
    "Admissão da Carla Mendes, engenheira de software plena no time de Risco, início em 10/03.": (
        admissao("Carla Mendes", "risco", ENG, "pleno")
    ),
    "Admissão do Rodrigo Salles como analista de produto pleno, começa semana que vem.": (
        admissao("Rodrigo Salles", None, ANALISTA, "pleno")
    ),
    "Admissão da Beatriz Nunes, engenheira de software sênior no time de Plataforma.": (
        admissao("Beatriz Nunes", "plataforma", ENG, "senior")
    ),
    "Admissão da Renata Duarte, analista de produto júnior no time de Pagamentos.": (
        admissao("Renata Duarte", "pagamentos", ANALISTA, "junior")
    ),
    "Admissão da Ana Souza, engenheira de dados plena.": (
        admissao("Ana Souza", None, "engenheiro de dados", "pleno")
    ),
    "O Davi Lima entra segunda como dev pleno lá no jurídico.": {
        "tipo": "admissao",
        "pessoa": "Davi Lima",
        "time": "juridico",
        "nivel": "pleno",
    },
    "Desligamento do Marcos Vieira, último dia 30/04.": {
        "tipo": "desligamento",
        "pessoa": "Marcos Vieira",
    },
    (
        "Pedido do RH: Admissão do Rodrigo Salles como analista de produto pleno.\n"
        "Pergunta ao RH: Qual é o time de Rodrigo Salles?\n"
        "Resposta do RH: É do time Jurídico\n"
        "Pergunta ao RH: O time Jurídico não existe. Qual é o time de Rodrigo Salles?\n"
        "Resposta do RH: É do time de Dados"
    ): admissao("Rodrigo Salles", "dados", ANALISTA, "pleno"),
}


def comparavel(campo: str, valor: str | None, texto: str) -> str | None:
    if valor is None:
        return None
    if campo == "nivel":
        return nivel_citado(valor, [texto])
    return normalizar(valor).replace("engenheira", "engenheiro")


async def extrair(runner: InMemoryRunner, texto: str) -> PedidoExtraido:
    sessao = await runner.session_service.create_session(app_name=runner.app_name, user_id="eval")
    mensagem = types.Content(role="user", parts=[types.Part(text=texto)])
    async for _ in runner.run_async(user_id="eval", session_id=sessao.id, new_message=mensagem):
        pass
    sessao = await runner.session_service.get_session(
        app_name=runner.app_name, user_id="eval", session_id=sessao.id
    )
    return PedidoExtraido.model_validate(sessao.state.get("extracao") or {})


async def main() -> None:
    if not os.environ.get("GOOGLE_API_KEY"):
        sys.exit("defina GOOGLE_API_KEY para rodar o eval com o modelo real")
    runner = InMemoryRunner(agent=criar_agente(modelo_gemini()), app_name="eval")
    erros = 0
    for texto, esperado in CASOS.items():
        obtido = (await extrair(runner, texto)).model_dump()
        divergencias = {
            campo: obtido[campo]
            for campo, valor in esperado.items()
            if comparavel(campo, obtido[campo], texto) != comparavel(campo, valor, texto)
        }
        erros += bool(divergencias)
        print("FALHOU" if divergencias else "ok    ", texto.splitlines()[-1][:80], divergencias)
    print(f"{config.MODELO}: {len(CASOS) - erros}/{len(CASOS)} casos")
    sys.exit(1 if erros else 0)


if __name__ == "__main__":
    asyncio.run(main())

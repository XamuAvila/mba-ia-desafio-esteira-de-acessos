"""Único ponto que fala com o diretório da empresa, e só pelo servidor MCP."""

import json

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from esteira import config


async def consultar(ferramenta: str, **argumentos) -> dict:
    async with (
        streamable_http_client(config.DIRETORIO_URL) as (leitura, escrita, _),
        ClientSession(leitura, escrita) as sessao,
    ):
        await sessao.initialize()
        resultado = await sessao.call_tool(ferramenta, argumentos)
    texto = resultado.content[0].text
    if resultado.isError:
        raise RuntimeError(f"diretório recusou {ferramenta}: {texto}")
    return json.loads(texto)

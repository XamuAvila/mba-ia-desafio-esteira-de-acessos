"""Dublê determinístico do modelo. Existe só no código de teste."""

import json
import re

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_response import LlmResponse
from google.genai import types

NOME = r"([A-ZÀ-Ú][a-zà-ú]+(?: [A-ZÀ-Ú][a-zà-ú]+)+)"


def extrair(conversa: str) -> dict:
    falas = [
        linha.split(": ", 1)[1]
        for linha in conversa.splitlines()
        if linha.startswith(("Pedido do RH: ", "Resposta do RH: "))
    ]
    texto = "\n".join(falas)
    baixo = texto.lower()

    def ultimo(padrao: str, onde: str = texto) -> str | None:
        achados = re.findall(padrao, onde)
        return achados[-1] if achados else None

    tipo = None
    if "admiss" in baixo:
        tipo = "admissao"
    elif "deslig" in baixo:
        tipo = "desligamento"
    cargo = ultimo(r"(engenheir[oa] de software|engenheir[oa] de dados|analista de produto)", baixo)
    return {
        "tipo": tipo,
        "pessoa": ultimo(rf"(?:Admissão|Desligamento) d[oa] {NOME}"),
        "time": ultimo(r"[Tt]ime (?:d[eo] )?([A-ZÀ-Ú][a-zà-ú]+)"),
        "cargo": cargo.replace("engenheira", "engenheiro") if cargo else None,
        "nivel": ultimo(r"\b(júnior|junior|pleno|plena|sênior|senior)\b", baixo),
    }


class ModeloDuble(BaseLlm):
    model: str = "duble"

    async def generate_content_async(self, llm_request, stream: bool = False):
        conversa = "".join(p.text or "" for p in llm_request.contents[-1].parts)
        resposta = json.dumps(extrair(conversa), ensure_ascii=False)
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=resposta)]))

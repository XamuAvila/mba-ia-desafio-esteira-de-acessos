"""O único agente: transforma o texto do RH em pedido estruturado. Não decide acesso."""

from typing import Literal

from google.adk.agents import LlmAgent
from google.adk.models.base_llm import BaseLlm
from google.adk.models.google_llm import Gemini
from google.genai import types
from pydantic import BaseModel, Field

from esteira import config


class PedidoExtraido(BaseModel):
    tipo: Literal["admissao", "desligamento"] | None = None
    pessoa: str | None = Field(None, description="Nome completo, como o RH escreveu")
    time: str | None = Field(None, description="Time, com a palavra que o RH escreveu")
    cargo: str | None = Field(None, description="Cargo no masculino singular, sem o nível")
    nivel: str | None = Field(None, description="Nível, com a palavra que o RH escreveu")


INSTRUCAO = """Você lê pedidos do RH da Nimbus e devolve o pedido estruturado.

Regras:
- tipo: admissao (contratação, entrada) ou desligamento (saída, demissão).
- Copie pessoa, time e nivel com as palavras do RH. Nunca deduza: se o RH não disse, use null.
- Cargo não indica time: "engenheira de dados" não quer dizer time de Dados.
- Se o time, o cargo ou o nível parecer não existir, copie mesmo assim. Quem confere é o sistema.
- cargo: no masculino singular e sem o nível, por exemplo "engenheiro de software".
- Uma resposta posterior do RH completa ou corrige o que veio antes.
- Datas e outros detalhes não interessam. Você não decide acessos."""


def modelo_gemini() -> Gemini:
    return Gemini(model=config.MODELO, retry_options=types.HttpRetryOptions(attempts=5))


def criar_agente(modelo: BaseLlm) -> LlmAgent:
    return LlmAgent(
        name="interpretar_pedido",
        model=modelo,
        instruction=INSTRUCAO,
        output_schema=PedidoExtraido,
        output_key="extracao",
        include_contents="none",
        generate_content_config=types.GenerateContentConfig(temperature=0),
    )

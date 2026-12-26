"""Corpos das rotas, conforme o contrato do enunciado."""

from typing import Literal

from pydantic import BaseModel, Field, StrictBool


class NovoPedido(BaseModel):
    texto: str = Field(min_length=1)


class Resposta(BaseModel):
    pendencia_id: str
    resposta: dict


class Dado(BaseModel):
    texto: str = Field(min_length=1)


class Decisao(BaseModel):
    aprovado: StrictBool


FORMATO_DA_RESPOSTA: dict[str, type[BaseModel]] = {"dado_faltante": Dado, "aprovacao": Decisao}


class Acessos(BaseModel):
    criados: list[dict]
    revogados: list[dict]


class Pedido(BaseModel):
    pedido_id: str
    situacao: Literal["aguardando_resposta", "concluido", "falhou"]
    pendencia: dict | None
    pedido: dict | None
    acessos: Acessos

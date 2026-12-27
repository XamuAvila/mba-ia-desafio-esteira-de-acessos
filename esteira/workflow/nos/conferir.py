"""Confere em código o que o agente extraiu, com o diretório pelo MCP.

Time, cargo e nível precisam existir no diretório e ter sido ditos pelo RH:
um valor que o modelo deduziu vira pergunta, não acesso.
"""

import re

from google.adk.events import Event

from esteira.agente.pedido import PedidoExtraido
from esteira.diretorio import cliente
from esteira.politica import acessos

NIVEIS = {"junior": ("junior", "jr"), "pleno": ("pleno", "plena"), "senior": ("senior", "sr")}
CARGO_COM_AREA = r"\b(engenheir[oa]|analista)\s+de\s+\w+"
TENTATIVAS_DE_LEITURA = 3


class Faltando(Exception):
    """Algo que só o RH pode responder; a mensagem é a pergunta."""


def _dito(palavra: str, falas: list[str]) -> bool:
    return re.search(rf"\b{re.escape(palavra)}\b", acessos.normalizar(" ".join(falas))) is not None


def nome_do_time(valor: str) -> str:
    return re.sub(r"^\s*(time|equipe)\s+(d[eoa]\s+)?", "", valor, flags=re.IGNORECASE).strip()


def cargo_sem_nivel(valor: str) -> str:
    formas = {acessos.normalizar(f) for nivel in NIVEIS.values() for f in nivel}
    palavras = acessos.normalizar(valor).replace("engenheira", "engenheiro").split()
    return " ".join(p for p in palavras if p not in formas)


def cargo_citado(cargo: str, falas: list[str]) -> bool:
    """Compara o começo das palavras: "engenheira" e "engenharia" valem por "engenheiro"."""
    texto = acessos.normalizar(" ".join(falas))
    radicais = [palavra[:5] for palavra in cargo.split() if len(palavra) > 2]
    return all(re.search(rf"\b{re.escape(radical)}", texto) for radical in radicais)


def time_citado(valor: str, falas: list[str]) -> bool:
    # "engenheira de dados" nomeia o cargo, não o time.
    sem_cargos = [re.sub(CARGO_COM_AREA, " ", acessos.normalizar(fala)) for fala in falas]
    return _dito(acessos.normalizar(valor), sem_cargos)


def nivel_citado(valor: str, falas: list[str]) -> str | None:
    """Devolve o id do nível, ou None se ele não existe ou não foi dito."""
    pedido = acessos.normalizar(valor)
    for nivel, formas in NIVEIS.items():
        if pedido in formas and any(_dito(forma, falas) for forma in formas):
            return nivel
    return None


def nome_citado(nome: str, falas: list[str]) -> bool:
    partes = acessos.normalizar(nome).split()
    return len(partes) >= 2 and all(_dito(parte, falas) for parte in partes)


async def _desligamento(extraido: PedidoExtraido) -> dict:
    pessoa = await cliente.consultar("consultar_colaborador", nome_ou_email=extraido.pessoa)
    if not pessoa["encontrado"]:
        raise Faltando(
            f"Não encontrei {extraido.pessoa} no diretório. Qual é o nome completo de quem sai?"
        )
    return {
        "pedido": {
            "tipo": "desligamento",
            "pessoa": pessoa["nome"],
            "time": pessoa["time"],
            "cargo": pessoa["cargo"],
            "nivel": pessoa["nivel"],
        },
        "email": pessoa["email"],
    }


async def _admissao(extraido: PedidoExtraido, falas: list[str]) -> dict:
    nome = extraido.pessoa
    dito = nome_do_time(extraido.time or "")
    if not dito or not time_citado(dito, falas):
        raise Faltando(f"Qual é o time de {nome}?")
    time = await cliente.consultar("consultar_time", nome_ou_id=dito)
    if not time["encontrado"]:
        nomes = ", ".join(t["nome"] for t in (await cliente.consultar("listar_times"))["times"])
        raise Faltando(
            f"O time {dito} não existe no diretório. Os times são: {nomes}."
            f" Qual é o time de {nome}?"
        )

    catalogo = await cliente.consultar("listar_cargos")
    pedido = cargo_sem_nivel(extraido.cargo or "")
    cargo = next(
        (c["id"] for c in catalogo["cargos"] if pedido in (c["id"], acessos.normalizar(c["nome"]))),
        None,
    )
    if cargo is None or not cargo_citado(pedido, falas):
        nomes = ", ".join(c["nome"] for c in catalogo["cargos"])
        raise Faltando(f"Qual é o cargo de {nome}? Os cargos são: {nomes}.")

    nivel = nivel_citado(extraido.nivel or "", falas)
    if nivel not in catalogo["niveis"]:
        raise Faltando(f"Qual é o nível de {nome}: {', '.join(catalogo['niveis'])}?")

    return {
        "pedido": {
            "tipo": "admissao",
            "pessoa": nome,
            "time": time["id"],
            "cargo": cargo,
            "nivel": nivel,
        },
        "email": acessos.email_corporativo(nome),
        "gestor": time["gestor"],
    }


async def validar(extraido: PedidoExtraido, falas: list[str]) -> dict:
    if extraido.tipo is None:
        raise Faltando("É um pedido de admissão ou de desligamento?")
    if not extraido.pessoa or not nome_citado(extraido.pessoa, falas):
        raise Faltando("Qual é o nome completo da pessoa?")
    if extraido.tipo == "desligamento":
        return await _desligamento(extraido)
    return await _admissao(extraido, falas)


async def conferir(ctx, node_input):
    conversa = ctx.state["conversa"]
    tentativas = ctx.state.get("leituras_vazias", 0) + 1
    if node_input is None and tentativas < TENTATIVAS_DE_LEITURA:
        # Modelo pequeno às vezes responde vazio: lê de novo antes de incomodar o RH.
        return Event(output=conversa, route="repetir", state={"leituras_vazias": tentativas})
    extraido = PedidoExtraido.model_validate(node_input or {})
    try:
        dados = await validar(extraido, ctx.state["falas_rh"])
    except Faltando as falta:
        pergunta = str(falta)
        conversa = f"{conversa}\nPergunta ao RH: {pergunta}"
        estado = {"conversa": conversa, "leituras_vazias": 0}
        return Event(output=pergunta, route="perguntar", state=estado)
    return Event(output=dados["pedido"], route=dados["pedido"]["tipo"], state=dados)

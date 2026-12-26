"""Quem recebe o quê. Módulo puro: só a política e texto, sem rede e sem modelo."""

import json
import re
import unicodedata
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import TypedDict

DOMINIO = "nimbus.dev"
SISTEMA_DA_CHAVE = {"times_github": "github", "canais": "chat", "papeis_nuvem": "nuvem"}


class Acesso(TypedDict):
    sistema: str
    recurso: str


def carregar(caminho: Path) -> dict:
    return json.loads(caminho.read_text(encoding="utf-8"))


def _do_bloco(bloco: dict) -> Iterator[Acesso]:
    if bloco.get("email"):
        yield Acesso(sistema="email", recurso="conta")
    for chave, sistema in SISTEMA_DA_CHAVE.items():
        for recurso in bloco.get(chave, []):
            yield Acesso(sistema=sistema, recurso=recurso)


def _somar(blocos: Iterable[dict]) -> list[Acesso]:
    vistos = {(a["sistema"], a["recurso"]): a for bloco in blocos for a in _do_bloco(bloco)}
    return list(vistos.values())


def calcular(politica: dict, time: str, nivel: str) -> list[Acesso]:
    """Soma `todos`, o bloco do time e o bloco do nível.

    Time ou nível desconhecido levanta KeyError: nunca concede um conjunto parcial.
    """
    return _somar((politica["todos"], politica["por_time"][time], politica["por_nivel"][nivel]))


def separar_sensiveis(politica: dict, acessos: list[Acesso]) -> tuple[list[Acesso], list[Acesso]]:
    """Devolve (comuns, sensíveis)."""
    marcados = list(_do_bloco(politica["sensiveis"]))
    comuns = [a for a in acessos if a not in marcados]
    return comuns, [a for a in acessos if a in marcados]


def todos_os_recursos(politica: dict) -> list[Acesso]:
    """Tudo que a política pode conceder a alguém: o que o desligamento precisa olhar."""
    return _somar(
        [politica["todos"], *politica["por_time"].values(), *politica["por_nivel"].values()]
    )


def normalizar(texto: str) -> str:
    """Minúsculas, sem acentos e com um espaço só entre as palavras."""
    decomposto = unicodedata.normalize("NFKD", texto.casefold())
    return " ".join("".join(c for c in decomposto if not unicodedata.combining(c)).split())


def email_corporativo(nome: str) -> str:
    """primeiro.ultimo@nimbus.dev, sem acentos."""
    partes = [re.sub(r"[^a-z0-9]", "", parte) for parte in normalizar(nome).split()]
    partes = [parte for parte in partes if parte]
    if len(partes) < 2:
        raise ValueError(f"nome sem sobrenome: {nome!r}")
    return f"{partes[0]}.{partes[-1]}@{DOMINIO}"

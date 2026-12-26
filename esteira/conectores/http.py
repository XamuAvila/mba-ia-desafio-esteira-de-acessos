"""Cliente dos sistemas: classifica a resposta e anota toda chamada na trilha."""

import logging
from collections.abc import Callable

import httpx

from esteira import config

logger = logging.getLogger(__name__)


class FalhaTransitoria(Exception):
    """5xx ou sem resposta: não se sabe se o efeito aconteceu. O nó tenta de novo."""


class Sistemas:
    def __init__(self, anotar: Callable[[dict], None]):
        self._anotar = anotar
        self._http = httpx.AsyncClient(base_url=config.SISTEMAS_URL, timeout=30)

    async def __aenter__(self) -> "Sistemas":
        return self

    async def __aexit__(self, *erro) -> None:
        await self._http.aclose()

    async def chamar(
        self,
        sistema: str,
        metodo: str,
        caminho: str,
        aceitos: dict[int, str],
        *,
        corpo: dict | None = None,
        parametros: dict | None = None,
        cabecalhos: dict | None = None,
    ) -> httpx.Response:
        """`aceitos` mapeia cada status de sucesso para o resultado anotado na trilha."""

        def anotar(status: int | str, resultado: str) -> None:
            self._anotar(
                {
                    "sistema": sistema,
                    "operacao": f"{metodo} {caminho}",
                    "corpo": corpo or parametros,
                    "status": status,
                    "resultado": resultado,
                }
            )

        try:
            resposta = await self._http.request(
                metodo, caminho, json=corpo, params=parametros, headers=cabecalhos
            )
        except httpx.TransportError as erro:
            anotar(type(erro).__name__, "sem_resposta")
            logger.warning("%s %s sem resposta: %s", metodo, caminho, erro)
            raise FalhaTransitoria(f"{metodo} {caminho}: sem resposta") from erro

        status = resposta.status_code
        if status >= 500:
            anotar(status, "falha_temporaria")
            logger.warning("%s %s respondeu %s", metodo, caminho, status)
            raise FalhaTransitoria(f"{metodo} {caminho}: {status}")
        resultado = aceitos.get(status)
        anotar(status, resultado or "erro")
        if resultado is None:
            raise RuntimeError(f"{metodo} {caminho}: status inesperado {status}: {resposta.text}")
        return resposta

"""Sobe e derruba os serviços da Nimbus e a API como processos de verdade.

As portas são as do enunciado. Numa máquina compartilhada dá para mudar com
NIMBUS_SISTEMAS_URL, NIMBUS_DIRETORIO_URL e ESTEIRA_PORTA.
"""

import os
import signal
import socket
import subprocess
import sys
import time
from urllib.parse import urlsplit

from esteira import config

RAIZ = config.RAIZ
API = config.PORTA_API
PORTA_SISTEMAS = urlsplit(config.SISTEMAS_URL).port
PORTA_DIRETORIO = urlsplit(config.DIRETORIO_URL).port

# Com a porta padrão o serviço sobe pelo próprio comando; com outra, só a porta muda.
SERVICOS = {
    PORTA_SISTEMAS: ["-m", "nimbus.sistemas"]
    if PORTA_SISTEMAS == 8100
    else [
        "-c",
        "import uvicorn; from nimbus.sistemas import app; "
        f"uvicorn.run(app, host='127.0.0.1', port={PORTA_SISTEMAS})",
    ],
    PORTA_DIRETORIO: ["-m", "nimbus.diretorio_mcp"]
    if PORTA_DIRETORIO == 8765
    else [
        "-c",
        "from nimbus.diretorio_mcp import mcp; "
        f"mcp.settings.port = {PORTA_DIRETORIO}; mcp.run(transport='streamable-http')",
    ],
}


def porta_aberta(porta: int) -> bool:
    with socket.socket() as s:
        return s.connect_ex(("127.0.0.1", porta)) == 0


def subir(argumentos: list[str], porta: int, env: dict[str, str] | None = None) -> subprocess.Popen:
    if porta_aberta(porta):
        raise RuntimeError(f"porta {porta} ocupada; pare o serviço que está nela antes")
    processo = subprocess.Popen(
        [sys.executable, *argumentos], cwd=RAIZ, env={**os.environ, **(env or {})}
    )
    for _ in range(300):
        if processo.poll() is not None:
            raise RuntimeError(f"{argumentos} saiu com código {processo.returncode}")
        if porta_aberta(porta):
            return processo
        time.sleep(0.1)
    processo.kill()
    raise RuntimeError(f"{argumentos} não abriu a porta {porta}")


def parar(processo: subprocess.Popen) -> None:
    """Para como um Ctrl+C."""
    processo.send_signal(signal.SIGINT)
    try:
        processo.wait(timeout=10)
    except subprocess.TimeoutExpired:
        processo.kill()
        processo.wait()

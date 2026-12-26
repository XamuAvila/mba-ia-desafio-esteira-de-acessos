"""Sobe os serviços e a API com o dublê e roda a coleção Bruno (exige o `bru` no PATH)."""

import subprocess
import sys
import tempfile

from esteira import config
from testes_esteira.processos import API, RAIZ, SERVICOS, parar, subir


def main() -> None:
    processos = []
    try:
        for porta, argumentos in SERVICOS.items():
            processos.append(subir(argumentos, porta))
        with tempfile.TemporaryDirectory() as var:
            duble = ["-m", "testes_esteira.api_com_duble"]
            processos.append(subir(duble, API, {"ESTEIRA_VAR": var}))
            comando = ["bru", "run", "--env", "local", "--env-var", f"api=http://localhost:{API}"]
            comando += ["--env-var", f"sistemas={config.SISTEMAS_URL}"]
            codigo = subprocess.run(comando, cwd=RAIZ / "bruno").returncode
    finally:
        for processo in reversed(processos):
            parar(processo)
    sys.exit(codigo)


if __name__ == "__main__":
    main()

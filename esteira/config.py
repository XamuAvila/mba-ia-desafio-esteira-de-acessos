"""Configuração por variáveis de ambiente."""

import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
POLITICA = RAIZ / "dados" / "politica.json"

SISTEMAS_URL = os.environ.get("NIMBUS_SISTEMAS_URL", "http://localhost:8100")
DIRETORIO_URL = os.environ.get("NIMBUS_DIRETORIO_URL", "http://localhost:8765/mcp")
MODELO = os.environ.get("MODELO_AGENTE", "gemini-3.5-flash")
VAR = Path(os.environ.get("ESTEIRA_VAR", RAIZ / "var"))
PORTA_API = int(os.environ.get("ESTEIRA_PORTA", "8000"))

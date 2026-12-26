#!/bin/sh
# Comando único de checagem (docs/adrs/ADR-002). Portas: agent_docs/verificacao.md
set -eu
cd "$(dirname "$0")"
uv run ruff check .
uv run ruff format --check esteira testes_esteira
uv run lint-imports
uv run python -m testes_esteira.checagens
uv run pytest -q
uv run python -m testes_esteira.rodar_bruno

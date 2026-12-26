"""Trilha de auditoria em SQLite: só se acrescenta, e sobrevive ao reinício."""

import json
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class Trilha:
    def __init__(self, caminho: Path):
        self._caminho = caminho
        caminho.parent.mkdir(parents=True, exist_ok=True)
        self._executar(
            "CREATE TABLE IF NOT EXISTS trilha (seq INTEGER PRIMARY KEY AUTOINCREMENT,"
            " pedido_id TEXT, horario TEXT, etapa TEXT, detalhe TEXT)"
        )

    def _executar(self, sql: str, *parametros: Any) -> list[tuple]:
        with closing(sqlite3.connect(self._caminho)) as conexao, conexao:
            return conexao.execute(sql, parametros).fetchall()

    def registrar(self, pedido_id: str, etapa: str, detalhe: Any) -> None:
        self._executar(
            "INSERT INTO trilha (pedido_id, horario, etapa, detalhe) VALUES (?, ?, ?, ?)",
            pedido_id,
            datetime.now(UTC).isoformat(timespec="milliseconds"),
            etapa,
            json.dumps(detalhe, ensure_ascii=False),
        )

    def listar(self, pedido_id: str) -> list[dict]:
        linhas = self._executar(
            "SELECT horario, etapa, detalhe FROM trilha WHERE pedido_id = ? ORDER BY seq", pedido_id
        )
        return [{"horario": h, "etapa": e, "detalhe": json.loads(d)} for h, e, d in linhas]

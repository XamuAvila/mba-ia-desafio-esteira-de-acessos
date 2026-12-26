"""Regras do enunciado que se conferem sem rodar a aplicação."""

import re
import subprocess
import sys
import tomllib
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
INTOCAVEIS = ("dados", "nimbus", "testes")
CHAVE = re.compile(r"AIza[0-9A-Za-z_-]{30,}")
TRECHO = re.compile(r"Arquivo: `([^`]+)`\n+```\w*\n(.*?)```", re.DOTALL)


def git(*argumentos: str) -> str:
    return subprocess.run(
        ["git", *argumentos], cwd=RAIZ, check=True, capture_output=True, text=True
    ).stdout


def intocaveis_iguais_a_base() -> list[str]:
    base = git("rev-list", "--max-parents=0", "HEAD").strip()
    mudados = git("diff", "--name-only", base, "--", *INTOCAVEIS)
    novos = git("ls-files", "--others", "--exclude-standard", "--", *INTOCAVEIS)
    return [f"alterado em relação à base: {a}" for a in (mudados + novos).split()]


def sem_leitura_direta_do_diretorio() -> list[str]:
    return [
        f"{arquivo.relative_to(RAIZ)} cita diretorio.json: o diretório é só pelo MCP"
        for arquivo in (RAIZ / "esteira").rglob("*.py")
        if "diretorio.json" in arquivo.read_text(encoding="utf-8")
    ]


def sem_segredo_no_historico() -> list[str]:
    falhas = []
    if CHAVE.search(git("log", "-p", "--all") + git("diff", "HEAD")):
        falhas.append("há algo com cara de chave do Google no histórico ou no diff")
    if ".env" in git("ls-files").split():
        falhas.append(".env está versionado")
    return falhas


def adk_fixado() -> list[str]:
    projeto = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    fixado = any(re.fullmatch(r"google-adk==2\.\d+\.\d+", d) for d in projeto["dependencies"])
    return [] if fixado else ["google-adk precisa de versão exata da série 2"]


def readme_aponta_para_trechos_que_existem() -> list[str]:
    readme = (RAIZ / "README.md").read_text(encoding="utf-8")
    falhas = [
        f"README sem a seção {secao}"
        for secao in ("## Arquitetura", "## Garantias", "## Como rodar")
        if secao not in readme
    ]
    trechos = TRECHO.findall(readme)
    if len(trechos) < 5:
        falhas.append(f"README com {len(trechos)} trechos de código; são 5 garantias")
    for caminho, trecho in trechos:
        arquivo = RAIZ / caminho
        if not arquivo.is_file() or trecho not in arquivo.read_text(encoding="utf-8"):
            falhas.append(f"README cita um trecho que não está em {caminho}")
    return falhas


def main() -> None:
    regras = (
        intocaveis_iguais_a_base,
        sem_leitura_direta_do_diretorio,
        sem_segredo_no_historico,
        adk_fixado,
        readme_aponta_para_trechos_que_existem,
    )
    falhas = [falha for regra in regras for falha in regra()]
    for falha in falhas:
        print(falha)
    print(f"checagens do repositório: {'ok' if not falhas else f'{len(falhas)} falha(s)'}")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()

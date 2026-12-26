# ADR-002: verificações determinísticas

## Contexto

Várias regras do enunciado dá para conferir por máquina. Regra conferida por máquina não
depende de revisão atenta nem de modelo.

## Decisão

| Regra | Ferramenta |
| --- | --- |
| A solução não importa `nimbus` | ruff (`banned-api`) e import-linter |
| Só o cliente MCP acessa o diretório | ruff, import-linter e busca por `diretorio.json` |
| Política pura; agente sem conectores | import-linter |
| `dados/`, `nimbus/`, `testes/` iguais à base | `testes_esteira/checagens.py` (git diff) |
| Nenhuma chave versionada | `checagens.py` (histórico e arquivos rastreados) |
| ADK com versão exata na série 2 | `checagens.py` (pyproject) |
| README com as três seções e trechos reais | `checagens.py` |
| Soma da política, e-mail, conferência do extraído | pytest |
| Passos 1 a 11 do fluxo, com reinício real | pytest com processos reais e dublê do modelo |
| Contrato e passos do fluxo por HTTP | coleção Bruno |
| Extração com o modelo real | `testes_esteira/eval_extracao.py` (precisa de chave) |

Tudo o que não precisa de chave roda em um comando: `./checar.sh`.

Biome, ultracite, GritQL, ESLint, tsc e knip não se aplicam: não há JavaScript no projeto além
das asserções da coleção Bruno.

## Consequências

O dublê do modelo testa o grafo, as garantias e o contrato, mas não diz nada sobre a qualidade
da extração. Essa parte só o eval com o Gemini e o fluxo com a chave confirmam.

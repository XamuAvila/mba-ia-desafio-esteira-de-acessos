# ADR-001: estrutura de pastas

## Contexto

O repositório base traz o mundo externo (`nimbus/`, `dados/`, `testes/`), que não muda. A
solução precisa de um lugar próprio, com fronteiras que um linter consiga cobrar.

## Decisão

```
esteira/
  config.py        variáveis de ambiente e caminhos
  api/             rotas, corpos do contrato e o uso do Runner
  agente/          o único agente e o esquema de saída
  diretorio/       cliente MCP, único ponto que fala com o diretório
  politica/        cálculo de acessos, módulo puro
  conectores/      um módulo por sistema e o cliente HTTP comum
  trilha/          repositório SQLite e plugin do ADK
  workflow/
    grafo.py       só as arestas
    nos/           um módulo por responsabilidade do grafo
testes_esteira/    testes e evals da solução, com o dublê do modelo
bruno/             coleção com o fluxo do avaliador
docs/adrs/         decisões
```

O conector de e-mail chama `correio.py` para não esconder o módulo `email` da biblioteca padrão.
Os testes ficam em `testes_esteira/` porque `testes/` é do repositório base e não pode mudar.

## Consequências

Cada garantia tem um lugar único: política em `politica/`, idempotência em `conectores/`,
aprovação e paralelismo em `workflow/`, trilha em `trilha/`. Os contratos do import-linter
(no `pyproject.toml`) falham quando uma dependência atravessa essas fronteiras.

# Esteira de acessos da Nimbus

Um pedido do RH em texto livre vira exatamente os acessos previstos em `dados/politica.json`,
criados uma única vez, com aprovação do gestor para o que é sensível. API em FastAPI,
workflow em Google ADK 2.17.1 e um agente Gemini que só lê o pedido.

## Arquitetura

```mermaid
flowchart TD
    START --> receber --> interpretar_pedido["interpretar_pedido (agente)"] --> conferir
    conferir -- repetir --> interpretar_pedido
    conferir -- perguntar --> perguntar_rh -.pausa.-> receber
    conferir -- admissao --> aplicar_politica
    aplicar_politica --> criar_email & criar_github & criar_chat & criar_nuvem & pedir_aprovacao
    pedir_aprovacao -.pausa.-> criar_sensiveis
    criar_email & criar_github & criar_chat & criar_nuvem & criar_sensiveis --> juntar_admissao
    juntar_admissao --> concluir
    conferir -- desligamento --> levantar_acessos
    levantar_acessos --> revogar_email & revogar_github & revogar_chat & revogar_nuvem
    revogar_email & revogar_github & revogar_chat & revogar_nuvem --> juntar_desligamento --> concluir
```

### O agente

`interpretar_pedido` (`esteira/agente/pedido.py`) é o único ponto que usa modelo. Tem
`output_schema` (tipo, pessoa, time, cargo, nível), nenhuma ferramenta e
`include_contents="none"`: cada leitura recebe só a conversa do pedido. Sem ferramentas porque a
conferência no diretório é determinística e porque modelos pequenos erram depois de chamar uma
ferramenta. O agente copia o que o RH escreveu; quem valida é o código.

### Os nós

| Nó | O que faz | Por que assim |
| --- | --- | --- |
| `receber` | acumula o pedido e as respostas do RH | o agente relê a conversa inteira a cada volta |
| `conferir` | confere o extraído com o diretório pelo MCP e roteia | decidir o que falta é regra, não opinião do modelo |
| `perguntar_rh` | `RequestInput` com a pergunta | pausa o fluxo sem criar nada |
| `aplicar_politica` | soma `todos`, time e nível e separa os sensíveis | código puro sobre `dados/politica.json` |
| `criar_<sistema>` | cria os acessos comuns daquele sistema | um ramo por sistema, com repetição própria |
| `pedir_aprovacao` | `RequestInput` para o gestor do time | é um ramo à parte: os outros não esperam por ele |
| `criar_sensiveis` | cria os sensíveis se o gestor aprovou | único caminho que cria acesso sensível |
| `levantar_acessos` | lista o que a pessoa tem nos quatro sistemas | guarda a lista antes de revogar |
| `revogar_<sistema>` | revoga a lista daquele sistema | um ramo por sistema, com repetição própria |
| `juntar_*` | `JoinNode` | o pedido só conclui quando todos os ramos terminam |
| `concluir` | marca o pedido como concluído | único nó que escreve essa situação |

### Ao redor do grafo

- **API** (`esteira/api/`): o `Runner` executa o `App` sobre `SqliteSessionService`
  (`var/sessoes.db`). A pendência aberta é lida dos eventos da sessão, por isso sobrevive ao
  reinício. A resposta volta como o ADK espera de um cliente: uma `FunctionResponse` de
  `adk_request_input` com o id da pausa.
- **Diretório** (`esteira/diretorio/cliente.py`): único módulo que fala MCP.
- **Trilha** (`esteira/trilha/`): um plugin do ADK grava pedido, extração, perguntas, respostas
  e decisão; cada conector grava as próprias chamadas. Fica em `var/trilha.db`.

### O que o ADK faz e vale saber

- A saída de um agente não chega ao plugin como saída de nó. Por isso o agente usa `output_key`
  e o plugin lê o `state_delta` dos eventos.
- Um nó que espera resposta humana pausa só o próprio ramo; na retomada, os nós concluídos são
  reconstruídos a partir dos eventos, sem executar de novo.
- A contagem de tentativas do `RetryConfig` não é persistida entre retomadas, e o ADK registra
  um traceback no log a cada tentativa que falha, mesmo quando a seguinte dá certo.
- Se um sistema continuar fora depois de todas as tentativas (cerca de um minuto), ou se o
  modelo falhar, o pedido fica com situação `falhou` e o erro aparece na trilha.

As decisões de organização e de verificação estão em [docs/adrs/](docs/adrs/).

## Garantias

### 1. Quem decide acesso é a política

Arquivo: `esteira/workflow/nos/provisionar.py`

```python
async def aplicar_politica(ctx):
    """Só time e nível, já conferidos, entram na conta. O modelo não participa."""
    pedido = ctx.state["pedido"]
    politica = acessos.carregar(config.POLITICA)
    previstos = acessos.calcular(politica, pedido["time"], pedido["nivel"])
    comuns, sensiveis = acessos.separar_sensiveis(politica, previstos)
    return Event(output=None, state={"acessos": {"comuns": comuns, "sensiveis": sensiveis}})
```

O nó recebe só `time` e `nivel`, ids que já passaram pelo diretório. O modelo não vê a política
e não tem como acrescentar nem remover acesso. Como time e nível mudam o resultado, eles também
precisam ter sido ditos pelo RH: um valor que o modelo deduziu (time "Dados" a partir de
"engenheira de dados", por exemplo) vira pergunta.

Arquivo: `esteira/workflow/nos/conferir.py`

```python
    dito = nome_do_time(extraido.time or "")
    if not dito or not time_citado(dito, falas):
        raise Faltando(f"Qual é o time de {nome}?")
```

### 2. Nada sensível sem o gestor

Arquivo: `esteira/workflow/nos/aprovacao.py`

```python
    yield RequestInput(
        message=f"{gestor['nome']}, aprova para {pessoa} os acessos sensíveis: {lista}?",
        payload={"tipo": "aprovacao", "gestor": gestor, "acessos": sensiveis},
    )

```

Arquivo: `esteira/workflow/nos/aprovacao.py`

```python
        aprovados = ctx.state["acessos"]["sensiveis"] if node_input.get("aprovado") is True else []
```

O único nó que cria acesso sensível é `criar_sensiveis`, depois da pausa, e só com
`aprovado` igual a `true` (a API exige booleano). Os acessos comuns estão em outros ramos e são
criados enquanto a decisão não chega. O modelo não participa da decisão.

### 3. Cada acesso acontece uma vez só

Cada sistema é tratado como ele se comporta: o e-mail responde 409 (conta como já existe), o
GitHub usa `PUT` idempotente, o chat é consultado antes e recebe `Idempotency-Key`
determinística, e a nuvem, que não tem chave, é consultada antes de cada criação, o que cobre o
caso de ela gravar e responder 504.

Arquivo: `esteira/conectores/chat.py`

```python
async def criar(api: Sistemas, email: str, recurso: str, pedido_id: str) -> None:
    if await listar(api, email, [recurso]):
        return
    await api.chamar(
        "chat",
        "POST",
        f"/chat/canais/{recurso}/membros",
        {201: "criado", 200: "ja_existia"},
        corpo={"email": email},
        cabecalhos={"Idempotency-Key": f"{pedido_id}:{recurso}:{email}"},
    )
```

Arquivo: `esteira/conectores/nuvem.py`

```python
async def criar(api: Sistemas, email: str, recurso: str, pedido_id: str) -> None:
    # Na nova tentativa este GET mostra o que um POST com erro já tinha gravado.
    if await listar(api, email, [recurso]):
        return
    await api.chamar(
        "nuvem",
        "POST",
        "/nuvem/papeis",
        {201: "criado"},
        corpo={"email": email, "papel": recurso},
    )
```

A repetição é do próprio ADK, por nó, e só para falha transitória (5xx ou sem resposta):

Arquivo: `esteira/workflow/nos/sistemas.py`

```python
REPETICAO = RetryConfig(
    max_attempts=15,
    initial_delay=0.5,
    max_delay=5.0,
    jitter=0,
    exceptions=[FalhaTransitoria],
)
```

Nada disso depende do modelo: são chamadas HTTP feitas pelo código.

### 4. Os quatro sistemas em paralelo

Arquivo: `esteira/workflow/grafo.py`

```python
            # Admissão: os quatro sistemas e o pedido de aprovação saem juntos.
            (politica, (*criar, pedir)),
            (pedir, sensiveis),
            ((*criar, sensiveis), juntar_admissao, fim),
```

O fan-out é uma aresta do grafo e a junção é um `JoinNode`: quem escalona é o ADK, não o
modelo. No registro, as escritas de sistemas diferentes têm intervalos sobrepostos.

### 5. Desligamento não deixa sobra

Arquivo: `esteira/workflow/nos/desligar.py`

```python
        recursos = acessos.todos_os_recursos(acessos.carregar(config.POLITICA))
        encontrados = []
        async with sistemas(ctx, trilha) as api:
            for sistema, conector in CONECTORES.items():
                possiveis = [a["recurso"] for a in recursos if a["sistema"] == sistema]
                for recurso in await conector.listar(api, ctx.state["email"], possiveis):
                    encontrados.append({"sistema": sistema, "recurso": recurso})
```

A lista vem de tudo que a política pode conceder (todos os times e canais de todos os blocos,
sensíveis incluídos), consultada nos sistemas, e sempre filtrada pelo e-mail da pessoa, que vem
do diretório. Cada ramo repete até o sistema voltar, e o `JoinNode` só libera a conclusão com os
quatro prontos.

## Como rodar

### Pré-requisitos

- Python 3.12 ou superior e [uv](https://docs.astral.sh/uv/)
- Chave do Google AI Studio
- Para a coleção Bruno: [Bruno CLI](https://docs.usebruno.com/bru-cli/overview) (`bru`)

### Variáveis do `.env`

```bash
cp .env.example .env
```

| Variável | Para que serve |
| --- | --- |
| `GOOGLE_API_KEY` | chave do Google AI Studio (obrigatória) |
| `MODELO_AGENTE` | modelo do agente; padrão `gemini-3.5-flash` |
| `ESTEIRA_PORTA` | porta da API; padrão `8000` |

No plano gratuito o limite é diário e por modelo: trocar `MODELO_AGENTE` permite desenvolver com
um e validar com outro. Cada leitura de pedido é uma chamada ao modelo.

### Subir

Na raiz do projeto, cada serviço em um terminal:

```bash
uv sync
uv run nimbus-sistemas                  # http://localhost:8100
uv run nimbus-diretorio                 # http://localhost:8765/mcp
uv run --env-file .env esteira-api      # http://localhost:8000
```

Exemplo:

```bash
curl -s -X POST http://localhost:8000/pedidos -H 'content-type: application/json' \
  -d '{"texto": "Admissão da Carla Mendes, engenheira de software plena no time de Risco."}'
```

As rotas seguem o contrato: `POST /pedidos`, `POST /pedidos/{id}/respostas`,
`GET /pedidos/{id}` e `GET /pedidos/{id}/trilha`. O estado fica em `var/`; apague a pasta para
começar do zero.

### Verificar

```bash
./checar.sh                  # lint, contratos, testes e Bruno, sem chave
cd bruno && bru run --env local   # o fluxo contra a API que estiver no ar
uv run --env-file .env python -m testes_esteira.eval_extracao   # extração com o modelo real
```

Os testes usam um dublê determinístico no lugar do modelo, que existe só em `testes_esteira/`.
A coleção Bruno assume os sistemas recém-subidos (ela começa com `POST /admin/reset`) e uma API
com `var/` limpo. Para o passo 7 à mão, pare a API com Ctrl+C depois de abrir o pedido do Tiago
e suba de novo com o mesmo comando antes de seguir.

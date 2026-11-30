# 0008. Fallback técnico para toda capacidade e modelo fraco só onde uma resposta pior ainda serve

- Status: aceita
- Data: 2026-11-30
- Nível: solução

## Contexto

Na v1, com `anthropic` em `error_500`, F2 e F3 responderam 500 após 3 chamadas (o SDK repete 2 vezes por padrão); com `anthropic` em `timeout`, a F2 ficou 30 s pendurada até o 504 da borda, porque o SDK espera até 600 s. Não havia alternativa para nenhuma capacidade.

Há duas perguntas diferentes:

1. **Fallback técnico**: o primário caiu; existe um destino *equivalente* em outro provider? Os modelos `large` dos dois providers dão a mesma saída para a mesma entrada. É uma decisão de infraestrutura.
2. **Modelo fraco**: nenhum `large` está disponível; uma resposta de um `mini` é melhor que nenhuma resposta *para quem consome esta feature*? É uma decisão de produto.

### Evidência: as quatro tarefas nos dois tamanhos

Chamadas diretas ao provider simulado (`large` e `mini` dos dois providers), mais a comparação nos 5.000 tickets de `data/tickets.jsonl`:

| tarefa | large | mini | diferença medida |
|---|---|---|---|
| `classify` | `{"category": "delivery", "priority": "high"}` em 1,09 s | idêntico, em 0,38 s | **0 de 5.000** tickets com classificação diferente |
| `suggest` | 2.424 caracteres (606 tokens), 15,95 s | 1.066 caracteres (267 tokens), 2,08 s | texto válido, no mesmo tom, **com menos da metade do conteúdo** |
| `topics` | 15 temas no lote de 150 tickets, 9,83 s | idêntico, em 2,71 s | **0 de 34** lotes do mês (5.000 tickets, lotes de 150) com saída diferente |
| `extract` | `"#605065"` para "nota fiscal 902341 ... pedido #605065" | `"#902341"`: pegou o número da **nota fiscal** | **1.533 de 5.000** tickets (30,7%) com saída diferente: 717 números de pedido errados e 953 produtos perdidos (`null`) |

## Opções consideradas

Para o modelo fraco, por feature: (a) responder com o `mini` ou (b) falhar explicitamente.

## Decisão

### Fallback técnico (todas as capacidades)

Primário → destino `large` equivalente no outro provider (ADR [0004](0004-capacidades-logicas.md)). No gateway:

- Retry apenas para falha transitória (`5xx` e `429`), com até 2 repetições e backoff exponencial (mínimo de 0,5 s, `retry_after`). Medido: intervalos de cerca de 0,7 s a 1,7 s entre as tentativas.
- Timeout **não** é repetido no mesmo destino (`TimeoutErrorRetries: 0`): um destino travado dificilmente responde na segunda vez, e repetir estouraria o orçamento de latência. Vai direto para o próximo destino.
- Erros que não são transitórios (400, 401) não são repetidos.

**Máximo de tentativas por destino: 3** (1 + 2 retries) no primário, 3 no fallback técnico e 3 no modelo fraco, onde existir. Com timeout, 1 tentativa por destino.

### Modelo fraco, por feature

#### F1 Classificar: aceita o mini

Quem consome é o cliente esperando a confirmação na tela, com uma saída de valores fixos. A classificação do mini foi idêntica em 100% dos 5.000 tickets. Falhar deixaria o cliente sem confirmação por um risco que a evidência não mostra. **Decisão: `helpdesk-classify-weak` = `gpt-fake-mini`.**

#### F2 Sugerir resposta: aceita o mini

Quem consome é um atendente humano que lê e edita antes de enviar. O mini entrega um texto correto, mais curto (1.066 contra 2.424 caracteres). Um rascunho menor que o atendente completa é melhor do que uma tela sem nada no meio de um incidente. **Decisão: `helpdesk-suggest-weak` = `claude-fake-mini`.**

#### F3 Relatório de temas: aceita o mini

Quem consome é um painel interno, sem urgência. A saída do mini foi idêntica à do large nos 34 lotes do mês, e o relatório é agregado (contagens), o que dilui erros pontuais. Falhar obrigaria a repetir um processamento de 34 lotes. **Decisão: `helpdesk-topics-weak` = `claude-fake-mini`.**

#### F4 Extrair dados do pedido: falha explicitamente

Quem consome é uma automação **sem revisão humana**, em que "um campo errado gera uma troca errada, que custa frete, estoque e cliente". O mini erra o pedido em 14,3% dos tickets (pega o número da nota fiscal, que tem o mesmo formato `#NNNNNN` e passa na validação) e perde o produto sempre. Um erro silencioso é pior que nenhuma resposta. **Decisão: sem modelo fraco.** Sem `large` disponível, a F4 responde **503** e a automação não processa a troca agora.

### Tabela resultante

| feature | sem o primário | sem nenhum `large` | sem nenhum modelo |
|---|---|---|---|
| F1 | 200 via `claude-fake-large` | 200 via `gpt-fake-mini` (mesma saída) | 503 em até 13 s |
| F2 | stream 200 via `gpt-fake-large` | stream 200 via `claude-fake-mini` (texto mais curto) | 503 antes do stream |
| F3 | `done` via `gpt-fake-large` | `done` via `claude-fake-mini` | `failed` com motivo em até 60 s |
| F4 | 200 via `claude-fake-large` | **503**, o mini nunca é chamado | 503 |

## Consequências

- A F4 fica indisponível quando os dois `large` caem, por decisão de produto: a automação de trocas para em vez de errar.
- No pior caso (três destinos em `error_500`), uma chamada faz 9 tentativas em cerca de 14 s. O timeout da aplicação de 13 s para F1/F4 pode encerrar a espera antes do fim da cadeia com 503 explícito.
- O modelo fraco também é mais barato (F2: US$ 0,0011 contra US$ 0,0092 por sugestão), mas a decisão não foi por custo: o mini só entra quando não há `large`.
- O streaming só tem fallback antes do primeiro trecho (ADR [0007](0007-modo-de-execucao-por-feature.md)).

## Evidência

- `gateway/config.yaml`: `router_settings.retry_policy` e `fallbacks` (`helpdesk-extract` só tem `-alt`).
- `tests/acceptance/test_resilience.py`: primário de cada feature em `error_500` (no máximo 3 tentativas e depois sucesso no outro provider); os dois `large` em `error_500` para cada feature.
- `/admin/calls` com os dois `large` em `error_500` na F4: 3 × `gpt-fake-large` 500, 3 × `claude-fake-large` 500, nenhum `*-mini`.

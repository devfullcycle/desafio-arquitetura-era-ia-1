# Plano de refatoração: de `v1-coupled` a `v2-decoupled`

Este documento é vivo: a seção 1 é o plano como foi escrito **antes** de mexer em qualquer linha; as seções seguintes registram o piloto, a medição e as revisões que o contato com a realidade provocou. O plano original não foi reescrito depois, para que a revisão fique visível.

## 0. Ponto de partida medido

Medição de `v1-coupled` com `metrics/coupling.py` (régua do requisito 3), versionada em `metrics/results/v1-coupled.csv`:

| componente | Ca | Ce | I | A | D | leitura |
|---|---|---|---|---|---|---|
| classification | 1 | 3 | 0,75 | 0 | 0,25 | depende de `llm` e `config` concretos |
| config | 6 | 0 | 0 | 0 | **1,00** | zona de dor: todo mundo importa, e é o módulo mais volátil (chaves, URLs, modelos físicos) |
| extraction | 1 | 3 | 0,75 | 0 | 0,25 | idem `classification` |
| llm | 4 | 1 | 0,20 | 0 | **0,80** | zona de dor: os SDKs dos dois providers, concretos, e quatro features dependendo deles |
| main | 0 | 5 | 1 | 0 | 0 | ponto de composição |
| report | 1 | 4 | 0,80 | 0 | 0,20 | idem, mais `tickets` |
| schemas | 5 | 0 | 0 | 0 | **1,00** | zona de dor pela fórmula; tipos de valor do contrato HTTP |
| suggestion | 1 | 3 | 0,75 | 0 | 0,25 | idem `classification` |
| tickets | 1 | 1 | 0,50 | 0 | 0,50 | lê arquivo com caminho vindo de `config` |

Zona de dor (A < 0,5, I < 0,5 e D ≥ 0,5): `config`, `llm`, `schemas`.

O problema que a métrica aponta coincide com as dores do diagnóstico: o componente mais instável por natureza (provider, modelo, chave) é o mais estável pela estrutura (todo mundo depende dele). Trocar um modelo mexe em `config`, que tem Ca = 6; trocar um provider mexe em `llm`, que tem Ca = 4.

## 1. Plano original (antes do piloto)

### Componentes-alvo e estratégia

| alvo | problema | estratégia |
|---|---|---|
| `llm` | concreto, dois SDKs, chaves, Ca = 4 | **inverter a dependência**: criar `ports` com um `Protocol` de geração de texto por capacidade lógica; a implementação concreta vira um adaptador único que fala só com o gateway (formato OpenAI). As features passam a depender do `Protocol`, não do SDK |
| `config` | modelos físicos, chaves e URLs de provider | **esvaziar o volátil**: modelos físicos e chaves saem para o gateway; `config` fica só com nomes lógicos das capacidades, URL e chave do gateway |
| features (`classification`, `suggestion`, `extraction`, `report`) | importam `llm` e `config` | **compor em vez de importar**: recebem o gerador por parâmetro (injeção feita no `main`); passam a depender de `ports` e `schemas` |
| `tickets` | caminho do arquivo vindo de `config` | manter, recebendo o caminho do `config` |
| `schemas` | zona de dor pela fórmula | não mexer; candidato a "estável por natureza" no ADR da métrica (são o contrato HTTP fixo do helpdesk) |

### Critério de pronto (v2-decoupled)

1. `pytest tests/characterization` passa **sem alteração** na suíte (`git diff v1-coupled -- tests/characterization/` vazio).
2. `grep -rE "gpt-fake|claude-fake" app/` e `grep -rE "FAKE_OPENAI_KEY|FAKE_ANTHROPIC_KEY|sk-fake-openai|sk-ant-fake" app/` vazios; o serviço `app` não recebe as chaves dos providers.
3. Toda chamada a modelo aparece em `/admin/calls` vinda do gateway, com modelo `large` (o comportamento não pode mudar).
4. Métrica: nenhum componente na zona de dor, exceto os declarados como estáveis por natureza no ADR da métrica; o componente que chama o gateway é importado apenas pelo `main`.

### Sequência

1. Subir o gateway (LiteLLM + Postgres) com nomes lógicos e chave virtual da aplicação.
2. **Piloto**: `llm` → `ports` + adaptador do gateway, migrando **só a `classification`**. Medir antes e depois.
3. Revisar o plano com o que o piloto mostrar.
4. Escalar para as outras três features com o agente, aceitando cada passo só com suíte verde e métrica melhor ou igual.
5. Medir, versionar `metrics/results/v2-decoupled.*`, marcar a tag.

## 2. Piloto: `llm` → `ports` + `adapters.gateway`, só na `classification`

Executado conforme o plano original: criado `ports.LanguageModel` (`Protocol`), criado `adapters/gateway.py` (cliente único do gateway, nomes lógicos, `max_retries=0`), `config` reduzido a nomes lógicos e dados do gateway, `classification` recebendo o `LanguageModel` por parâmetro. As outras três features continuaram em `llm`.

Medição antes e depois do piloto (mesmo script, mesma régua):

| componente | antes (v1) Ca/Ce · I · A · D | depois do piloto Ca/Ce · I · A · D |
|---|---|---|
| classification | 1/3 · 0,75 · 0 · 0,25 | 1/3 · 0,75 · 0 · 0,25 |
| config | 6/0 · 0 · 0 · **1,00** | **7**/0 · 0 · 0 · **1,00** |
| llm | 4/1 · 0,20 · 0 · **0,80** | 3/1 · 0,25 · 0 · **0,75** |
| ports | — | 1/0 · 0 · 1,00 · 0 |
| adapters.gateway | — | 1/0 · 0 · 0 · **1,00** |

O que o piloto mostrou:

1. **`config` piorou** (Ca 6 → 7). Tirar os valores voláteis de lá não mudou a estrutura: a `classification` trocou `llm` por `ports`, mas continuou importando `config` (Ce = 3, igual à v1). O acoplamento com a configuração continuava espalhado pelas features.
2. **`adapters.gateway` nasceu na zona de dor** (D = 1,00), e ele é justamente o componente que não pode ser exceção. Ao olhar por que, apareceu um defeito real, não só numérico: o adaptador deixava as exceções do SDK `openai` vazarem para as features. A feature continuava acoplada ao SDK pelo tipo de erro que precisaria tratar (e o requisito 6 vai exigir que as features reajam a "capacidade indisponível").

## 3. Revisão do plano

| item | plano original | revisão | motivo |
|---|---|---|---|
| `config` | manter, só com nomes lógicos | **remover**. A leitura do ambiente (URL e chave do gateway, timeout, caminho dos tickets) vai para o ponto de composição (`main`, classe `Settings` validada no boot), que injeta os valores nos adaptadores. O nome lógico de cada capacidade vira constante da própria feature (`CAPABILITY`) | o piloto mostrou que um módulo de configuração importado por todos continua sendo o hub de Ca alto, mesmo sem nada volátil dentro. A feature precisa saber *qual capacidade* pede (conhecimento de negócio), não *onde* fica o gateway |
| erros | não previsto | `ports` passa a definir `ModelUnavailableError`; `adapters.gateway` traduz `openai.OpenAIError` para ele | fechar o vazamento do SDK; é a tradução que um adaptador deve fazer |
| `tickets` | manter, com caminho vindo de `config` | vira `adapters.tickets.JsonlTicketSource`, que implementa `ports.TicketSource`; `report` recebe a fonte por parâmetro | sem `config`, o caminho é injetado; e o `report` deixa de conhecer o arquivo concreto |
| adaptadores | conformidade estrutural (duck typing) | os adaptadores herdam explicitamente do `Protocol` que implementam | a conformidade passa a ser verificada no ponto de definição, não só no uso; a dependência adaptador → porta é a seta correta da inversão |

O cuidado aqui foi não desenhar o código em função da fórmula. Cada mudança acima tem um motivo de design (vazamento de SDK, hub de configuração, conformidade explícita); a métrica apontou onde olhar.

## 4. Handoff para o agente de IA

**Agente:** Claude Code (Claude Opus 5.5), operando no repositório com acesso a shell e ao compose em execução.

**O que foi entregue ao agente:**

- o enunciado do desafio e as restrições (não tocar em `provider-fake/`, `edge/`, `data/`; nada de modelo físico nem chave de provider em `app/`);
- este plano, com a revisão acima, como especificação dos componentes-alvo;
- os juízes: a suíte `tests/characterization/` (que o agente **não podia alterar**) e o script `metrics/coupling.py` com a régua fixa;
- o comando de aceite de cada passo: `docker compose up -d --build --wait && pytest tests/characterization -q && python metrics/coupling.py app/helpdesk <nome>`.

**Como a métrica e os testes decidiram:**

| passo do agente | testes | métrica | decisão |
|---|---|---|---|
| piloto como planejado (`config` com nomes lógicos) | verdes | `config` D = 1,00 com Ca 7; `adapters.gateway` D = 1,00 | **rejeitado como estado final**: originou a revisão da seção 3 |
| primeira tentativa de aplicar a revisão | não rodaram: o `git rm` de `config.py` falhou (arquivo com alterações do piloto) e a cadeia de comandos parou no meio, deixando `ports.py` antigo, `llm.py` e `config.py` ainda no disco | a medição denunciou o estado inconsistente: `config` e `llm` ainda listados, `ports` com A = 1,00 (só uma classe) | **rejeitado**; arquivos legados removidos e `ports.py` reescrito |
| revisão aplicada às quatro features | 21/21 verdes, sem alteração da suíte (`git diff v1-coupled -- tests/characterization/` vazio) | só `schemas` na zona de dor (exceção a declarar) | **aceito** |
| verificação de restrições | `grep` de modelos físicos e chaves em `app/` vazio; `docker compose config` do app sem chaves; `/admin/calls` só com `*-large` | — | **aceito** → tag `v2-decoupled` |

## 5. Resultado em `v2-decoupled`

| componente | Ca | Ce | I | A | D |
|---|---|---|---|---|---|
| adapters.gateway | 1 | 1 | 0,50 | 0 | 0,50 |
| adapters.tickets | 1 | 1 | 0,50 | 0 | 0,50 |
| classification | 1 | 2 | 0,67 | 0 | 0,33 |
| extraction | 1 | 2 | 0,67 | 0 | 0,33 |
| main | 0 | 7 | 1,00 | 0 | 0 |
| ports | 6 | 0 | 0 | 0,67 | 0,33 |
| report | 1 | 2 | 0,67 | 0 | 0,33 |
| schemas | 5 | 0 | 0 | 0 | 1,00 |
| suggestion | 1 | 2 | 0,67 | 0 | 0,33 |

Critério de pronto atingido: suíte inalterada e verde; nenhum nome físico nem chave de provider em `app/`; o cliente do gateway vive só em `adapters.gateway`, importado só pelo `main`; o único componente na zona de dor é `schemas`, declarado como estável por natureza no ADR da métrica (contrato HTTP fixo pelo enunciado: "as quatro features são fixas no que recebem e no resultado que produzem").

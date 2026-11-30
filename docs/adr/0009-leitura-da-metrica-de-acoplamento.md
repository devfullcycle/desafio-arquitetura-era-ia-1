# 0009. Ler a métrica de acoplamento pela Main Sequence e declarar `schemas` como estável por natureza

- Status: aceita
- Data: 2026-11-30
- Nível: software

## Contexto

A refatoração usa a métrica do módulo 02 (Ca, Ce, I, A, D por componente, em `metrics/coupling.py`) como critério de pronto. A régua é fixa (requisito 3), e a fórmula coloca na zona de dor (A < 0,5, I < 0,5 e D ≥ 0,5) qualquer módulo concreto do qual muitos dependem, inclusive os que quase nunca mudam.

Medições:

| componente | v1-coupled (Ca/Ce · D) | v2-decoupled | main |
|---|---|---|---|
| config | 6/0 · **1,00** | removido | removido |
| llm | 4/1 · **0,80** | removido (`adapters.gateway`) | removido |
| schemas | 5/0 · **1,00** | 5/0 · **1,00** | 7/0 · **1,00** |
| tickets | 1/1 · 0,50 | `adapters.tickets` 1/1 · 0,50 | 1/1 · 0,50 |
| adapters.gateway | — | 1/1 · 0,50 | 1/1 · 0,50 |
| ports | — | 6/0 · 0,33 (A = 0,67) | 8/1 · 0,14 (A = 0,75) |
| features (4) | 1/3 ou 1/4 · 0,20–0,25 | 1/2 · 0,33 | 1/2 · 0,33 |

## Opções consideradas

1. Tratar todo ponto na zona de dor como defeito e eliminá-lo.
2. Aceitar exceções sem critério.
3. Aceitar como exceção apenas componentes concretos que quase nunca mudam, com justificativa, e nunca o componente que chama o gateway nem os das features.

## Decisão

Opção 3. A leitura:

- **`config` e `llm` (zona de dor na v1)** eram o problema real: concentravam o que mais muda (modelo, provider, chave) no que mais tinha dependentes. Saíram da aplicação: o volátil foi para o gateway (ADR [0003](0003-litellm-como-ai-gateway.md)), a dependência foi invertida para `ports` (A alto, I baixo, perto da Main Sequence) e a configuração passou a ser injetada pelo `main`.
- **Features** foram de Ce 3–4 (dependiam de `llm` e `config` concretos) para Ce 2 (`ports` e `schemas`), com Ca 1 (só o `main`).
- **Adaptadores** (`gateway`, `tickets`, `jobs`) ficam com I ≥ 0,5: dependem da porta que implementam e só o `main` os importa.
- **`main`** tem I = 1: é o ponto de composição, o lugar certo para o componente mais instável.

**Exceção declarada: `schemas`** (I = 0, A = 0, D = 1,00). São modelos de valor pydantic do contrato HTTP das quatro features, que o enunciado fixa ("as quatro features são fixas no que recebem e no resultado que produzem"), mais o estado do `Job`, que segue o contrato do padrão Asynchronous Request-Reply. Não têm comportamento nem dependências internas; torná-los abstratos (Protocols de DTO) aumentaria A sem nenhum ganho de substituibilidade. Muitos dependentes de algo que não muda é estabilidade boa, não dor.

Nenhuma decisão foi tomada só para mover um ponto no gráfico. Cada mudança estrutural tem um motivo de design registrado em `docs/refactoring-plan.md`, seção 3.

## Consequências

- Se `schemas` passar a mudar com frequência (ex.: contrato versionado), a exceção deixa de valer e o ADR deve ser revisto.
- O script trata `__init__.py` como fora da régua, e `Protocol`/`ABC` como abstratos, inclusive por subscript (`Protocol[T]`) e atributo (`abc.ABC`); exceções e dataclasses contam como classes concretas.

## Evidência

- `metrics/results/{v1-coupled,v2-decoupled,main}.csv` e `.png`.
- `python metrics/coupling.py <checkout-da-v1>/app/helpdesk v1-coupled` reproduz o CSV versionado.
- `tests/metrics/test_coupling.py`: régua verificada com pacotes sintéticos (import relativo, absoluto, subpasta, Protocol/ABC, arredondamento).

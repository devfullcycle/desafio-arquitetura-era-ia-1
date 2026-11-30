# 0010. Isolar a chamada ao gateway num único adaptador atrás de portas, montado só no ponto de composição

- Status: aceita
- Data: 2026-11-30
- Nível: software

## Contexto

Na v1, as quatro features importavam `llm` (os dois SDKs) e `config` (modelos e chaves). Qualquer mudança de provider tocava todas elas. No piloto da refatoração, o primeiro adaptador do gateway ainda deixava as exceções do SDK `openai` vazarem para as features, que precisariam conhecê-las para reagir a uma indisponibilidade.

## Opções consideradas

1. Cada feature com o seu cliente do gateway.
2. Um módulo utilitário concreto (`llm.py`) importado pelas features, como na v1, só que apontando para o gateway.
3. Portas (`typing.Protocol`) em `ports.py`, um adaptador concreto por tecnologia em `adapters/`, e injeção dos adaptadores nas features pelo `main`.

## Decisão

Opção 3:

- `helpdesk/ports.py`: `LanguageModel` (`complete`, `stream`), `TicketSource`, `JobRunner` e o erro do contrato `ModelUnavailableError`.
- `helpdesk/adapters/gateway.py`: **o único componente que chama o gateway** (SDK `openai`, `max_retries=0`). Traduz qualquer `openai.OpenAIError` (status, timeout, erro no meio do stream) para `ModelUnavailableError`.
- Features (`classification`, `suggestion`, `extraction`, `report`) dependem só de `ports` e `schemas` e recebem o `LanguageModel` por parâmetro. Nenhuma importa `adapters`.
- `main.py` é o ponto de composição: lê e valida o ambiente (`Settings`), monta os adaptadores, injeta nas features e converte `ModelUnavailableError` no contrato HTTP (503, evento `error`, job `failed`).

A opção 2 repetiria a dependência concreta das features (D = 0,80 do `llm` na v1). A opção 1 espalharia credencial e configuração do gateway por quatro lugares.

## Consequências

- Trocar o gateway, ou o protocolo com ele, mexe em um arquivo.
- Features são testáveis sem rede, com um `LanguageModel` falso (`tests/unit/`).
- Mais um nível de indireção: para entender uma chamada, lê-se feature → porta → adaptador.

## Evidência

- `grep -rn "adapters" app/helpdesk --include=*.py`: só `main.py` importa `adapters`.
- `grep -rln "import openai\|from openai" app/helpdesk`: só `adapters/gateway.py`.
- `metrics/results/main.csv`: `adapters.gateway` com Ca = 1 (só o `main`).

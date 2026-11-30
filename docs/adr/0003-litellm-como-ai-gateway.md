# 0003. Usar o LiteLLM Proxy como AI Gateway entre a aplicação e os providers

- Status: aceita
- Data: 2026-11-30
- Nível: solução

## Contexto

Na v1, a aplicação dependia de detalhes concretos e voláteis dos providers: dois SDKs, dois formatos de API, nomes de modelo físico, credenciais (`app/helpdesk/llm.py` e `config.py` da tag `v1-coupled`). A métrica confirmou: `llm` com D = 0,80 e `config` com D = 1,00, ambos na zona de dor. Trocar o modelo exigiu editar código e reconstruir a imagem (21 s de rebuild; um simples restart manteve o modelo antigo).

O desafio exige um gateway self-hosted no compose, com nomes lógicos, chaves virtuais, orçamento, limite de requisições, timeout, retry e fallback.

## Opções consideradas

1. Biblioteca de roteamento dentro da aplicação (ex.: um router no próprio código Python).
2. Gateway próprio (FastAPI/nginx) escrito para o desafio.
3. LiteLLM Proxy self-hosted (`ghcr.io/berriai/litellm:v1.102.1`, a versão testada com o provider simulado).

## Decisão

Opção 3, como serviço `gateway` no compose, com a configuração versionada em `gateway/`. A aplicação fala com ele no formato OpenAI (um único SDK, `openai`, com `max_retries=0`), pedindo capacidades lógicas.

A opção 1 mantém credenciais e modelos dentro da aplicação, que é o acoplamento que se quer remover. A opção 2 exigiria implementar orçamento, rate limit, preço por token e fallback, que o LiteLLM já entrega.

Onde mora cada mecanismo:

| mecanismo | onde | configuração |
|---|---|---|
| credenciais dos providers | gateway | `gateway/config.yaml` (`os.environ/FAKE_*`) |
| nome lógico → modelo físico | gateway | `gateway/config.yaml`, `model_list` |
| timeout por tentativa | gateway | `timeout` / `stream_timeout` por destino |
| retry com backoff | gateway | `router_settings.retry_policy`, `retry_after` |
| fallback técnico e modelo fraco | gateway | `router_settings.fallbacks` |
| orçamento e limite de requisições | gateway | `gateway/keys.yaml` |
| timeout total da operação | aplicação | `TIMEOUT_SECONDS` em cada feature |
| erro explícito (503, evento `error`, job `failed`) | aplicação | `app/helpdesk/main.py`, `adapters/jobs.py` |

Retry só existe no gateway. O SDK da aplicação tem `max_retries=0`, porque os retries configurados em mais de uma camada se multiplicam (os SDKs fazem 2 retries por padrão, medido no diagnóstico: 3 chamadas para cada falha 500).

## Consequências

- Trocar modelo, provider ou credencial é alterar `gateway/config.yaml` e reiniciar só o gateway.
- O gateway passa a ser um ponto único de falha. Se ele estiver fora, as features respondem com erro explícito (503 ou `failed`), não com 504 da borda: a aplicação tem timeout próprio. Sem HA no escopo do desafio.
- Limitações reais do LiteLLM encontradas e como foram tratadas:
  - Chaves virtuais e orçamento exigem banco: Postgres no compose (ADR [0006](0006-postgres-para-o-estado-do-gateway.md)).
  - Não conhece o preço dos modelos simulados (custo zero, orçamento nunca estoura): preços declarados por destino em `input_cost_per_token`/`output_cost_per_token`.
  - Não cria chaves a partir de arquivo: `gateway/bootstrap_keys.py` roda no entrypoint e reconcilia as chaves de `gateway/keys.yaml` pela API de administração, sem passo manual. O healthcheck só fica verde depois disso.
  - Fallback em streaming só acontece antes do primeiro chunk. Depois que o texto começou a sair, a falha chega como erro dentro do stream, e a aplicação a converte no evento `error` do contrato (ADR [0007](0007-modo-de-execucao-por-feature.md)).
  - O gasto da chave persiste no banco: o roteiro de governança zera o gasto da chave de demonstração antes de começar (`/key/update` com `spend: 0`), para ser repetível.
  - Cooldown de destinos desligado (`disable_cooldowns: true`): é um circuit breaker implícito, fora de escopo, e tornaria o destino escolhido dependente do histórico de falhas.

## Evidência

- Troca de modelo: README, seção "Troca de modelo" (`/admin/calls` mostra o novo modelo; `StartedAt` do container `app` não muda).
- `tests/acceptance/test_resilience.py` e `tests/acceptance/test_governance.py`.

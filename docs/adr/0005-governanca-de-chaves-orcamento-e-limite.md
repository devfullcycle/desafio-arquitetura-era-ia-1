# 0005. Governar o acesso com chaves virtuais do gateway, com orçamento e limite de requisições

- Status: aceita
- Data: 2026-11-30
- Nível: solução

## Contexto

Na v1 a aplicação usava as chaves dos providers, sem nenhum limite: qualquer bug (um loop, um relatório repetido) virava fatura. O ADR [0002](0002-teto-mensal-de-gasto-com-ia.md) definiu um teto mensal, que precisa de um mecanismo que o aplique **antes** de a chamada chegar ao provider. O desafio exige ao menos uma chave com orçamento e uma com limite de requisições, criadas sem passo manual.

## Opções consideradas

1. Contar gasto e requisições na aplicação.
2. Chaves virtuais do gateway, declaradas em arquivo versionado e criadas automaticamente na subida.

## Decisão

Opção 2. As chaves vivem em `gateway/keys.yaml` e são reconciliadas por `gateway/bootstrap_keys.py` no entrypoint do gateway (cria se não existe, atualiza os limites se existe):

| chave (alias) | valor | uso | orçamento | limite de requisições |
|---|---|---|---|---|
| `helpdesk-app` | `HELPDESK_GATEWAY_KEY` (`.env`) | a aplicação | US$ 150 a cada 30 dias | 600 req/min |
| `governance-demo-budget` | `sk-demo-budget-0001` | roteiro de governança | US$ 0,0001 | — |
| `governance-demo-rpm` | `sk-demo-rpm-0001` | roteiro de governança | — | 2 req/min |

O custo só é calculado porque os preços do `provider-fake/README.md` estão declarados por destino no `gateway/config.yaml`; sem isso o LiteLLM calcula custo zero.

O limite de 600 req/min da aplicação fica bem acima do pico medido (o relatório do mês faz 34 chamadas, 4 em paralelo) e protege contra laço descontrolado. Contar na aplicação (opção 1) não protege contra um segundo cliente usando a mesma credencial e duplica o que o gateway já faz.

As chaves de demonstração existem para que o avaliador provoque as recusas sem esperar um mês de uso: o mecanismo é o mesmo da chave da aplicação.

## Consequências

- Recusas (429 `budget_exceeded` e 429 de limite de requisições) acontecem no gateway e não geram chamada ao provider.
- A master key (`LITELLM_MASTER_KEY`) existe só no gateway e no `.env`; a aplicação nunca a recebe.
- O gasto persiste no Postgres do gateway: estourado o orçamento de demonstração, ele continua estourado até o reset (o roteiro zera antes de começar).

## Evidência

- README, seção "Roteiro de governança": a contagem de `/admin/calls` não aumenta nas requisições recusadas.
- `tests/acceptance/test_governance.py`.

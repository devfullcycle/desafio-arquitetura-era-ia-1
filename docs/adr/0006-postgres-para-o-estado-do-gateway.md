# 0006. Adicionar um Postgres dedicado ao gateway

- Status: aceita
- Data: 2026-11-30
- Nível: solução

## Contexto

O requisito 5 exige chaves virtuais com orçamento e limite de requisições. No LiteLLM, chaves virtuais, gasto acumulado e orçamento só existem com banco de dados (`DATABASE_URL`); sem banco, só existe a master key. Toda peça a mais no compose precisa ser justificada por um requisito.

## Opções consideradas

1. Sem banco, implementando orçamento e limite na aplicação.
2. Postgres dedicado ao gateway, no compose (`gateway-db`, `postgres:16-alpine`).
3. Postgres compartilhado com a aplicação.

## Decisão

Opção 2. O `gateway-db` existe só para o estado do gateway (chaves, gasto, orçamento), sem porta exposta ao host. A aplicação não usa banco: o estado das tarefas assíncronas da F3 fica em memória (ADR [0007](0007-modo-de-execucao-por-feature.md)), porque sobreviver a reinício está fora de escopo.

A opção 1 espalharia governança pela aplicação, contra o ADR [0003](0003-litellm-como-ai-gateway.md). A opção 3 criaria acoplamento entre a aplicação e o esquema interno do gateway.

## Consequências

- Um serviço a mais para operar; a subida do gateway espera o `pg_isready`.
- O banco não tem volume nomeado: `docker compose down` apaga gastos e chaves, que são recriadas pelo bootstrap na próxima subida. Em produção, isso exigiria volume persistente e backup.

## Evidência

- `compose.yaml`: serviço `gateway-db` e `DATABASE_URL` do `gateway`.
- `docker compose logs gateway | grep key_reconciled`: chaves criadas na subida.

# 0004. Expor à aplicação capacidades lógicas, uma por feature, mapeadas para modelos físicos no gateway

- Status: aceita
- Data: 2026-11-30
- Nível: solução

## Contexto

Na v1 o nome do modelo físico estava no código (`CLASSIFICATION_MODEL = "gpt-fake-large"` em `config.py`), e trocar exigia deploy. As quatro features têm necessidades diferentes de latência, qualidade e custo, e cada uma pode precisar de um modelo diferente no futuro, sem afetar as outras.

## Opções consideradas

1. Um nome lógico por tamanho de modelo (`helpdesk-large`, `helpdesk-small`), compartilhado entre features.
2. Um nome lógico por feature (capacidade), com o mapeamento para o modelo físico só no gateway.

## Decisão

Opção 2. A aplicação conhece só quatro nomes, cada um constante `CAPABILITY` da própria feature:

| capacidade | feature | primário | fallback técnico (`-alt`) | modelo fraco (`-weak`) |
|---|---|---|---|---|
| `helpdesk-classify` | F1 | `openai/gpt-fake-large` | `anthropic/claude-fake-large` | `openai/gpt-fake-mini` |
| `helpdesk-suggest` | F2 | `anthropic/claude-fake-large` | `openai/gpt-fake-large` | `anthropic/claude-fake-mini` |
| `helpdesk-topics` | F3 | `anthropic/claude-fake-large` | `openai/gpt-fake-large` | `anthropic/claude-fake-mini` |
| `helpdesk-extract` | F4 | `openai/gpt-fake-large` | `anthropic/claude-fake-large` | nenhum (ADR [0008](0008-politica-de-fallback.md)) |

Os primários mantêm os providers da v1, para que a v2 não mudasse comportamento nem custo. Os nomes `-alt` e `-weak` são internos ao gateway (destinos da cadeia de fallback); a chave da aplicação só tem permissão para os quatro nomes primários.

Com a opção 1, baratear só a F2 mudaria também a F1, e a política de modelo fraco, que é por feature, não teria onde morar.

## Consequências

- Cada feature pode trocar de modelo de forma independente, por configuração.
- São 11 destinos para manter no `gateway/config.yaml`, com preço declarado em cada um.
- O nome da capacidade é a única coisa da IA que a feature conhece: é conhecimento de negócio ("preciso classificar"), não de infraestrutura.

## Evidência

- `grep -rE "gpt-fake|claude-fake" app/` não retorna nada.
- `gateway/keys.yaml`: `models` da chave `helpdesk-app`.
- `/admin/calls` depois de cada feature mostra o modelo físico da tabela acima.

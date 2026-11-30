# 0001. Aceitar providers de IA somente atrás do gateway corporativo, com dois providers por capacidade

- Status: aceita
- Data: 2026-11-30
- Nível: corporativa

## Contexto

Na v1, cada feature escolheu o seu provider ("funcionou melhor no teste"): F1 e F4 na OpenAI, F2 e F3 na Anthropic, com as chaves no ambiente da aplicação. Na instabilidade da Anthropic reproduzida no diagnóstico (`anthropic` em `error_500`), F2 e F3 pararam enquanto F1 e F4 seguiam: "metade do helpdesk parou junto". Nenhuma capacidade tinha alternativa, e a decisão de qual provider usar estava espalhada pelo código, sem dono.

Isso é uma decisão de empresa, não de um time: define com quem a loja tem contrato, onde ficam as credenciais e qual risco de dependência de fornecedor é aceitável.

## Opções consideradas

1. Cada time escolhe livremente o provider, como na v1.
2. Padronizar um único provider para a empresa inteira.
3. Aceitar uma lista de providers homologados, acessados apenas por um gateway self-hosted, exigindo para cada capacidade um destino equivalente em pelo menos dois providers.

## Decisão

Opção 3. Os providers homologados são `openai` e `anthropic`. Nenhuma aplicação recebe credencial de provider; o acesso é só pelo gateway (ADR [0003](0003-litellm-como-ai-gateway.md)). Toda capacidade em produção precisa de um destino equivalente no outro provider, para que a queda de um fornecedor não derrube a capacidade.

Um único provider (opção 2) simplifica o contrato, mas transforma a instabilidade de um fornecedor em indisponibilidade total, exatamente a dor medida.

## Consequências

- A empresa mantém contrato e cota com dois fornecedores. Os modelos `large` dos dois são equivalentes (mesma saída para a mesma entrada, verificado no provider simulado), o que torna o fallback técnico viável sem mudar comportamento.
- Rotação de chave de provider vira operação do gateway, sem deploy de aplicação.
- Adicionar um terceiro provider passa por homologação e por configuração do gateway, nunca por código de aplicação.

## Evidência

- `grep -rE "FAKE_OPENAI_KEY|FAKE_ANTHROPIC_KEY|sk-fake-openai|sk-ant-fake" app/` não retorna nada.
- `docker compose config --format json` mostra o serviço `app` só com `GATEWAY_URL` e `GATEWAY_API_KEY`.
- `gateway/config.yaml`: cada capacidade tem `<capacidade>` e `<capacidade>-alt` em providers diferentes.

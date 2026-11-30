# 0002. Limitar o gasto mensal do helpdesk com IA a US$ 150

- Status: aceita
- Data: 2026-11-30
- Nível: corporativa

## Contexto

"Três meses depois, a conta chegou." Na v1 não havia nenhum limite de gasto, e o diagnóstico mostrou gasto sem retorno: o relatório do mês, depois do 504 da borda, continuou processando 34 lotes por mais de 5 minutos (222.114 tokens de entrada, cerca de US$ 0,85) sem ninguém para receber o resultado.

Consumo esperado, calculado com os preços do `provider-fake/README.md` e os 5.000 tickets de agosto (média de 45,5 tokens de entrada por chamada de ticket):

| uso | custo unitário | volume/mês | custo/mês |
|---|---|---|---|
| F1 classificar (gpt-fake-large, 11 tokens de saída) | US$ 0,00022 | 5.000 | US$ 1,10 |
| F4 extrair (gpt-fake-large, 11 tokens de saída) | US$ 0,00022 | 5.000 | US$ 1,10 |
| F2 sugerir (claude-fake-large, 606 tokens de saída) | US$ 0,00923 | 5.000 | US$ 46,15 |
| F3 relatório do mês (34 lotes, medido) | US$ 0,85 | 1 | US$ 0,85 |
| **total** | | | **≈ US$ 49** |

## Opções consideradas

1. Sem teto; acompanhar a fatura do provider.
2. Teto igual ao consumo esperado (US$ 50).
3. Teto de US$ 150/mês (≈ 3× o esperado), aplicado na chave do helpdesk no gateway.

## Decisão

Opção 3. O helpdesk tem um teto de US$ 150 por mês, aplicado pelo gateway na chave virtual da aplicação (`max_budget: 150`, `budget_duration: 30d`, ver ADR [0005](0005-governanca-de-chaves-orcamento-e-limite.md)). A folga de 3× cobre regeração de sugestões pelo atendente, tentativas extras de retry e fallback e crescimento de volume; um teto igual ao consumo esperado (opção 2) pararia o helpdesk em qualquer mês um pouco acima da média.

## Consequências

- Estourar o teto faz o gateway recusar chamadas (429 `budget_exceeded`) antes de chegar ao provider: as features passam a responder como na indisponibilidade de modelo (F1/F4 503, F2 503, F3 `failed`). É um corte duro, consciente: o risco aceito é ficar sem IA no fim de um mês anômalo, em troca de nunca ter fatura sem limite.
- Mudar o teto é uma alteração em `gateway/keys.yaml` e um reinício do gateway, sem deploy.
- F2 é 94% do gasto: é onde uma futura otimização de custo deve olhar primeiro.

## Evidência

- `gateway/keys.yaml`, chave `helpdesk-app`.
- O mesmo mecanismo é demonstrado com orçamento minúsculo no roteiro de governança do README (chave `governance-demo-budget`).

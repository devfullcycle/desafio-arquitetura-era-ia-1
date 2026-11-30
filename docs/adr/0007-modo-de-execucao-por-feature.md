# 0007. Decidir o modo de execução de cada feature pelo contrato de uso

- Status: aceita
- Data: 2026-11-30
- Nível: solução

## Contexto

Na v1, as quatro features eram síncronas. O diagnóstico mediu o que isso custa:

- A borda (`edge/nginx.conf`) encerra com 504 quem passa **30 s sem enviar nenhum byte**. Esse é o orçamento de latência real, e ele não é nosso.
- Os modelos `large` têm 800 ms até o primeiro token e geram 40 tokens/s (`provider-fake/README.md`).
- F2 large: 606 tokens de saída, 15,95 s até o primeiro byte na v1.
- F3 do mês: 5.000 tickets ≈ 222 mil tokens; com contexto de 8.000 tokens são 34 lotes de 150 tickets, cada um com cerca de 9,8 s no large. Sequencial, são cerca de 330 s. Na v1: 504 aos 30,1 s, e a aplicação seguiu processando os 34 lotes por mais 5 minutos.

Perguntas da árvore de decisão: alguém está esperando agora? Cabe no orçamento de latência? É consumível aos poucos?

## Opções consideradas

Para cada feature: síncrono, streaming (SSE) ou Asynchronous Request-Reply (202 + polling).

## Decisão

### F1 Classificar ticket: síncrono

- **Alguém está esperando agora?** Sim: o cliente está na tela de abertura do ticket esperando a confirmação.
- **Cabe no orçamento de latência?** Sim: saída curta e de valores fixos (11 tokens), cerca de 1,1 s no large.
- **É consumível aos poucos?** Não: `{"category", "priority"}` só tem valor completo.

Síncrono com timeout explícito: o gateway limita cada tentativa a 3 s e a aplicação limita a operação a 13 s (`classification.TIMEOUT_SECONDS`), abaixo dos 15 s exigidos e dos 30 s da borda. Indisponibilidade de modelo vira **503** com `detail`.

### F2 Sugerir resposta: streaming (SSE)

- **Alguém está esperando agora?** Sim: o atendente está olhando a tela.
- **Cabe no orçamento de latência?** Não como resposta inteira: 16 s, perto dos 30 s da borda e muito acima da paciência de quem olha a tela.
- **É consumível aos poucos?** Sim: o atendente "começa a ler e editar assim que o texto aparece".

Streaming SSE (`text/event-stream`), no formato de Contratos sugeridos: `data: {"chunk"}` até `event: end`. O primeiro trecho chega em cerca de 0,8 s, e o fluxo contínuo de bytes também resolve a borda, que só corta após 30 s sem byte. Assíncrono resolveria a borda, mas não a experiência: o atendente continuaria esperando 16 s pelo texto inteiro.

Detalhes que fazem o streaming funcionar de verdade:

- `X-Accel-Buffering: no` na resposta: a borda é um nginx com buffer de proxy ligado (padrão) e não pode ser alterada; esse header desliga o buffer só para essa resposta.
- A aplicação espera o primeiro trecho antes de responder. Se a cadeia de fallback inteira falhar antes de qualquer texto, a resposta é **503** explícito. Depois do 200, uma falha vira `event: error` com `{"ticket_id", "message": "A geração foi interrompida"}`, e o stream termina.
- Timeout: o gateway troca de destino se não receber bytes em 3 s (`stream_timeout`); a aplicação desiste se ficar 20 s sem receber um trecho.

### F3 Relatório de temas: Asynchronous Request-Reply

- **Alguém está esperando agora?** Não: "ninguém fica esperando olhando para ele"; quem pede é um painel no navegador, **sem callback**.
- **Cabe no orçamento de latência?** Não: cerca de 330 s sequencial, 85 s com 4 lotes em paralelo, contra 30 s da borda.
- **É consumível aos poucos?** Não: o relatório só é útil consolidado (contagens somadas entre lotes).

Asynchronous Request-Reply com polling, porque o painel não expõe callback (webhook descartado):

- `POST /reports/topics` valida o período (422 síncrono) e responde **202** com `Location: /reports/topics/status/{id}` e `Retry-After: 5`, em milissegundos.
- `GET /reports/topics/status/{id}`: 200 com `{"state": "pending"|"running", "progress": "1800/5000"}`, ou `{"state": "failed", "reason": "..."}`; **303** com `Location: /reports/topics/{id}` quando termina.
- `GET /reports/topics/{id}`: 200 com o relatório no formato original.

Streaming foi descartado porque manteria a conexão do painel aberta por minutos para entregar um resultado que não é consumível aos poucos: resolveria a borda por acidente.

Execução: um executor em memória dentro da própria aplicação (`adapters/jobs.InMemoryJobRunner`, 2 tarefas simultâneas), com 4 lotes em paralelo por relatório e consolidação na ordem dos lotes (mesmo resultado da execução sequencial). Não há fila nem worker separados: sobreviver a reinício está fora de escopo, e cada serviço a mais exigiria operar estado distribuído sem requisito que o pague. A porta `ports.JobRunner` mantém a troca por fila possível sem tocar nas features.

Garantia de término: cada lote tem timeout de 15 s por destino no gateway (3 destinos) e de 50 s na aplicação; o primeiro lote que falha encerra a tarefa como `failed` com motivo, e os lotes pendentes são cancelados (não se paga por trabalho de uma tarefa que já falhou). Com os dois providers em `error_500`, a tarefa chega a `failed` em cerca de 15 s.

### F4 Extrair dados do pedido: síncrono

- **Alguém está esperando agora?** Sim: uma automação de troca e devolução, que precisa do resultado para seguir.
- **Cabe no orçamento de latência?** Sim: saída curta (11 tokens), cerca de 1,1 s.
- **É consumível aos poucos?** Não: um campo parcial é um campo errado.

Síncrono, com os mesmos timeouts da F1 (3 s por tentativa no gateway, 13 s na aplicação). Indisponibilidade vira **503** explícito, que a automação trata como "não processar agora".

## Consequências

- F2 e F3 mudaram de contrato depois da tag `v2-decoupled`: a suíte de caracterização da `main` foi atualizada para o novo formato (mesmo texto e mesmo relatório, nova forma de entrega). Nas tags, ela continua sendo o registro do comportamento antigo.
- F3 ganhou estado (tarefas em memória): um reinício da aplicação perde as tarefas em andamento e os resultados. O painel precisa pedir de novo. Aceito por estar fora de escopo.
- O processamento em paralelo da F3 multiplica por 4 a taxa de chamadas ao provider durante o relatório, dentro do limite de 600 req/min da chave.

## Evidência

- `tests/acceptance/test_flows.py`: F1 ≤ 3 s; F2 com primeiro trecho ≤ 1,5 s e antes da metade do tempo total; F3 com 202 ≤ 1 s e relatório com `total_tickets` 5000 e 34 chamadas `topics` em `/admin/calls`.
- `tests/acceptance/test_resilience.py`: evento `error` com `midstream_error`, F3 `failed` em até 60 s, F1 em até 15 s com o provider em `timeout`.

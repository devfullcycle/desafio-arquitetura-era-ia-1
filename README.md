# Helpdesk com IA: da integração frágil à arquitetura resiliente

Entrega do desafio do módulo **Arquitetura na Era da IA**. O enunciado continua no [repositório base](https://github.com/devfullcycle/desafio-arquitetura-era-ia-1).

| marco | o que é |
|---|---|
| tag `v1-coupled` | a aplicação como foi recebida + a suíte de caracterização |
| tag `v2-decoupled` | a aplicação refatorada, chamando os modelos só pelo AI Gateway, com o mesmo comportamento |
| branch `main` | versão final: resiliência e governança no gateway e o modo de execução de cada feature decidido |

## Visão geral

A aplicação não conhece mais nenhum provider, modelo físico ou credencial. Ela pede **capacidades lógicas** (`helpdesk-classify`, `helpdesk-suggest`, `helpdesk-topics`, `helpdesk-extract`) a um **AI Gateway** self-hosted (LiteLLM Proxy, serviço `gateway`), usando uma chave virtual própria. O gateway decide o modelo físico, guarda as chaves dos providers, aplica orçamento e limite de requisições, e executa timeout, retry com backoff e fallback. Dentro da aplicação, um único componente (`app/helpdesk/adapters/gateway.py`) fala com o gateway. As features dependem só de portas (`app/helpdesk/ports.py`), e o `main.py` monta tudo. Cada feature é entregue no modo que o seu contrato pede: F1 e F4 síncronas com timeout explícito, F2 em streaming SSE e F3 como Asynchronous Request-Reply (202 + polling).

**Quando um provider cai**, o gateway tenta o primário até 3 vezes (só em falha transitória, com backoff) e passa para o modelo equivalente do outro provider, e o helpdesk inteiro segue respondendo. **Quando os dois modelos `large` caem**, F1, F2 e F3 respondem com o modelo `mini`, cuja saída é idêntica ou apenas mais curta nessas tarefas. A F4 falha explicitamente com 503, porque o `mini` erra o número do pedido em 14% dos tickets e alimenta uma automação sem revisão humana. **Quando não há nenhum modelo**, toda feature termina em erro explícito (503, evento `error` ou tarefa `failed` com motivo), nunca no 504 da borda.

## Diagnóstico da v1

Tudo medido pela borda (`localhost:8000`) na tag `v1-coupled`, com o `provider-fake` em modo normal salvo indicação. Os caminhos e linhas de `app/` citados nesta seção referem-se à tag `v1-coupled`: `config.py` e `llm.py` foram removidos na refatoração (`docs/refactoring-plan.md`, seção 3). Os SDKs da v1 (`openai==3.19.0`, `anthropic==1.8.0`) usam por padrão `timeout=600 s` e `max_retries=2` (conferido com `openai.DEFAULT_TIMEOUT` e `DEFAULT_MAX_RETRIES` no container).

### Dor 1: o relatório do mês não chega

```bash
curl -s -o /dev/null -w "status=%{http_code} total=%{time_total}s\n" -X POST localhost:8000/reports/topics \
  -H "Content-Type: application/json" -d '{"start":"2026-08-01","end":"2026-08-31"}'
# depois, por alguns minutos:
curl -s "localhost:8090/admin/calls?last=100"
```

**Observado:**
- `status=504 total=30.10s`. O corpo é a página `504 Gateway Time-out` do nginx da borda.
- No momento do 504, `/admin/calls` tinha 4 chamadas `topics` (3 concluídas, 1 em andamento). 95 s depois, eram 12.
- Os **34 lotes** terminaram cerca de 5,5 min depois do pedido: o primeiro às 11:59:31 e o último às 12:04:54, com 222.114 tokens de entrada e 12.162 de saída. Isso dá cerca de **US$ 0,85 pagos por um relatório que ninguém recebeu**: desistir não é cancelar.

**Causa:**
- `app/helpdesk/report.py:15-18` processa 34 lotes de 150 tickets **em sequência**, dentro da requisição HTTP. Cada lote leva cerca de 9,8 s no `claude-fake-large`, então são cerca de 330 s contra os 30 s sem byte de `edge/nginx.conf` (`proxy_read_timeout 30s`).
- `app/helpdesk/main.py:30-32` é uma rota síncrona.
- Quando a borda desiste, a thread da rota continua chamando o provider (`app/helpdesk/llm.py:20-26`).

### Dor 2: a sugestão deixa o atendente esperando sem ver nada

```bash
curl -sN -o /dev/null -w "status=%{http_code} ttfb=%{time_starttransfer}s total=%{time_total}s\n" \
  -X POST localhost:8000/tickets/reply-suggestion -H "Content-Type: application/json" \
  -d '{"ticket_id":"TK-00042","text":"Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
```

**Observado:** `status=200 ttfb=15.96s total=15.96s`. Nenhum byte chega antes do texto inteiro. `/admin/calls` mostra `claude-fake-large`, `stream: false`, 606 tokens de saída e `duration_ms` de cerca de 15.950.

**Causa:**
- `app/helpdesk/llm.py:21-25` chama `messages.create` sem streaming.
- `app/helpdesk/suggestion.py:6` espera o texto completo.
- `app/helpdesk/main.py:20-22` devolve JSON só no fim.
- No `large`, 800 ms até o primeiro token mais 606 tokens a 40 tokens/s dão cerca de 16 s.

### Dor 3: com um provider fora do ar ou travado, parte do helpdesk para

```bash
curl -s -X POST localhost:8090/admin/failures -H "Content-Type: application/json" \
  -d '{"provider":"anthropic","mode":"error_500"}'
for r in classification reply-suggestion extraction; do
  curl -s -o /dev/null -w "$r status=%{http_code} t=%{time_total}s\n" -X POST localhost:8000/tickets/$r \
    -H "Content-Type: application/json" -d '{"ticket_id":"TK-00042","text":"Meu pedido #481516 não chegou"}'
done
curl -s -X POST localhost:8000/reports/topics -H "Content-Type: application/json" -d '{"start":"2026-08-01","end":"2026-08-01"}'

curl -s -X POST localhost:8090/admin/reset
curl -s -X POST localhost:8090/admin/failures -H "Content-Type: application/json" \
  -d '{"provider":"anthropic","mode":"timeout"}'
# repetir a chamada da reply-suggestion
```

**Observado com `error_500`:**

| feature | status | tempo |
|---|---|---|
| classification | 200 | 1,12 s |
| reply-suggestion | **500** | 1,23 s |
| extraction | 200 | 1,08 s |
| topics | **500** | 1,49 s |

`/admin/calls` mostra **3 chamadas** `claude-fake-large` com status 500 para cada feature da Anthropic (os 2 retries padrão do SDK) e nenhuma tentativa em outro provider.

**Observado com `timeout`:** reply-suggestion devolve **504 em 30,10 s** (da borda), enquanto classification continua com 200 em 1,08 s. A chamada ao provider fica pendurada, porque o SDK espera até 600 s.

**Causa:**
- `app/helpdesk/config.py:9-13` amarra cada feature a um único provider: F2 e F3 na Anthropic.
- `app/helpdesk/llm.py:8-9` cria os clientes sem `timeout` nem `max_retries`, ou seja, com 600 s e 2 retries.
- Não existe destino alternativo em nenhum lugar.

### Dor 4: trocar o modelo de uma feature exige mudar código e reconstruir

Alteração **temporária** em `app/` (desfeita antes da tag `v1-coupled`):

```bash
sed -i 's/CLASSIFICATION_MODEL = "gpt-fake-large"/CLASSIFICATION_MODEL = "gpt-fake-mini"/' app/helpdesk/config.py
docker compose restart app            # 1) só reiniciar
curl -s -X POST localhost:8000/tickets/classification -H "Content-Type: application/json" -d '{"ticket_id":"TK-00042","text":"Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
curl -s "localhost:8090/admin/calls?last=1"
docker compose up -d --build --wait app   # 2) reconstruir
curl -s -X POST localhost:8000/tickets/classification -H "Content-Type: application/json" -d '{"ticket_id":"TK-00042","text":"Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
curl -s "localhost:8090/admin/calls?last=1"
git checkout app/helpdesk/config.py
```

**Observado:**
1. Só com o restart, `/admin/calls` continuou mostrando `gpt-fake-large`: o código está copiado na imagem (`app/Dockerfile`, `COPY helpdesk ./helpdesk`).
2. Só depois do **rebuild e da recriação do container (21 s)** apareceu `gpt-fake-mini`.

Trocar um modelo é um deploy.

**Causa:** `app/helpdesk/config.py:10-13`, nomes de modelo físico no código, e `config.py:3-7`, chaves e URLs dos providers na aplicação.

## Como rodar

Pré-requisitos: Docker com Compose v2 e Python 3.12 (só para os testes e a métrica).

```bash
cp .env.example .env
docker compose up -d --build --wait
curl -s localhost:8000/health        # {"status":"ok"}
```

O compose sobe:
- `provider-fake` em `:8090`;
- `gateway-db` (Postgres do gateway);
- `gateway` (LiteLLM em `:4000`), que cria as chaves virtuais sozinho e só fica saudável depois disso;
- `app`;
- `edge` em `:8000`, a porta de entrada.

### Testes

```bash
python3 -m venv .venv
.venv/bin/pip install -r tests/requirements.txt -r metrics/requirements.txt -r app/requirements.txt

# caracterização (comando único; a mesma suíte passa nas tags v1-coupled e v2-decoupled)
.venv/bin/pytest tests/characterization -q

# aceite: fluxos, fallback, falhas e governança, tudo pela borda (≈ 5 min)
.venv/bin/pytest tests/acceptance -q

# unitários da aplicação e do script de métrica, sem compose
.venv/bin/pytest tests/unit tests/metrics -q --cov=app/helpdesk
```

Nas tags, a suíte de caracterização roda só com `tests/requirements.txt`. Os testes usam `HELPDESK_URL`, `PROVIDER_URL` e `GATEWAY_URL` (padrões: `localhost:8000`, `:8090` e `:4000`) e resetam o `provider-fake` via `/admin/reset`.

### Métrica de acoplamento

```bash
.venv/bin/python metrics/coupling.py app/helpdesk main       # grava metrics/results/main.csv e main.png

# medir uma tag com o script da main
git worktree add ../v1 v1-coupled
.venv/bin/python metrics/coupling.py ../v1/app/helpdesk v1-coupled
git worktree remove ../v1
```

## Métrica

Régua do requisito 3: o componente é cada `.py` de `app/helpdesk/` (menos `__init__.py`), I = Ce/(Ce+Ca), A = classes `Protocol`/`ABC` sobre o total de classes e D = |A + I − 1|, com arredondamento *half-up* para 2 casas. Resultados em `metrics/results/`.

| v1-coupled | v2-decoupled | main |
|---|---|---|
| ![v1](metrics/results/v1-coupled.png) | ![v2](metrics/results/v2-decoupled.png) | ![main](metrics/results/main.png) |

**Leitura.**

- **v1:** três componentes na zona de dor.
  - `config` (Ca 6, D 1,00) e `llm` (Ca 4, D 0,80) concentravam exatamente o que mais muda (modelo, provider, chave) no que mais tinha dependentes. É a dor 4 vista como número.
  - As features ficavam em I 0,75–0,80 porque dependiam desses dois concretos.
- **v2:**
  - `config` e `llm` saíram. O volátil foi para o gateway, e a dependência foi invertida: as features passaram a depender de `ports` (A 0,67, I 0, D 0,33, perto da Main Sequence).
  - A configuração passou a ser injetada pelo `main`, que ficou em I 1, o lugar do ponto de composição.
  - As features caíram para Ce 2 (`ports` e `schemas`).
  - O piloto mostrou que só esvaziar o `config` não bastava (Ca subiu de 6 para 7) e que o primeiro adaptador nascia na zona de dor por deixar vazar as exceções do SDK. Esses dois achados geraram a revisão do plano (`docs/refactoring-plan.md`).
- **main:**
  - Entraram `adapters.jobs` (executor da F3) e `JobRunner` em `ports`, que vai a A 0,75.
  - Os adaptadores ficam em I ≥ 0,5 (dependem da porta que implementam, e só o `main` os importa).
  - Nenhum componente na zona de dor além da exceção declarada.

| componente | v1 D | v2 D | main D |
|---|---|---|---|
| config | **1,00** | — | — |
| llm | **0,80** | — | — |
| schemas | **1,00** | **1,00**\* | **1,00**\* |
| tickets → adapters.tickets | 0,50 | 0,50 | 0,50 |
| adapters.gateway | — | 0,50 | 0,50 |
| adapters.jobs | — | — | 0,33 |
| ports | — | 0,33 | 0,14 |
| features (4) | 0,20–0,25 | 0,33 | 0,33 |
| main | 0,00 | 0,00 | 0,00 |

\* **Exceção declarada** no [ADR 0009](docs/adr/0009-leitura-da-metrica-de-acoplamento.md): `schemas` é estável por natureza. Contém os tipos de valor pydantic do contrato HTTP, que o enunciado fixa, sem comportamento e sem dependências internas.

**Componente que chama o gateway:** `app/helpdesk/adapters/gateway.py` (`adapters.gateway`). Só `main.py` o importa; nenhuma feature o importa.

## Tabela de capacidades

Configuração em `gateway/config.yaml`. A aplicação só conhece a coluna "capacidade lógica".

| capacidade lógica | feature | modelo primário | fallback técnico | política com modelo fraco | máx. de tentativas por destino |
|---|---|---|---|---|---|
| `helpdesk-classify` | F1 classificar | `openai/gpt-fake-large` | `anthropic/claude-fake-large` | aceita: `openai/gpt-fake-mini` | primário 3 · fallback 3 · fraco 3 |
| `helpdesk-suggest` | F2 sugerir | `anthropic/claude-fake-large` | `openai/gpt-fake-large` | aceita: `anthropic/claude-fake-mini` | primário 3 · fallback 3 · fraco 3 |
| `helpdesk-topics` | F3 relatório | `anthropic/claude-fake-large` | `openai/gpt-fake-large` | aceita: `anthropic/claude-fake-mini` | primário 3 · fallback 3 · fraco 3 |
| `helpdesk-extract` | F4 extrair | `openai/gpt-fake-large` | `anthropic/claude-fake-large` | **recusa**: falha com 503 | primário 3 · fallback 3 |

**Retry:**
- 3 tentativas por destino = 1 + 2 retries, só para `5xx` e `429`, com backoff exponencial (mínimo de 0,5 s).
- Timeout **não** é repetido: 1 tentativa e vai para o próximo destino.
- O SDK da aplicação tem `max_retries=0`, para que os retries não se multipliquem entre camadas.

**Timeouts:**

| feature | gateway (por tentativa) | aplicação |
|---|---|---|
| F1, F4 | 3 s | 13 s |
| F2 | 3 s sem bytes (`stream_timeout`) | 20 s sem trecho |
| F3 | 15 s | 50 s por lote |

## Tabela de fallback

O que acontece quando **não há modelo `large` disponível** (os dois `large` fora):

| feature | resposta | status | quem respondeu (`/admin/calls`) |
|---|---|---|---|
| F1 classificar | classificação completa, idêntica à do `large` | **200** | 3× `gpt-fake-large` 500, 3× `claude-fake-large` 500, `gpt-fake-mini` 200 |
| F2 sugerir | sugestão em streaming, mais curta (≈ 1.000 contra 2.400 caracteres), terminando em `event: end` | **200** `text/event-stream` | 3× `claude-fake-large` 500, 3× `gpt-fake-large` 500, `claude-fake-mini` 200 |
| F3 relatório | tarefa `done`, relatório completo (saída de `topics` idêntica à do `large`) | **202** → **303** → **200** | por lote: 3× `claude-fake-large` 500, 3× `gpt-fake-large` 500, `claude-fake-mini` 200 |
| F4 extrair | `{"detail": "Nenhum modelo disponível no momento para esta operação"}` | **503** | 3× `gpt-fake-large` 500, 3× `claude-fake-large` 500, **nenhum** `*-mini` |

Sem **nenhum** modelo (os dois providers inteiros fora):
- F1 e F4 respondem 503 em até 13 s;
- F2 responde 503 antes de começar o stream;
- F3 chega a `failed` com `reason` em cerca de 15 s.

A evidência de cada decisão está no [ADR 0008](docs/adr/0008-politica-de-fallback.md).

## Fluxos

Decisões e perguntas da árvore no [ADR 0007](docs/adr/0007-modo-de-execucao-por-feature.md).

### F1 Classificar: síncrono

```bash
curl -s -X POST localhost:8000/tickets/classification -H "Content-Type: application/json" \
  -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
# 200 {"ticket_id":"TK-00042","category":"delivery","priority":"high"}   (≈ 1,1 s)
```

Erros: 422 para entrada inválida; **503** `{"detail": ...}` quando nenhum modelo está disponível.

### F2 Sugerir resposta: streaming (SSE)

```bash
curl -N -X POST localhost:8000/tickets/reply-suggestion -H "Content-Type: application/json" \
  -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
```

```text
200 OK
Content-Type: text/event-stream; charset=utf-8

data: {"chunk": "Olá!"}
data: {"chunk": " Sin"}
...
event: end
data: {"ticket_id": "TK-00042"}
```

- O primeiro trecho chega em cerca de 0,8 s, e o texto completo em cerca de 16 s.
- Uma falha **depois** do primeiro trecho termina o stream com:

  ```text
  event: error
  data: {"ticket_id": "TK-00042", "message": "A geração foi interrompida"}
  ```

- Uma falha de toda a cadeia **antes** do primeiro trecho responde **503** em JSON.
- A resposta envia `X-Accel-Buffering: no` para que a borda (nginx) não acumule os trechos.

### F3 Relatório de temas: Asynchronous Request-Reply

```bash
# 1) pedir (202 em milissegundos)
curl -si -X POST localhost:8000/reports/topics -H "Content-Type: application/json" \
  -d '{"start": "2026-08-01", "end": "2026-08-31"}'
# HTTP/1.1 202 Accepted
# location: /reports/topics/status/3f9c2a1b7d4e
# retry-after: 5
# {"job_id":"3f9c2a1b7d4e","state":"pending"}

# 2) consultar o status (repetir a cada Retry-After)
curl -si localhost:8000/reports/topics/status/3f9c2a1b7d4e
# 200 {"state":"running","progress":"1800/5000"}
# ... até:
# 303 See Other   location: /reports/topics/3f9c2a1b7d4e
# ou, em falha: 200 {"state":"failed","progress":"0/5000","reason":"Nenhum modelo disponível ..."}

# 3) buscar o resultado (ou -L no passo 2 para seguir o 303)
curl -s localhost:8000/reports/topics/3f9c2a1b7d4e
# 200 {"start":"2026-08-01","end":"2026-08-31","total_tickets":5000,"topics":[...]}
```

- O relatório do mês completo fica pronto em cerca de 85 s: 34 lotes, 4 em paralelo.
- Campos adicionais aos Contratos sugeridos:
  - o corpo do 202 (`job_id`, `state`);
  - `progress` também no estado `failed`.
- Se o período for inválido, o POST responde 422 na hora.
- Um id desconhecido responde 404.

### F4 Extrair dados do pedido: síncrono

```bash
curl -s -X POST localhost:8000/tickets/extraction -H "Content-Type: application/json" \
  -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}'
# 200 {"ticket_id":"TK-00042","order_number":"#481516","product":null}
```

Erros: 422 para entrada inválida; **503** quando nenhum modelo `large` está disponível. Por decisão, a F4 nunca usa o `mini`.

## Troca de modelo

**Arquivo:** `gateway/config.yaml`. **O que alterar:** o `litellm_params.model` (e, se mudar de provider, `api_base` e `api_key`) da entrada cujo `model_name` é a capacidade. **Comando:** reiniciar só o gateway.

Exemplo: trocar o primário da F1 de `gpt-fake-large` para `gpt-fake-mini`:

```yaml
  - model_name: helpdesk-classify
    litellm_params:
      model: openai/gpt-fake-mini          # era openai/gpt-fake-large
```

```bash
docker compose restart gateway
until [ "$(docker inspect -f '{{.State.Health.Status}}' $(docker compose ps -q gateway))" = healthy ]; do sleep 1; done

curl -s -X POST localhost:8090/admin/reset
curl -s -X POST localhost:8000/tickets/classification -H "Content-Type: application/json" \
  -d '{"ticket_id": "TK-1", "text": "Meu pedido não chegou"}'
curl -s "localhost:8090/admin/calls?last=1"                       # "model": "gpt-fake-mini"
docker inspect -f '{{.State.StartedAt}}' $(docker compose ps -q app)  # inalterado: a app não reiniciou
```

O gateway leva cerca de 11 s para voltar. Durante esse intervalo, as features respondem com erro explícito (503), não com 504. Para desfazer, volte o valor e repita o restart.

## Roteiro de governança

As chaves de demonstração são criadas automaticamente na subida (`gateway/keys.yaml`, [ADR 0005](docs/adr/0005-governanca-de-chaves-orcamento-e-limite.md)):
- `sk-demo-budget-0001` tem orçamento de US$ 0,0001, menos que uma chamada de classificação (≈ US$ 0,00016);
- `sk-demo-rpm-0001` tem limite de 2 requisições por minuto.

```bash
REQ='{"model":"helpdesk-classify","messages":[{"role":"user","content":"TASK: classify\nPedido atrasado"}]}'
calls() { curl -s "localhost:8090/admin/calls?last=5000" | python3 -c "import json,sys; print(len(json.load(sys.stdin)))"; }

curl -s -X POST localhost:8090/admin/reset > /dev/null
# 0) deixa o roteiro repetível: zera o gasto da chave de demonstração (o gasto persiste no Postgres)
curl -s -X POST localhost:4000/key/update -H "Authorization: Bearer sk-gateway-master-0001" \
  -H "Content-Type: application/json" -d '{"key":"sk-demo-budget-0001","spend":0}' > /dev/null

# 1) ORÇAMENTO: a 1ª chamada passa e estoura o orçamento; as seguintes são recusadas pelo gateway
for i in 1 2 3; do
  curl -s -o /dev/null -w "budget #$i -> %{http_code}\n" localhost:4000/v1/chat/completions \
    -H "Authorization: Bearer sk-demo-budget-0001" -H "Content-Type: application/json" -d "$REQ"
done
echo "chamadas no provider: $(calls)"      # 1: as recusadas não chegaram ao provider

# 2) LIMITE DE REQUISIÇÕES: 2 por minuto passam, as demais são recusadas
for i in 1 2 3 4 5; do
  curl -s -o /dev/null -w "rpm #$i -> %{http_code}\n" localhost:4000/v1/chat/completions \
    -H "Authorization: Bearer sk-demo-rpm-0001" -H "Content-Type: application/json" -d "$REQ"
done
echo "chamadas no provider: $(calls)"      # 3: só as 2 aceitas foram adicionadas
```

**Saída esperada:**
- **Orçamento:** `budget #1 -> 200`, `#2 -> 429`, `#3 -> 429`, e o corpo traz `"type":"budget_exceeded"`. O contador fica em 1.
- **Limite de requisições:** `rpm #1 -> 200`, `#2 -> 200`, `#3..#5 -> 429` (`Rate limit exceeded ... Limit type: requests`). O contador vai de 1 para 3.

Para repetir o passo 2, aguarde um minuto (a janela do limite).

A chave da aplicação (`helpdesk-app`) usa o mesmo mecanismo, com orçamento de US$ 150 por 30 dias (teto corporativo do [ADR 0002](docs/adr/0002-teto-mensal-de-gasto-com-ia.md)) e 600 req/min.

## Mapa de decisões

| ADR | nível | resumo |
|---|---|---|
| [0001](docs/adr/0001-aceitar-providers-somente-via-gateway.md) | corporativa | Providers homologados (`openai`, `anthropic`) só via gateway, com destino equivalente em dois providers para toda capacidade |
| [0002](docs/adr/0002-teto-mensal-de-gasto-com-ia.md) | corporativa | Teto de US$ 150/mês para o helpdesk (≈ 3× o consumo esperado de US$ 49), aplicado no gateway |
| [0003](docs/adr/0003-litellm-como-ai-gateway.md) | solução | LiteLLM Proxy self-hosted entre a aplicação e os providers; onde mora cada mecanismo e as limitações encontradas |
| [0004](docs/adr/0004-capacidades-logicas.md) | solução | Uma capacidade lógica por feature; modelo físico, fallback e modelo fraco mapeados só no gateway |
| [0005](docs/adr/0005-governanca-de-chaves-orcamento-e-limite.md) | solução | Chaves virtuais declaradas em arquivo e criadas na subida, com orçamento e limite de requisições |
| [0006](docs/adr/0006-postgres-para-o-estado-do-gateway.md) | solução | Postgres dedicado ao gateway, exigido por chaves virtuais e orçamento |
| [0007](docs/adr/0007-modo-de-execucao-por-feature.md) | solução | F1 e F4 síncronas, F2 streaming SSE, F3 Asynchronous Request-Reply em processo |
| [0008](docs/adr/0008-politica-de-fallback.md) | solução | Retry e fallback técnico para tudo; modelo fraco aceito em F1, F2 e F3 e recusado na F4, com evidência |
| [0009](docs/adr/0009-leitura-da-metrica-de-acoplamento.md) | software | Leitura da Main Sequence nas três versões; `schemas` declarado estável por natureza |
| [0010](docs/adr/0010-porta-unica-para-o-gateway.md) | software | Portas + um único adaptador do gateway, injetado pelo ponto de composição |

## Estrutura

```text
app/helpdesk/
  main.py              ponto de composição: Settings, montagem, rotas, contrato HTTP (503, SSE, 202/303)
  ports.py             LanguageModel, TicketSource, JobRunner, ModelUnavailableError
  schemas.py           tipos de entrada e saída (contrato HTTP) e Job
  classification.py    F1     suggestion.py  F2     report.py  F3     extraction.py  F4
  adapters/gateway.py  único componente que chama o gateway
  adapters/tickets.py  leitura de data/tickets.jsonl
  adapters/jobs.py     executor em memória das tarefas assíncronas (F3)
gateway/               config.yaml (capacidades, fallback, retry, preços), keys.yaml, bootstrap das chaves
metrics/               coupling.py e results/ (v1-coupled, v2-decoupled, main)
tests/characterization suíte de caracterização (contrato antigo nas tags, novo na main)
tests/acceptance/      critérios de aceite automatizados, pela borda
tests/unit/            unitários da aplicação, com fakes no lugar do gateway
docs/                  refactoring-plan.md e adr/
```

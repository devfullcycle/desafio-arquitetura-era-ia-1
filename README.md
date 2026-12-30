## Diagnóstico da v1

As quatro dores foram reproduzidas pela borda (`localhost:8000`), com `app/` igual ao do repositório base (exceto pela troca temporária de modelo na dor 4, já desfeita). Os números de linha citados se referem a essa versão (`v1-coupled`).

### 1. O relatório do mês não chega

Comandos:

```bash
$ curl -s -X POST localhost:8090/admin/reset
{"status":"ok"}

$ time curl -i -X POST localhost:8000/reports/topics -H "Content-Type: application/json" -d '{"start": "2026-08-01", "end": "2026-08-31"}'
HTTP/1.1 504 Gateway Time-out
Server: nginx/1.27.5
Date: Wed, 30 Dec 2026 21:47:45 GMT
Content-Type: text/html
Content-Length: 167
Connection: keep-alive

<html>
<head><title>504 Gateway Time-out</title></head>
<body>
<center><h1>504 Gateway Time-out</h1></center>
<hr><center>nginx/1.27.5</center>
</body>
</html>
curl -i -X POST localhost:8000/reports/topics -H  -d   0.01s user 0.01s system 0$ cpu 30.064 total



$ curl -s localhost:8090/admin/calls | grep -o '"task"' | wc -l
       7
$ curl -s localhost:8090/admin/calls | grep -o '"task"' | wc -l
       9
$ curl -s localhost:8090/admin/calls | grep -o '"task"' | wc -l
      10
```

Status: 504 Gateway Time-out

Tempo: 30 segundos

As contagens 7, 9 e 10 foram feitas depois do `504` e mostram que a aplicação continua chamando o provider, e gastando tokens, por um relatório que ninguém mais vai receber. No registro abaixo há 33 chamadas `topics`, das quais só 4 começaram antes do `504`.

Registros de `/admin/calls`

```
$ curl -s localhost:8090/admin/calls
[{"id":"246ca5b9f2fe","ts":"2026-12-30T21:52:28.764+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":null,"input_tokens":6627,"output_tokens":null,"duration_ms":null},{"id":"4d7caa1bb6ab","ts":"2026-12-30T21:52:18.921+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6648,"output_tokens":361,"duration_ms":9834},{"id":"e1092d09ee36","ts":"2026-12-30T21:52:09.107+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6651,"output_tokens":360,"duration_ms":9808},{"id":"e6bcea41a8e4","ts":"2026-12-30T21:51:59.415+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6699,"output_tokens":355,"duration_ms":9684},{"id":"87de93551190","ts":"2026-12-30T21:51:49.606+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6693,"output_tokens":360,"duration_ms":9806},{"id":"04edc8987845","ts":"2026-12-30T21:51:39.764+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6679,"output_tokens":361,"duration_ms":9834},{"id":"88aea833c482","ts":"2026-12-30T21:51:30.003+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6699,"output_tokens":358,"duration_ms":9755},{"id":"db343a501753","ts":"2026-12-30T21:51:20.171+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6708,"output_tokens":361,"duration_ms":9829},{"id":"8687f021b834","ts":"2026-12-30T21:51:10.336+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6630,"output_tokens":361,"duration_ms":9829},{"id":"6b0b0f5aaf8f","ts":"2026-12-30T21:51:00.501+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6619,"output_tokens":361,"duration_ms":9831},{"id":"88e600a8efe0","ts":"2026-12-30T21:50:50.665+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6644,"output_tokens":361,"duration_ms":9831},{"id":"73bc71faa2ac","ts":"2026-12-30T21:50:40.905+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6649,"output_tokens":358,"duration_ms":9754},{"id":"bb60e1b29fdf","ts":"2026-12-30T21:50:31.137+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6729,"output_tokens":358,"duration_ms":9756},{"id":"8b8714ab9411","ts":"2026-12-30T21:50:21.297+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6675,"output_tokens":361,"duration_ms":9832},{"id":"5d5ad3471064","ts":"2026-12-30T21:50:11.535+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6679,"output_tokens":358,"duration_ms":9759},{"id":"02e2e33d8b86","ts":"2026-12-30T21:50:01.695+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6634,"output_tokens":361,"duration_ms":9832},{"id":"dfaa0f717e41","ts":"2026-12-30T21:49:51.860+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6660,"output_tokens":361,"duration_ms":9830},{"id":"b389f9a8181c","ts":"2026-12-30T21:49:42.101+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6642,"output_tokens":358,"duration_ms":9754},{"id":"770e9014efc0","ts":"2026-12-30T21:49:32.337+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6641,"output_tokens":358,"duration_ms":9758},{"id":"83d5991bbbbe","ts":"2026-12-30T21:49:22.479+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6691,"output_tokens":362,"duration_ms":9854},{"id":"4c2e6d1411f6","ts":"2026-12-30T21:49:12.643+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6653,"output_tokens":361,"duration_ms":9832},{"id":"3dcccc1d3d85","ts":"2026-12-30T21:49:02.810+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6686,"output_tokens":361,"duration_ms":9829},{"id":"46dc8c5eeeff","ts":"2026-12-30T21:48:52.978+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6702,"output_tokens":361,"duration_ms":9829},{"id":"deaa345eb929","ts":"2026-12-30T21:48:43.296+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6681,"output_tokens":355,"duration_ms":9680},{"id":"dcb6f999c411","ts":"2026-12-30T21:48:33.530+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6712,"output_tokens":358,"duration_ms":9759},{"id":"e3509394a77d","ts":"2026-12-30T21:48:23.693+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6678,"output_tokens":361,"duration_ms":9830},{"id":"24ff3717d7ba","ts":"2026-12-30T21:48:13.958+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6624,"output_tokens":357,"duration_ms":9731},{"id":"59a04e67823f","ts":"2026-12-30T21:48:04.115+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6581,"output_tokens":361,"duration_ms":9834},{"id":"58a83d305f36","ts":"2026-12-30T21:47:54.380+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6644,"output_tokens":357,"duration_ms":9734},{"id":"c52e767b001c","ts":"2026-12-30T21:47:45.144+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6656,"output_tokens":337,"duration_ms":9228},{"id":"a719e5e79d3a","ts":"2026-12-30T21:47:35.314+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6627,"output_tokens":361,"duration_ms":9828},{"id":"f163fde55d7b","ts":"2026-12-30T21:47:25.477+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6637,"output_tokens":361,"duration_ms":9834},{"id":"3a70e7f418ca","ts":"2026-12-30T21:47:15.624+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6711,"output_tokens":361,"duration_ms":9830}]
```

Causa:

Em `app/helpdesk/report.py:15`, o laço processa os 5.000 tickets em 34 lotes, um depois do outro, a cerca de 10 s cada. São uns 5 a 6 minutos dentro de uma única requisição síncrona, e a borda desiste após 30 s sem receber nenhum byte (`proxy_read_timeout 30s` em `edge/nginx.conf`).

### 2. A sugestão de resposta deixa o atendente esperando sem ver nada

Comandos:

```bash
$ curl -s -X POST localhost:8090/admin/reset
{"status":"ok"}


$ curl -N -X POST localhost:8000/tickets/reply-suggestion -H "Content-Type: application/json" -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}' -w '\n\nstatus: %{http_code}\nprimeiro byte: %{time_starttransfer}s\ntotal: %{time_total}s\n'
{"ticket_id":"TK-00042","suggestion":"Olá! Sinto muito pelo transtorno com a entrega do seu pedido.\n\nCaso o pedido seja considerado extraviado, fazemos o reenvio sem nenhum custo adicional.\n\nSe preferir, também é possível solicitar o cancelamento com reembolso integral.\n\nJá abri uma solicitação de verificação junto à transportadora responsável pelo envio.\n\nO prazo de retorno da transportadora costuma ser de até dois dias úteis.\n\nAssim que tivermos a posição atualizada, você recebe um aviso por e-mail.\n\nReforçando o ponto 1: caso o pedido seja considerado extraviado, fazemos o reenvio sem nenhum custo adicional.\n\nReforçando o ponto 2: se preferir, também é possível solicitar o cancelamento com reembolso integral.\n\nReforçando o ponto 3: já abri uma solicitação de verificação junto à transportadora responsável pelo envio.\n\nReforçando o ponto 4: o prazo de retorno da transportadora costuma ser de até dois dias úteis.\n\nReforçando o ponto 5: assim que tivermos a posição atualizada, você recebe um aviso por e-mail.\n\nReforçando o ponto 1: caso o pedido seja considerado extraviado, fazemos o reenvio sem nenhum custo adicional.\n\nReforçando o ponto 2: se preferir, também é possível solicitar o cancelamento com reembolso integral.\n\nReforçando o ponto 3: já abri uma solicitação de verificação junto à transportadora responsável pelo envio.\n\nReforçando o ponto 4: o prazo de retorno da transportadora costuma ser de até dois dias úteis.\n\nReforçando o ponto 5: assim que tivermos a posição atualizada, você recebe um aviso por e-mail.\n\nReforçando o ponto 1: caso o pedido seja considerado extraviado, fazemos o reenvio sem nenhum custo adicional.\n\nReforçando o ponto 2: se preferir, também é possível solicitar o cancelamento com reembolso integral.\n\nReforçando o ponto 3: já abri uma solicitação de verificação junto à transportadora responsável pelo envio.\n\nReforçando o ponto 4: o prazo de retorno da transportadora costuma ser de até dois dias úteis.\n\nReforçando o ponto 5: assim que tivermos a posição atualizada, você recebe um aviso por e-mail.\n\nReforçando o ponto 1: caso o pedido seja considerado extraviado, fazemos o reenvio sem nenhum custo adicional.\n\nReforçando o ponto 2: se preferir, também é possível solicitar o cancelamento com reembolso integral.\n\nReforçando o ponto 3: já abri uma solicitação de verificação junto à transportadora responsável pelo envio.\n\nFico à disposição para qualquer outra dúvida. Um abraço, equipe de atendimento."}

status: 200
primeiro byte: 15.982688s
total: 15.982877s
```

Status: 200

Tempo: 16 segundos

O primeiro byte (15,983 s) chega praticamente junto com o fim da resposta (15,983 s): o atendente não vê nada até o texto inteiro ficar pronto.

Registros de `/admin/calls`

```
$ curl -s localhost:8090/admin/calls | jq
[
  {
    "id": "3ecb7e9378cb",
    "ts": "2026-12-30T21:55:47.857+00:00",
    "provider": "anthropic",
    "model": "claude-fake-large",
    "task": "suggest",
    "stream": false,
    "status": 200,
    "input_tokens": 19,
    "output_tokens": 606,
    "duration_ms": 15958
  }
]
```

Causa:

Em `app/helpdesk/llm.py:21`, `messages.create` é chamado sem streaming (`"stream": false` no registro) e só retorna com o texto completo. `app/helpdesk/suggestion.py:6` espera esse retorno, e a rota devolve um único JSON. O `claude-fake-large` declara 800 ms até o primeiro token, então a espera sem ver nada vem da forma como a aplicação chama o modelo.

### 3. Com um provider fora do ar ou travado, parte do helpdesk para

#### Fora do ar

Comandos:

```bash
$ curl -s -X POST localhost:8090/admin/reset
{"status":"ok"}


$ curl -s -X POST localhost:8090/admin/failures -H "Content-Type: application/json" -d '{"provider": "openai", "mode": "error_500"}'
{"providers":{"openai":"error_500","anthropic":"normal"},"models":{},"effective_by_model":{"gpt-fake-large":"error_500","gpt-fake-mini":"error_500","claude-fake-large":"normal","claude-fake-mini":"normal"}}


$ curl -X POST localhost:8000/tickets/classification -H "Content-Type: application/json" -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}' -w '\nstatus: %{http_code} total: %{time_total}s\n'
Internal Server Error
status: 500 total: 1.400197s


$ curl -X POST localhost:8000/tickets/extraction -H "Content-Type: application/json" -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}' -w '\nstatus: %{http_code} total: %{time_total}s\n'
Internal Server Error
status: 500 total: 1.271812s
```

Registros de `/admin/calls`

```bash
$ curl -s localhost:8090/admin/calls
[{"id":"e05b36172a8d","ts":"2026-12-30T22:08:59.551+00:00","provider":"openai","model":"gpt-fake-large","task":"extract","stream":false,"status":500,"input_tokens":19,"output_tokens":null,"duration_ms":0},{"id":"c9b6ba3d914b","ts":"2026-12-30T22:08:58.739+00:00","provider":"openai","model":"gpt-fake-large","task":"extract","stream":false,"status":500,"input_tokens":19,"output_tokens":null,"duration_ms":0},{"id":"32a55ae005f6","ts":"2026-12-30T22:08:58.288+00:00","provider":"openai","model":"gpt-fake-large","task":"extract","stream":false,"status":500,"input_tokens":19,"output_tokens":null,"duration_ms":0},{"id":"df9f8b35ca33","ts":"2026-12-30T22:08:55.511+00:00","provider":"openai","model":"gpt-fake-large","task":"classify","stream":false,"status":500,"input_tokens":19,"output_tokens":null,"duration_ms":1},{"id":"c17dd02751e1","ts":"2026-12-30T22:08:54.575+00:00","provider":"openai","model":"gpt-fake-large","task":"classify","stream":false,"status":500,"input_tokens":19,"output_tokens":null,"duration_ms":0},{"id":"ab2090f4fc11","ts":"2026-12-30T22:08:54.122+00:00","provider":"openai","model":"gpt-fake-large","task":"classify","stream":false,"status":500,"input_tokens":19,"output_tokens":null,"duration_ms":0}]
```

Cada requisição gerou 3 chamadas ao provider: a original e 2 retries automáticos do SDK.

Com a OpenAI ainda em `error_500`, as features que usam a Anthropic continuam funcionando:

```bash
$ curl -X POST localhost:8000/tickets/reply-suggestion -H "Content-Type: application/json" -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}' -w '\nstatus: %{http_code} total: %{time_total}s\n'
{"ticket_id":"TK-00042","suggestion":"Olá! Sinto muito pelo transtorno com a entrega do seu pedido.\n\nCaso o pedido seja considerado extraviado, fazemos o reenvio sem nenhum custo adicional.\n\nSe preferir, também é possível solicitar o cancelamento com reembolso integral.\n\nJá abri uma solicitação de verificação junto à transportadora responsável pelo envio.\n\nO prazo de retorno da transportadora costuma ser de até dois dias úteis.\n\nAssim que tivermos a posição atualizada, você recebe um aviso por e-mail.\n\nReforçando o ponto 1: caso o pedido seja considerado extraviado, fazemos o reenvio sem nenhum custo adicional.\n\nReforçando o ponto 2: se preferir, também é possível solicitar o cancelamento com reembolso integral.\n\nReforçando o ponto 3: já abri uma solicitação de verificação junto à transportadora responsável pelo envio.\n\nReforçando o ponto 4: o prazo de retorno da transportadora costuma ser de até dois dias úteis.\n\nReforçando o ponto 5: assim que tivermos a posição atualizada, você recebe um aviso por e-mail.\n\nReforçando o ponto 1: caso o pedido seja considerado extraviado, fazemos o reenvio sem nenhum custo adicional.\n\nReforçando o ponto 2: se preferir, também é possível solicitar o cancelamento com reembolso integral.\n\nReforçando o ponto 3: já abri uma solicitação de verificação junto à transportadora responsável pelo envio.\n\nReforçando o ponto 4: o prazo de retorno da transportadora costuma ser de até dois dias úteis.\n\nReforçando o ponto 5: assim que tivermos a posição atualizada, você recebe um aviso por e-mail.\n\nReforçando o ponto 1: caso o pedido seja considerado extraviado, fazemos o reenvio sem nenhum custo adicional.\n\nReforçando o ponto 2: se preferir, também é possível solicitar o cancelamento com reembolso integral.\n\nReforçando o ponto 3: já abri uma solicitação de verificação junto à transportadora responsável pelo envio.\n\nReforçando o ponto 4: o prazo de retorno da transportadora costuma ser de até dois dias úteis.\n\nReforçando o ponto 5: assim que tivermos a posição atualizada, você recebe um aviso por e-mail.\n\nReforçando o ponto 1: caso o pedido seja considerado extraviado, fazemos o reenvio sem nenhum custo adicional.\n\nReforçando o ponto 2: se preferir, também é possível solicitar o cancelamento com reembolso integral.\n\nReforçando o ponto 3: já abri uma solicitação de verificação junto à transportadora responsável pelo envio.\n\nFico à disposição para qualquer outra dúvida. Um abraço, equipe de atendimento."}
status: 200 total: 15.974310s


$ curl -X POST localhost:8000/reports/topics -H "Content-Type: application/json" -d '{"start": "2026-08-01", "end": "2026-08-01"}' -w '\nstatus: %{http_code} total: %{time_total}s\n'
{"start":"2026-08-01","end":"2026-08-01","total_tickets":137,"topics":[{"topic":"Problema no rastreio","count":20,"examples":["TK-00001","TK-00007","TK-00008"]},{"topic":"Pedido extraviado","count":15,"examples":["TK-00005","TK-00006","TK-00009"]},{"topic":"Troca por tamanho","count":11,"examples":["TK-00015","TK-00039","TK-00045"]},{"topic":"Arrependimento de compra","count":9,"examples":["TK-00022","TK-00034","TK-00044"]},{"topic":"Estorno pendente","count":9,"examples":["TK-00024","TK-00033","TK-00046"]},{"topic":"Outros assuntos","count":9,"examples":["TK-00003","TK-00011","TK-00017"]},{"topic":"Pix não reconhecido","count":9,"examples":["TK-00021","TK-00023","TK-00050"]},{"topic":"Problema com boleto","count":9,"examples":["TK-00020","TK-00027","TK-00029"]},{"topic":"Atraso na entrega","count":8,"examples":["TK-00010","TK-00025","TK-00028"]},{"topic":"Defeito de fabricação","count":8,"examples":["TK-00035","TK-00041","TK-00071"]},{"topic":"Produto não liga","count":8,"examples":["TK-00018","TK-00030","TK-00036"]},{"topic":"Cobrança duplicada","count":6,"examples":["TK-00058","TK-00099","TK-00102"]},{"topic":"Produto danificado","count":6,"examples":["TK-00002","TK-00040","TK-00048"]},{"topic":"Acesso à conta","count":5,"examples":["TK-00012","TK-00014","TK-00072"]},{"topic":"Cupom de desconto","count":5,"examples":["TK-00004","TK-00107","TK-00108"]}]}
status: 200 total: 9.852391s


$ curl -s localhost:8090/admin/calls
[{"id":"2247c8e39dea","ts":"2026-12-30T22:31:49.293+00:00","provider":"anthropic","model":"claude-fake-large","task":"topics","stream":false,"status":200,"input_tokens":6132,"output_tokens":360,"duration_ms":9803},{"id":"7d9e176ecc2f","ts":"2026-12-30T22:31:49.281+00:00","provider":"anthropic","model":"claude-fake-large","task":"suggest","stream":false,"status":200,"input_tokens":19,"output_tokens":606,"duration_ms":15956}]
```

Resultado com a OpenAI fora do ar:

| Feature | Provider | Status | Tempo |
|---|---|---|---|
| Classificação (F1) | openai | 500 | 1,4 s |
| Extração (F4) | openai | 500 | 1,3 s |
| Sugestão (F2) | anthropic | 200 | 16,0 s |
| Relatório de um dia (F3) | anthropic | 200 | 9,9 s |

Causa: `app/helpdesk/classification.py:11` e `app/helpdesk/extraction.py:12` chamam `call_openai` diretamente. Se a OpenAI cai, não há outro provider para assumir.


#### Travado

Comandos:

```bash
$ curl -s -X POST localhost:8090/admin/reset
{"status":"ok"}


$ curl -s -X POST localhost:8090/admin/failures -H "Content-Type: application/json" -d '{"provider": "openai", "mode": "timeout"}'
{"providers":{"openai":"timeout","anthropic":"normal"},"models":{},"effective_by_model":{"gpt-fake-large":"timeout","gpt-fake-mini":"timeout","claude-fake-large":"normal","claude-fake-mini":"normal"}}


$ curl -X POST localhost:8000/tickets/classification -H "Content-Type: application/json" -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}' -w '\nstatus: %{http_code} total: %{time_total}s\n'
<html>
<head><title>504 Gateway Time-out</title></head>
<body>
<center><h1>504 Gateway Time-out</h1></center>
<hr><center>nginx/1.27.5</center>
</body>
</html>

status: 504 total: 30.038047s



$ curl -s localhost:8090/admin/calls
[{"id":"f41083516915","ts":"2026-12-30T22:11:48.265+00:00","provider":"openai","model":"gpt-fake-large","task":"classify","stream":false,"status":504,"input_tokens":19,"output_tokens":null,"duration_ms":null}]
```

Status: 504 Gateway Time-out

Tempo: 30 segundos

A chamada aparece com `"duration_ms": null`: a borda já desistiu, mas a aplicação continua presa esperando o provider.

Causa: os clientes em `app/helpdesk/llm.py:8-9` não configuram timeout nem retry. Valem os padrões dos SDKs, 600 s de leitura e 2 retries, muito acima dos 30 s da borda.


### 4. Trocar o modelo de uma feature exige mudar código e reconstruir a aplicação

**a) Antes da troca**

```bash
$ curl -s -X POST localhost:8090/admin/reset
{"status":"ok"}

$ curl -X POST localhost:8000/tickets/classification -H "Content-Type: application/json" -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}' -w '\nstatus: %{http_code} total: %{time_total}s\n'
{"ticket_id":"TK-00042","category":"delivery","priority":"high"}
status: 200 total: 1.099932s


$ curl -s localhost:8090/admin/calls
[{"id":"929c83a59e96","ts":"2026-12-30T22:21:18.679+00:00","provider":"openai","model":"gpt-fake-large","task":"classify","stream":false,"status":200,"input_tokens":19,"output_tokens":11,"duration_ms":1078},{"id":"edf6a3a0285a","ts":"2026-12-30T22:16:48.763+00:00","provider":"openai","model":"gpt-fake-large","task":"classify","stream":false,"status":200,"input_tokens":19,"output_tokens":11,"duration_ms":1080}]
```

**b) Código alterado, aplicação só reiniciada**

```bash
$ sed -i '' 's/^CLASSIFICATION_MODEL = .*/CLASSIFICATION_MODEL = "gpt-fake-mini"/' app/helpdesk/config.py
$ docker compose restart app

$ curl -X POST localhost:8000/tickets/classification -H "Content-Type: application/json" -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}' -w '\nstatus: %{http_code} total: %{time_total}s\n'
{"ticket_id":"TK-00042","category":"delivery","priority":"high"}
status: 200 total: 1.116594s


$ curl -s localhost:8090/admin/calls
[{"id":"8b5c162c814d","ts":"2026-12-30T22:32:17.402+00:00","provider":"openai","model":"gpt-fake-large","task":"classify","stream":false,"status":200,"input_tokens":19,"output_tokens":11,"duration_ms":1077}]
```

**c) Código alterado, aplicação reconstruída**

```bash
$ curl -s -X POST localhost:8090/admin/reset
{"status":"ok"}

$ time docker compose up -d --build --wait app
0.24s user 0.28s system 4% cpu 12.101 total

$ curl -X POST localhost:8000/tickets/classification -H "Content-Type: application/json" -d '{"ticket_id": "TK-00042", "text": "Meu pedido #481516 não chegou e já passou do prazo, urgente"}' -w '\nstatus: %{http_code} total: %{time_total}s\n'
{"ticket_id":"TK-00042","category":"delivery","priority":"high"}
status: 200 total: 0.436163s


$ curl -s localhost:8090/admin/calls
[{"id":"1294df231164","ts":"2026-12-30T22:32:41.713+00:00","provider":"openai","model":"gpt-fake-mini","task":"classify","stream":false,"status":200,"input_tokens":19,"output_tokens":11,"duration_ms":378}]
```

| Momento | Modelo em `/admin/calls` | Status | Tempo |
|---|---|---|---|
| Antes da troca | `gpt-fake-large` | 200 | 1,1 s |
| Código alterado + restart | `gpt-fake-large` | 200 | 1,1 s |
| Código alterado + rebuild | `gpt-fake-mini` | 200 | 0,4 s |

Reiniciar não basta: o modelo só mudou depois de reconstruir a imagem e recriar o container, o que levou 12 s localmente, sem contar o processo de deploy. A alteração foi desfeita em seguida (`git restore app/helpdesk/config.py` e novo build).

Causa: os nomes dos modelos estão fixos em `app/helpdesk/config.py:10-13`, e `app/Dockerfile:6` copia o código para dentro da imagem (`COPY helpdesk ./helpdesk`).


## Como rodar

Pré-requisitos: Docker e Docker Compose v2.

### Subir o ambiente

```bash
cp .env.example .env
docker compose up -d --build --wait
curl -s localhost:8000/health
```

### Testes de caracterização

Com o ambiente no ar, a partir da raiz do repositório:

```bash
./tests/characterization/run.sh
```

A suíte exercita as 4 features pela borda (`localhost:8000`) e compara o status e o corpo inteiro das respostas com o que a `v1-coupled` devolve. Ela roda em um container Python descartável, então não é preciso instalar nada além do Docker, e leva pouco mais de um minuto. No início, chama `POST /admin/reset` no provider simulado, o que volta tudo ao modo normal e limpa o registro de chamadas.

Argumentos extras são repassados ao `pytest`. Por exemplo, para rodar só os testes da extração:

```bash
./tests/characterization/run.sh -k extraction
```

# ARA 786 — Py WebSocket Lab

![demo](assets/demo.gif)

<img src="assets/logo.svg" width="96" alt="logo ARA 786">

**Tempo real sem abrir socket: clientes, salas, presença, quedas e reconexão com backoff — simulados de forma determinística na sua máquina.**

O ARA 786 é um laboratório de comportamento WebSocket (só stdlib do Python). Você descreve um cenário em JSON — clientes, salas, política de reconexão e uma linha do tempo de eventos (`conectar`, `mensagem`, `queda`, `presenca`, `ping`, `desconectar`) — e ele simula tudo: broadcast só para membros da sala (remetente fora), mensagem direta, presença online/ausente/offline (explícita ou por inatividade), queda com reconexão em **backoff exponencial + jitter determinístico** (hash de semente/cliente/tentativa: mesmo cenário, mesmo resultado, e clientes diferentes não voltam em manada), fila no servidor para quem está offline (com teto — estourou, perdeu) e entrega da fila na reconexão. Ideal para testar política de reconexão e tamanho de fila antes de escrever o servidor de verdade.

![print da central de rádio](assets/print.png)

## Exemplo real (demo)

`./bin/ara786 demo` simula `exemplo/cenario.json`: 5 clientes, salas `geral` e `dev`, a bia cai em t=3s (2 tentativas falham), três mensagens chegam enquanto ela está fora — a fila guarda 2, a terceira se perde — e ela reconecta na 3ª tentativa:

```text
WebSocket Lab: 5 clientes · 2 salas · 7 mensagens (1 direta(s), 0 rejeitada(s)) em 12.0s simulados
Entregas: 16 (fan-out médio 2.29) · enfileiradas 2 · entregues após reconexão 2 · perdidas 1
Quedas: 1 · tentativas de reconexão 3 · reconexões 1
Veredito: sinal com perda: fila estourou ou entrega tardia desligada
  sala geral (ana, bia, caio, enzo): 4 mensagem(ns), 9 entregas, 2 na fila, 1 perdida(s)
  sala dev (ana, caio, duda): 2 mensagem(ns), 4 entregas, 0 na fila, 0 perdida(s)
  ana: conectado/online · enviadas 3 · recebidas 4 · perdidas 0 · offline 0.0s
  bia: conectado/online · enviadas 0 · recebidas 3 · perdidas 1 · offline 3.626s
  caio: conectado/ausente · enviadas 1 · recebidas 5 · perdidas 0 · offline 0.0s
  duda: conectado/online · enviadas 2 · recebidas 1 · perdidas 0 · offline 0.0s
  enzo: conectado/ausente · enviadas 1 · recebidas 3 · perdidas 0 · offline 0.0s
```

O caderno de transmissões da demo (registro completo, via `--json` ou na interface web) mostra a queda em t=3s, as tentativas em 3.451s e 4.543s falhando e a reconexão em 6.626s com a fila entregue. O caio fica ausente porque pediu; o enzo, porque ficou 8s sem atividade (limiar de 6s).

![gráfico do espectro](assets/grafico.svg)

## O cenário

```json
{
  "semente": 786,
  "salas": ["geral", "dev"],
  "clientes": [{"id": "ana", "salas": ["geral", "dev"]},
               {"id": "bia", "salas": ["geral"]}],
  "politica": {"backoff_base_ms": 500, "backoff_max_ms": 4000, "jitter_pct": 10,
               "max_tentativas": 5, "fila_max": 2,
               "entregar_ao_reconectar": true, "limiar_ausente_s": 6},
  "eventos": [
    {"t": 0, "tipo": "conectar", "cliente": "ana"},
    {"t": 1, "tipo": "mensagem", "de": "ana", "sala": "geral", "texto": "bom dia"},
    {"t": 3, "tipo": "queda", "cliente": "bia", "falhas": 2}
  ]
}
```

- `queda.falhas`: quantas tentativas de reconexão falham antes de uma dar certo (rede instável). Esgotou `max_tentativas`, o cliente desiste e fica offline.
- Mensagem de quem não está conectado ou não é membro da sala é **rejeitada** e registrada, não derruba a simulação. Cenário estruturalmente inválido (cliente/sala desconhecidos, dois destinos etc.) é erro.
- Quem está ausente recebe, mas acumula `pendentes_leitura` até dar ping, mandar mensagem ou voltar para online.

## Como rodar (CLI)

Requer Python 3.10+ (só biblioteca padrão).

```bash
./bin/ara786 demo                          # transmissão determinística de exemplo
./bin/ara786 simular exemplo/cenario.json  # simula o seu cenário
cat cenario.json | ./bin/ara786 simular    # ou pelo stdin
./bin/ara786 simular --json cenario.json   # relatório completo (registro, mensagens…)
./bin/ara786 grafico assets/grafico.svg    # regenera o espectro SVG (determinístico)
./bin/ara786 serve                         # interface web local
./bin/ara786 --version
```

## Interface web

`./bin/ara786 serve` abre a **central de rádio amador** em <http://127.0.0.1:7860>: transceptor de bancada com dial de frequência (cada sala é uma frequência — clique e a agulha sintoniza), VU meter, alto-falante furado, botões giratórios, antenas e LEDs de presença dos operadores. Edite o cenário em JSON e aperte o **PTT** para transmitir: o caderno de transmissões mostra a linha do tempo inteira.

API JSON (só localhost):

- `GET /api/health` → `{"ok":true,"agente":"ara786","versao":"1.0.0","porta":7860}`
- `GET /api/demo` → relatório da demo
- `POST /api/simular` com o cenário em JSON → relatório completo

## Testes

```bash
make test    # python3 -m unittest discover -s tests -v
make check   # testes + gráfico byte a byte + demo + exemplo
```

## Privacidade

Tudo roda localmente: sem rede externa, sem CDN, sem telemetria e sem dependências. O servidor escuta só em `127.0.0.1:7860` e nenhum socket WebSocket de verdade é aberto — é simulação determinística, os seus cenários nunca saem da máquina.

## Licença

MIT © 2026 allyxzs. Família ARA 7xx — Engenharia & Qualidade.

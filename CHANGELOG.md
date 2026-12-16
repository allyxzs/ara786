# Changelog

## 1.0.0 — 2026-12-16

- Simulação determinística de WebSocket: clientes, salas, broadcast, mensagens diretas e presença online/ausente/offline (explícita e por inatividade).
- Queda e reconexão com backoff exponencial + jitter determinístico por semente/cliente/tentativa, fila offline com teto e contagem de perdas.
- Interface central de rádio amador em 127.0.0.1:7860 (dial, VU meter, antenas, PTT), CLI e API JSON.

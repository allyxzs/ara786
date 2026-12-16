"""ARA 786 — Py WebSocket Lab: simulação determinística de tempo real.

Simula, sem abrir socket nenhum, o comportamento de um sistema WebSocket:
clientes que conectam, entram em salas, fazem broadcast, ficam ausentes,
caem e reconectam com backoff exponencial + jitter determinístico
(derivado de semente/cliente/tentativa via SHA-256, sem relógio nem
aleatoriedade de verdade). Mensagens para quem está offline vão para uma
fila no servidor (com teto) e são entregues na reconexão — ou se perdem
quando a fila enche ou a política desliga a entrega tardia.

Tudo local/offline, só biblioteca padrão.
"""
from __future__ import annotations

import hashlib
import heapq
import json

POLITICA_PADRAO = {
    "backoff_base_ms": 500,
    "backoff_max_ms": 8000,
    "jitter_pct": 20,
    "max_tentativas": 5,
    "fila_max": 10,
    "entregar_ao_reconectar": True,
    "limiar_ausente_s": 30,
}

_TIPOS = {"conectar", "desconectar", "queda", "mensagem", "presenca", "ping"}


def atraso_reconexao_ms(tentativa: int, cliente: str, semente: int = 786,
                        base_ms: int = 500, max_ms: int = 8000,
                        jitter_pct: float = 20) -> int:
    """Backoff exponencial com teto e jitter determinístico.

    tentativa 0 -> ~base, 1 -> ~2*base, 2 -> ~4*base... sempre <= max_ms
    (o jitter é aplicado antes do teto). O jitter sai de um hash de
    (semente, cliente, tentativa): mesma entrada, mesmo atraso, sempre —
    e clientes diferentes espalham as tentativas em vez de voltarem em
    manada no mesmo instante.
    """
    if tentativa < 0:
        raise ValueError("tentativa não pode ser negativa")
    bruto = base_ms * (2 ** tentativa)
    digest = hashlib.sha256(f"{semente}:{cliente}:{tentativa}".encode()).digest()
    fracao = int.from_bytes(digest[:4], "big") / 0xFFFFFFFF  # 0..1
    fator = 1.0 + (fracao * 2 - 1) * (jitter_pct / 100.0)
    return max(1, min(max_ms, round(bruto * fator)))


def _validar(cenario: dict) -> dict:
    if not isinstance(cenario, dict):
        raise ValueError("cenário precisa ser um objeto JSON")
    clientes = cenario.get("clientes")
    if not isinstance(clientes, list) or not clientes:
        raise ValueError("cenário precisa de 'clientes' (lista não vazia)")
    ids = []
    for c in clientes:
        if not isinstance(c, dict) or not str(c.get("id", "")).strip():
            raise ValueError("cada cliente precisa de 'id'")
        if c["id"] in ids:
            raise ValueError(f"cliente duplicado: {c['id']}")
        ids.append(c["id"])
        if c.get("presenca", "online") not in ("online", "ausente"):
            raise ValueError(f"presença inválida para {c['id']}: {c.get('presenca')}")
    salas = cenario.get("salas")
    if salas is None:
        salas = sorted({s for c in clientes for s in c.get("salas", [])})
    if not isinstance(salas, list) or len(set(salas)) != len(salas):
        raise ValueError("'salas' precisa ser lista sem duplicatas")
    for c in clientes:
        for s in c.get("salas", []):
            if s not in salas:
                raise ValueError(f"cliente {c['id']} em sala inexistente: {s}")
    eventos = cenario.get("eventos", [])
    if not isinstance(eventos, list):
        raise ValueError("'eventos' precisa ser uma lista")
    for ev in eventos:
        if not isinstance(ev, dict):
            raise ValueError("cada evento precisa ser um objeto")
        t = ev.get("t")
        if not isinstance(t, (int, float)) or isinstance(t, bool) or t < 0:
            raise ValueError(f"evento com 't' inválido: {ev}")
        tipo = ev.get("tipo")
        if tipo not in _TIPOS:
            raise ValueError(f"tipo de evento desconhecido: {tipo!r}")
        quem = ev.get("cliente") or ev.get("de")
        if quem not in ids:
            raise ValueError(f"evento de cliente desconhecido: {quem!r}")
        if tipo == "mensagem":
            if bool(ev.get("sala")) == bool(ev.get("para")):
                raise ValueError("mensagem precisa de exatamente um destino: 'sala' ou 'para'")
            if ev.get("sala") and ev["sala"] not in salas:
                raise ValueError(f"mensagem para sala inexistente: {ev['sala']}")
            if ev.get("para") and ev["para"] not in ids:
                raise ValueError(f"mensagem direta para cliente desconhecido: {ev['para']}")
            if not isinstance(ev.get("texto", ""), str):
                raise ValueError("'texto' da mensagem precisa ser texto")
        if tipo == "presenca" and ev.get("estado") not in ("online", "ausente"):
            raise ValueError(f"estado de presença inválido: {ev.get('estado')!r}")
        if tipo == "queda":
            falhas = ev.get("falhas", 0)
            if not isinstance(falhas, int) or isinstance(falhas, bool) or falhas < 0:
                raise ValueError("'falhas' da queda precisa ser inteiro >= 0")
    politica = dict(POLITICA_PADRAO)
    politica.update(cenario.get("politica") or {})
    for chave in ("backoff_base_ms", "backoff_max_ms", "max_tentativas", "fila_max"):
        if not isinstance(politica[chave], int) or politica[chave] < 0:
            raise ValueError(f"política {chave} precisa ser inteiro >= 0")
    if politica["backoff_base_ms"] < 1 or politica["max_tentativas"] < 1:
        raise ValueError("backoff_base_ms e max_tentativas precisam ser >= 1")
    if not (0 <= politica["jitter_pct"] <= 100):
        raise ValueError("jitter_pct precisa estar entre 0 e 100")
    return {"semente": int(cenario.get("semente", 786)), "salas": salas,
            "clientes": clientes, "eventos": eventos, "politica": politica}


def simular(cenario: dict) -> dict:
    """Roda a linha do tempo do cenário e devolve o relatório completo."""
    cfg = _validar(cenario)
    pol, semente = cfg["politica"], cfg["semente"]

    estado = {}
    for c in cfg["clientes"]:
        estado[c["id"]] = {
            "id": c["id"], "salas": list(c.get("salas", [])),
            "estado": "desconectado", "presenca": c.get("presenca", "online"),
            "fila": [], "recebidas": 0, "pendentes_leitura": 0,
            "enfileiradas": 0, "perdidas": 0, "quedas": 0, "tentativas": 0,
            "reconexoes": 0, "tempo_offline_s": 0.0, "_offline_desde": None,
            "ultima_atividade_s": None, "enviadas": 0,
        }
    salas_stats = {s: {"sala": s, "membros": [c["id"] for c in cfg["clientes"]
                                              if s in c.get("salas", [])],
                       "mensagens": 0, "entregas": 0, "enfileiradas": 0,
                       "perdidas": 0} for s in cfg["salas"]}
    mensagens, registro = [], []
    totais = {"mensagens": 0, "rejeitadas": 0, "entregas": 0, "enfileiradas": 0,
              "entregues_apos_reconexao": 0, "perdidas": 0, "quedas": 0,
              "tentativas": 0, "reconexoes": 0, "diretas": 0}

    def log(t, texto):
        registro.append({"t": round(t, 3), "texto": texto})

    def entregar(cli, msg, t, apos_reconexao=False):
        cli["recebidas"] += 1
        totais["entregas"] += 1
        if apos_reconexao:
            totais["entregues_apos_reconexao"] += 1
        if cli["presenca"] == "ausente":
            cli["pendentes_leitura"] += 1
        msg["entregues"].append(cli["id"])

    def voltar(cli, t, como):
        if cli["_offline_desde"] is not None:
            cli["tempo_offline_s"] += t - cli["_offline_desde"]
            cli["_offline_desde"] = None
        cli["estado"] = "conectado"
        cli["presenca"] = "online"
        cli["ultima_atividade_s"] = t
        log(t, f"{cli['id']} {como}")
        fila, cli["fila"] = cli["fila"], []
        for msg in fila:
            entregar(cli, msg, t, apos_reconexao=True)
            log(t, f"fila entregue a {cli['id']}: \"{msg['texto']}\" (de {msg['de']})")

    # Fila de eventos: (t, ordem, evento). Tentativas de reconexão entram
    # na mesma fila, intercaladas com os eventos do cenário.
    fila_ev, ordem = [], 0
    for ev in cfg["eventos"]:
        heapq.heappush(fila_ev, (float(ev["t"]), ordem, ev))
        ordem += 1
    fim = 0.0
    while fila_ev:
        t, _, ev = heapq.heappop(fila_ev)
        fim = max(fim, t)
        tipo = ev["tipo"]
        if tipo == "_tentativa":
            cli = estado[ev["cliente"]]
            if cli["estado"] != "reconectando":
                continue
            cli["tentativas"] += 1
            totais["tentativas"] += 1
            if ev["falhas_restantes"] > 0 or ev["tentativa"] < ev["falhas"]:
                log(t, f"tentativa {ev['tentativa'] + 1} de {cli['id']} falhou")
                proxima = ev["tentativa"] + 1
                if proxima >= pol["max_tentativas"]:
                    cli["estado"] = "desconectado"
                    log(t, f"{cli['id']} desistiu após {pol['max_tentativas']} tentativas")
                else:
                    atraso = atraso_reconexao_ms(
                        proxima, cli["id"], semente, pol["backoff_base_ms"],
                        pol["backoff_max_ms"], pol["jitter_pct"])
                    heapq.heappush(fila_ev, (t + atraso / 1000.0, ordem,
                                             {"tipo": "_tentativa", "cliente": cli["id"],
                                              "tentativa": proxima, "falhas": ev["falhas"],
                                              "falhas_restantes": ev["falhas"] - proxima}))
                    ordem += 1
            else:
                cli["reconexoes"] += 1
                totais["reconexoes"] += 1
                voltar(cli, t, f"reconectou (tentativa {ev['tentativa'] + 1})")
            continue

        quem = ev.get("cliente") or ev.get("de")
        cli = estado[quem]
        if tipo == "conectar":
            if cli["estado"] == "conectado":
                log(t, f"{quem} já estava conectado")
            else:
                voltar(cli, t, "conectou")
        elif tipo == "desconectar":
            if cli["estado"] != "desconectado":
                cli["estado"] = "desconectado"
                cli["_offline_desde"] = t
                log(t, f"{quem} desconectou (sem reconexão automática)")
        elif tipo == "queda":
            if cli["estado"] != "conectado":
                log(t, f"queda ignorada: {quem} não estava conectado")
            else:
                cli["estado"] = "reconectando"
                cli["_offline_desde"] = t
                cli["quedas"] += 1
                totais["quedas"] += 1
                atraso = atraso_reconexao_ms(
                    0, quem, semente, pol["backoff_base_ms"],
                    pol["backoff_max_ms"], pol["jitter_pct"])
                log(t, f"conexão de {quem} caiu; 1ª tentativa em {atraso} ms "
                       f"(backoff {pol['backoff_base_ms']} ms, jitter ±{pol['jitter_pct']}%)")
                heapq.heappush(fila_ev, (t + atraso / 1000.0, ordem,
                                         {"tipo": "_tentativa", "cliente": quem,
                                          "tentativa": 0, "falhas": ev.get("falhas", 0),
                                          "falhas_restantes": ev.get("falhas", 0)}))
                ordem += 1
        elif tipo == "ping":
            if cli["estado"] == "conectado":
                cli["ultima_atividade_s"] = t
                if cli["presenca"] == "ausente":
                    cli["presenca"] = "online"
                    cli["pendentes_leitura"] = 0
                log(t, f"ping de {quem} (presença: online)")
        elif tipo == "presenca":
            cli["presenca"] = ev["estado"]
            if ev["estado"] == "online":
                cli["ultima_atividade_s"] = t
                cli["pendentes_leitura"] = 0
            log(t, f"{quem} agora está {ev['estado']}")
        elif tipo == "mensagem":
            msg = {"id": len(mensagens) + 1, "t": round(t, 3), "de": quem,
                   "sala": ev.get("sala"), "para": ev.get("para"),
                   "texto": ev.get("texto", ""), "entregues": [],
                   "enfileiradas": [], "perdidas": [], "rejeitada": None}
            mensagens.append(msg)
            if cli["estado"] != "conectado":
                msg["rejeitada"] = f"{quem} não está conectado"
            elif ev.get("sala") and ev["sala"] not in cli["salas"]:
                msg["rejeitada"] = f"{quem} não é membro da sala {ev['sala']}"
            if msg["rejeitada"]:
                totais["rejeitadas"] += 1
                log(t, f"mensagem rejeitada: {msg['rejeitada']}")
                continue
            cli["enviadas"] += 1
            cli["ultima_atividade_s"] = t
            if cli["presenca"] == "ausente":
                cli["presenca"] = "online"
                cli["pendentes_leitura"] = 0
            totais["mensagens"] += 1
            if ev.get("para"):
                totais["diretas"] += 1
                destinatarios = [ev["para"]]
                destino = f"direta p/ {ev['para']}"
            else:
                st = salas_stats[ev["sala"]]
                st["mensagens"] += 1
                destinatarios = [m for m in st["membros"] if m != quem]
                destino = f"sala {ev['sala']}"
            for dest_id in destinatarios:
                dest = estado[dest_id]
                if dest["estado"] == "conectado":
                    entregar(dest, msg, t)
                    if ev.get("sala"):
                        salas_stats[ev["sala"]]["entregas"] += 1
                elif pol["entregar_ao_reconectar"] and len(dest["fila"]) < pol["fila_max"]:
                    dest["fila"].append(msg)
                    dest["enfileiradas"] += 1
                    totais["enfileiradas"] += 1
                    msg["enfileiradas"].append(dest_id)
                    if ev.get("sala"):
                        salas_stats[ev["sala"]]["enfileiradas"] += 1
                else:
                    dest["perdidas"] += 1
                    totais["perdidas"] += 1
                    msg["perdidas"].append(dest_id)
                    if ev.get("sala"):
                        salas_stats[ev["sala"]]["perdidas"] += 1
            log(t, f"{quem} → {destino}: \"{msg['texto']}\" "
                   f"(entregues {len(msg['entregues'])}, fila {len(msg['enfileiradas'])}, "
                   f"perdidas {len(msg['perdidas'])})")

    clientes_out = []
    for cid in sorted(estado):
        cli = estado[cid]
        if cli["_offline_desde"] is not None:
            cli["tempo_offline_s"] += max(0.0, fim - cli["_offline_desde"])
        presenca_final = cli["presenca"]
        if cli["estado"] != "conectado":
            presenca_final = "offline"
        elif (presenca_final == "online" and cli["ultima_atividade_s"] is not None
              and fim - cli["ultima_atividade_s"] > pol["limiar_ausente_s"]):
            presenca_final = "ausente"
        clientes_out.append({
            "id": cid, "salas": cli["salas"], "estado": cli["estado"],
            "presenca": presenca_final, "enviadas": cli["enviadas"],
            "recebidas": cli["recebidas"],
            "pendentes_leitura": cli["pendentes_leitura"],
            "enfileiradas": cli["enfileiradas"], "perdidas": cli["perdidas"],
            "fila_pendente": len(cli["fila"]), "quedas": cli["quedas"],
            "tentativas": cli["tentativas"], "reconexoes": cli["reconexoes"],
            "tempo_offline_s": round(cli["tempo_offline_s"], 3),
        })
    totais["clientes"] = len(clientes_out)
    totais["salas"] = len(cfg["salas"])
    totais["fanout_medio"] = (round(totais["entregas"] / totais["mensagens"], 2)
                              if totais["mensagens"] else 0.0)
    totais["duracao_s"] = round(fim, 3)
    if totais["perdidas"]:
        veredito = "sinal com perda: fila estourou ou entrega tardia desligada"
    elif totais["reconexoes"]:
        veredito = "caiu, mas o backoff trouxe todo mundo de volta sem perda"
    elif totais["quedas"]:
        veredito = "queda sem reconexão: confira max_tentativas e a rede"
    else:
        veredito = "transmissão limpa, sem quedas"
    return {"semente": semente, "politica": pol, "totais": totais,
            "veredito": veredito, "clientes": clientes_out,
            "salas": [salas_stats[s] for s in cfg["salas"]],
            "mensagens": mensagens, "registro": registro}


CENARIO_DEMO = {
    "semente": 786,
    "salas": ["geral", "dev"],
    "clientes": [
        {"id": "ana", "salas": ["geral", "dev"]},
        {"id": "bia", "salas": ["geral"]},
        {"id": "caio", "salas": ["geral", "dev"]},
        {"id": "duda", "salas": ["dev"]},
        {"id": "enzo", "salas": ["geral"]},
    ],
    "politica": {"backoff_base_ms": 500, "backoff_max_ms": 4000, "jitter_pct": 10,
                 "max_tentativas": 5, "fila_max": 2,
                 "entregar_ao_reconectar": True, "limiar_ausente_s": 6},
    "eventos": [
        {"t": 0, "tipo": "conectar", "cliente": "ana"},
        {"t": 0, "tipo": "conectar", "cliente": "bia"},
        {"t": 0, "tipo": "conectar", "cliente": "caio"},
        {"t": 0, "tipo": "conectar", "cliente": "duda"},
        {"t": 0, "tipo": "conectar", "cliente": "enzo"},
        {"t": 1, "tipo": "mensagem", "de": "ana", "sala": "geral",
         "texto": "bom dia, câmbio"},
        {"t": 2, "tipo": "mensagem", "de": "duda", "sala": "dev",
         "texto": "deploy às 10h, câmbio"},
        {"t": 3, "tipo": "queda", "cliente": "bia", "falhas": 2},
        {"t": 3.5, "tipo": "mensagem", "de": "ana", "sala": "geral",
         "texto": "bia, tá aí?"},
        {"t": 4, "tipo": "mensagem", "de": "enzo", "sala": "geral",
         "texto": "acho que a bia caiu"},
        {"t": 4.5, "tipo": "mensagem", "de": "caio", "sala": "geral",
         "texto": "terceira chamada pra bia"},
        {"t": 8, "tipo": "presenca", "cliente": "caio", "estado": "ausente"},
        {"t": 9, "tipo": "mensagem", "de": "ana", "sala": "dev",
         "texto": "revisem o PR, por favor"},
        {"t": 12, "tipo": "mensagem", "de": "duda", "para": "ana",
         "texto": "fechado, câmbio final"},
    ],
}


def relatorio_demo() -> dict:
    return simular(json.loads(json.dumps(CENARIO_DEMO)))


def resumo_texto(rel: dict) -> str:
    t = rel["totais"]
    linhas = [
        f"WebSocket Lab: {t['clientes']} clientes · {t['salas']} salas · "
        f"{t['mensagens']} mensagens ({t['diretas']} direta(s), "
        f"{t['rejeitadas']} rejeitada(s)) em {t['duracao_s']}s simulados",
        f"Entregas: {t['entregas']} (fan-out médio {t['fanout_medio']}) · "
        f"enfileiradas {t['enfileiradas']} · entregues após reconexão "
        f"{t['entregues_apos_reconexao']} · perdidas {t['perdidas']}",
        f"Quedas: {t['quedas']} · tentativas de reconexão {t['tentativas']} · "
        f"reconexões {t['reconexoes']}",
        f"Veredito: {rel['veredito']}",
    ]
    for s in rel["salas"]:
        linhas.append(
            f"  sala {s['sala']} ({', '.join(s['membros'])}): {s['mensagens']} "
            f"mensagem(ns), {s['entregas']} entregas, {s['enfileiradas']} na fila, "
            f"{s['perdidas']} perdida(s)")
    for c in rel["clientes"]:
        linhas.append(
            f"  {c['id']}: {c['estado']}/{c['presenca']} · enviadas {c['enviadas']} · "
            f"recebidas {c['recebidas']} · perdidas {c['perdidas']} · "
            f"offline {c['tempo_offline_s']}s")
    return "\n".join(linhas) + "\n"


def grafico_svg() -> str:
    """Espectro determinístico da demo: por sala, barras empilhadas de
    entregas/fila/perdidas; abaixo, a curva de backoff da bia."""
    rel = relatorio_demo()
    pol = rel["politica"]
    partes = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="820" height="360" viewBox="0 0 820 360">',
        '<rect width="820" height="360" fill="#1d2417"/>',
        '<text x="28" y="40" font-family="Verdana,sans-serif" font-size="20" fill="#f2e8c9">'
        'ARA 786 — espectro da demo (salas e backoff)</text>',
        f'<text x="28" y="64" font-family="Verdana,sans-serif" font-size="13" fill="#b9c29a">'
        f'entregas {rel["totais"]["entregas"]} · fila {rel["totais"]["enfileiradas"]} · '
        f'perdidas {rel["totais"]["perdidas"]} · reconexões {rel["totais"]["reconexoes"]}</text>',
    ]
    cores = [("#e8b33d", "entregas"), ("#7fb069", "enfileiradas"), ("#c75146", "perdidas")]
    maximo = max(1, max(s["entregas"] + s["enfileiradas"] + s["perdidas"]
                        for s in rel["salas"]))
    for i, s in enumerate(rel["salas"]):
        y = 104 + i * 62
        partes.append(f'<text x="28" y="{y + 20}" font-family="monospace" font-size="15" '
                      f'fill="#f2e8c9">sala {s["sala"]}</text>')
        x = 150
        for cor, chave in cores:
            largura = round(560 * s[chave] / maximo)
            if largura:
                partes.append(f'<rect x="{x}" y="{y}" width="{largura}" height="26" fill="{cor}"/>')
                partes.append(f'<text x="{x + largura // 2}" y="{y + 18}" text-anchor="middle" '
                              f'font-family="Verdana,sans-serif" font-size="13" '
                              f'fill="#1d2417">{s[chave]}</text>')
                x += largura
    lx = 150
    for cor, rotulo in cores:
        partes.append(f'<rect x="{lx}" y="232" width="14" height="14" fill="{cor}"/>')
        partes.append(f'<text x="{lx + 20}" y="244" font-family="Verdana,sans-serif" '
                      f'font-size="13" fill="#f2e8c9">{rotulo}</text>')
        lx += 150
    # Curva de backoff (tentativas 0..4 da bia, semente da demo)
    atrasos = [atraso_reconexao_ms(k, "bia", rel["semente"], pol["backoff_base_ms"],
                                   pol["backoff_max_ms"], pol["jitter_pct"])
               for k in range(5)]
    partes.append('<text x="28" y="288" font-family="Verdana,sans-serif" font-size="14" '
                  'fill="#f2e8c9">backoff da bia (ms por tentativa):</text>')
    pontos = []
    for k, ms in enumerate(atrasos):
        x = 180 + k * 130
        y = 338 - round(44 * ms / max(atrasos))
        pontos.append(f"{x},{y}")
        partes.append(f'<circle cx="{x}" cy="{y}" r="6" fill="#e8b33d"/>')
        partes.append(f'<text x="{x}" y="{y - 12}" text-anchor="middle" '
                      f'font-family="monospace" font-size="13" fill="#f2e8c9">{ms}</text>')
    partes.append(f'<polyline points="{" ".join(pontos)}" fill="none" '
                  f'stroke="#7fb069" stroke-width="3"/>')
    partes.append("</svg>")
    return "\n".join(partes) + "\n"

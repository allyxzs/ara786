import copy
import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from websocket_lab.core import (CENARIO_DEMO, atraso_reconexao_ms, grafico_svg,
                                relatorio_demo, simular)
from websocket_lab.server import criar_servidor

RAIZ = os.path.join(os.path.dirname(__file__), "..")


def cenario(eventos, politica=None, clientes=None, salas=("geral",)):
    base = {"semente": 786, "salas": list(salas),
            "clientes": clientes or [{"id": "ana", "salas": ["geral"]},
                                     {"id": "bia", "salas": ["geral"]}],
            "eventos": eventos}
    if politica:
        base["politica"] = politica
    return base


CONECTA2 = [{"t": 0, "tipo": "conectar", "cliente": "ana"},
            {"t": 0, "tipo": "conectar", "cliente": "bia"}]


class TestBackoff(unittest.TestCase):
    def test_exponencial_com_teto_e_jitter(self):
        atrasos = [atraso_reconexao_ms(k, "bia", 786, 500, 4000, 10)
                   for k in range(5)]
        self.assertEqual(atrasos, [451, 1092, 2083, 4000, 4000])
        for k, ms in enumerate(atrasos[:3]):
            bruto = 500 * 2 ** k
            self.assertTrue(bruto * 0.9 <= ms <= bruto * 1.1)

    def test_deterministico_e_espalha_clientes(self):
        self.assertEqual(atraso_reconexao_ms(2, "ana"), atraso_reconexao_ms(2, "ana"))
        valores = {atraso_reconexao_ms(2, c) for c in ("ana", "bia", "caio", "duda")}
        self.assertGreater(len(valores), 1)  # sem manada no mesmo instante

    def test_sem_jitter_eh_exato(self):
        self.assertEqual([atraso_reconexao_ms(k, "x", 1, 250, 10000, 0)
                          for k in range(4)], [250, 500, 1000, 2000])
        with self.assertRaises(ValueError):
            atraso_reconexao_ms(-1, "x")


class TestSimulacao(unittest.TestCase):
    def test_demo_totais(self):
        t = relatorio_demo()["totais"]
        self.assertEqual((t["clientes"], t["salas"], t["mensagens"], t["diretas"]),
                         (5, 2, 7, 1))
        self.assertEqual((t["entregas"], t["enfileiradas"],
                          t["entregues_apos_reconexao"], t["perdidas"]),
                         (16, 2, 2, 1))
        self.assertEqual((t["quedas"], t["tentativas"], t["reconexoes"]), (1, 3, 1))
        self.assertEqual(t["fanout_medio"], 2.29)

    def test_demo_presenca_e_clientes(self):
        clientes = {c["id"]: c for c in relatorio_demo()["clientes"]}
        self.assertEqual(clientes["bia"]["tempo_offline_s"], 3.626)
        self.assertEqual(clientes["bia"]["perdidas"], 1)  # fila_max=2 estourou
        self.assertEqual(clientes["caio"]["presenca"], "ausente")   # explícita
        self.assertEqual(clientes["caio"]["pendentes_leitura"], 1)
        self.assertEqual(clientes["enzo"]["presenca"], "ausente")   # inatividade
        self.assertEqual(clientes["ana"]["presenca"], "online")

    def test_broadcast_exclui_remetente_e_nao_membros(self):
        rel = simular(cenario(CONECTA2 + [
            {"t": 1, "tipo": "mensagem", "de": "ana", "sala": "geral", "texto": "oi"}],
            clientes=[{"id": "ana", "salas": ["geral"]},
                      {"id": "bia", "salas": ["geral"]},
                      {"id": "caio", "salas": []}]))
        self.assertEqual(rel["mensagens"][0]["entregues"], ["bia"])
        self.assertEqual(rel["totais"]["entregas"], 1)

    def test_fila_entrega_na_reconexao(self):
        rel = simular(cenario(CONECTA2 + [
            {"t": 1, "tipo": "queda", "cliente": "bia", "falhas": 0},
            {"t": 1.1, "tipo": "mensagem", "de": "ana", "sala": "geral",
             "texto": "volta logo"}]))
        t = rel["totais"]
        self.assertEqual((t["enfileiradas"], t["entregues_apos_reconexao"],
                          t["perdidas"], t["reconexoes"]), (1, 1, 0, 1))

    def test_sem_entrega_tardia_perde(self):
        rel = simular(cenario(CONECTA2 + [
            {"t": 1, "tipo": "queda", "cliente": "bia"},
            {"t": 1.1, "tipo": "mensagem", "de": "ana", "sala": "geral",
             "texto": "oi"}],
            politica={"entregar_ao_reconectar": False}))
        self.assertEqual((rel["totais"]["perdidas"], rel["totais"]["enfileiradas"]),
                         (1, 0))

    def test_max_tentativas_desiste(self):
        rel = simular(cenario(CONECTA2 + [
            {"t": 1, "tipo": "queda", "cliente": "bia", "falhas": 99}],
            politica={"max_tentativas": 3, "jitter_pct": 0}))
        bia = {c["id"]: c for c in rel["clientes"]}["bia"]
        self.assertEqual((bia["tentativas"], bia["reconexoes"], bia["estado"],
                          bia["presenca"]), (3, 0, "desconectado", "offline"))
        # caiu em t=1, tentativas em +0.5/+1/+2 -> fim 4.5, offline 3.5s
        self.assertEqual(bia["tempo_offline_s"], 3.5)

    def test_desconectar_nao_reconecta_e_mensagem_rejeitada(self):
        rel = simular(cenario(CONECTA2 + [
            {"t": 1, "tipo": "desconectar", "cliente": "bia"},
            {"t": 2, "tipo": "mensagem", "de": "bia", "sala": "geral",
             "texto": "ainda aqui?"}]))
        self.assertEqual(rel["totais"]["tentativas"], 0)
        self.assertEqual(rel["totais"]["rejeitadas"], 1)
        self.assertIn("não está conectado", rel["mensagens"][0]["rejeitada"])

    def test_mensagem_fora_da_sala_rejeitada_e_direta(self):
        rel = simular(cenario(CONECTA2 + [
            {"t": 1, "tipo": "mensagem", "de": "ana", "para": "bia", "texto": "psiu"}],
            clientes=[{"id": "ana", "salas": []}, {"id": "bia", "salas": ["geral"]}]))
        self.assertEqual(rel["totais"]["diretas"], 1)
        self.assertEqual(rel["mensagens"][0]["entregues"], ["bia"])

    def test_ping_reativa_presenca(self):
        rel = simular(cenario(CONECTA2 + [
            {"t": 1, "tipo": "presenca", "cliente": "bia", "estado": "ausente"},
            {"t": 2, "tipo": "mensagem", "de": "ana", "sala": "geral", "texto": "oi"},
            {"t": 3, "tipo": "ping", "cliente": "bia"}]))
        bia = {c["id"]: c for c in rel["clientes"]}["bia"]
        self.assertEqual((bia["presenca"], bia["pendentes_leitura"]), ("online", 0))

    def test_validacao(self):
        with self.assertRaises(ValueError):
            simular({"clientes": []})
        with self.assertRaises(ValueError):  # duplicado
            simular(cenario([], clientes=[{"id": "ana"}, {"id": "ana"}]))
        with self.assertRaises(ValueError):  # sala inexistente
            simular(cenario([], clientes=[{"id": "ana", "salas": ["x"]}]))
        with self.assertRaises(ValueError):  # tipo desconhecido
            simular(cenario([{"t": 0, "tipo": "explodir", "cliente": "ana"}]))
        with self.assertRaises(ValueError):  # dois destinos
            simular(cenario([{"t": 0, "tipo": "mensagem", "de": "ana",
                              "sala": "geral", "para": "bia", "texto": "oi"}]))
        with self.assertRaises(ValueError):  # política inválida
            simular(cenario([], politica={"jitter_pct": 200}))

    def test_demo_igual_exemplo_e_deterministica(self):
        with open(os.path.join(RAIZ, "exemplo", "cenario.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f), CENARIO_DEMO)
        self.assertEqual(relatorio_demo(), relatorio_demo())
        copia = copy.deepcopy(CENARIO_DEMO)
        simular(copia)
        self.assertEqual(copia, CENARIO_DEMO)  # não muta a entrada

    def test_grafico_deterministico_e_asset(self):
        self.assertEqual(grafico_svg(), grafico_svg())
        with open(os.path.join(RAIZ, "assets", "grafico.svg"), encoding="utf-8") as f:
            self.assertEqual(f.read(), grafico_svg())


class TestServidor(unittest.TestCase):
    def test_health_demo_simular_pagina(self):
        srv = criar_servidor(0)
        porta = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/health") as r:
                health = json.load(r)
            self.assertEqual((health["ok"], health["agente"], health["porta"]),
                             (True, "ara786", 7860))
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/demo") as r:
                self.assertEqual(json.load(r)["totais"]["entregas"], 16)
            req = urllib.request.Request(
                f"http://127.0.0.1:{porta}/api/simular",
                data=json.dumps(cenario(CONECTA2 + [
                    {"t": 1, "tipo": "mensagem", "de": "ana", "sala": "geral",
                     "texto": "oi"}])).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req) as r:
                self.assertEqual(json.load(r)["totais"]["entregas"], 1)
            req = urllib.request.Request(
                f"http://127.0.0.1:{porta}/api/simular", data=b'{"clientes":[]}',
                headers={"Content-Type": "application/json"})
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(req)
            self.assertEqual(ctx.exception.code, 400)
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/") as r:
                pagina = r.read().decode()
            self.assertIn("Py WebSocket Lab", pagina)
            self.assertIn("PTT", pagina)
        finally:
            srv.shutdown()


if __name__ == "__main__":
    unittest.main()

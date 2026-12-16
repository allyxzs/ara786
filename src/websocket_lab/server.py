import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .core import relatorio_demo, simular
from .web import pagina_html

PORTA = 7860


class Manipulador(BaseHTTPRequestHandler):
    def _json(self, valor, status=200):
        corpo = json.dumps(valor, ensure_ascii=False, indent=2).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        if self.path == "/":
            corpo = pagina_html().encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
        elif self.path == "/api/health":
            self._json({"ok": True, "agente": "ara786", "versao": "1.0.0", "porta": PORTA})
        elif self.path == "/api/demo":
            self._json(relatorio_demo())
        else:
            self._json({"erro": "não encontrado"}, 404)

    def do_POST(self):
        if self.path != "/api/simular":
            self._json({"erro": "não encontrado"}, 404)
            return
        tamanho = min(int(self.headers.get("Content-Length", 0)), 2_000_000)
        try:
            dados = json.loads(self.rfile.read(tamanho) or b"{}")
            cenario = dados.get("cenario", dados) if isinstance(dados, dict) else dados
            self._json(simular(cenario))
        except (ValueError, TypeError) as e:
            self._json({"erro": f"cenário/JSON inválido: {e}"}, 400)

    def log_message(self, *args):
        pass


def criar_servidor(porta=PORTA):
    return ThreadingHTTPServer(("127.0.0.1", porta), Manipulador)


def servir():
    print(f"ARA 786 Py WebSocket Lab em http://127.0.0.1:{PORTA} (só localhost)")
    criar_servidor().serve_forever()

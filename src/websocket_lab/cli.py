import json
import sys

from .core import grafico_svg, relatorio_demo, resumo_texto, simular
from .server import PORTA, servir

VERSAO = "1.0.0"
USO = f"""ARA 786 — Py WebSocket Lab (central de rádio amador)
Simula clientes, salas, presença, quedas e reconexão com backoff. Nada sai da máquina.

Uso:
  ara786 demo                     transmissão determinística de exemplo
  ara786 simular [cenario.json]   simula um cenário (sem arquivo: stdin)
  ara786 simular --json arq       relatório completo em JSON
  ara786 grafico [arquivo]        gera o SVG do espectro (ou stdout)
  ara786 serve                    interface web em http://127.0.0.1:{PORTA}
  ara786 --version | --help
"""


def main(argv=None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("--help", "-h", "ajuda"):
        print(USO)
        return 0
    comando, resto = args[0], args[1:]
    try:
        if comando in ("--version", "-v"):
            print("ara786", VERSAO)
        elif comando == "demo":
            print(resumo_texto(relatorio_demo()), end="")
        elif comando == "grafico":
            if resto:
                with open(resto[0], "w", encoding="utf-8") as f:
                    f.write(grafico_svg())
            else:
                print(grafico_svg(), end="")
        elif comando == "serve":
            servir()
        elif comando == "simular":
            json_out = "--json" in resto
            resto = [a for a in resto if a != "--json"]
            texto = (open(resto[0], encoding="utf-8").read()
                     if resto and resto[0] != "-" else sys.stdin.read())
            rel = simular(json.loads(texto))
            if json_out:
                print(json.dumps(rel, ensure_ascii=False, indent=2))
            else:
                print(resumo_texto(rel), end="")
        else:
            print("comando desconhecido:", comando, file=sys.stderr)
            print(USO)
            return 1
    except (ValueError, OSError) as e:
        print("erro:", e, file=sys.stderr)
        return 1
    return 0

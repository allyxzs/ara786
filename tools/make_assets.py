#!/usr/bin/env python3
"""Gera assets/print.png e assets/demo.gif (820x460): central de rádio
amador do ARA 786 — no GIF a agulha do dial varre as frequências, o VU
balança, as ondas saem da antena e o caderno de transmissões enche."""
import math
import os

from PIL import Image, ImageDraw, ImageFont

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
W, H = 820, 460
FUNDO = (20, 26, 16)
PAINEL = (52, 64, 38)
PAINEL_ESC = (35, 43, 23)
CREME = (242, 232, 201)
AMBAR = (232, 179, 61)
VERDE = (155, 225, 93)
VERMELHO = (199, 81, 70)
SUAVE = (185, 194, 154)

LOG = [
    "[ 1.00s] ana → sala geral: \"bom dia, câmbio\"",
    "[ 3.00s] conexão de bia caiu; 1ª tentativa em 451 ms",
    "[ 4.50s] caio → geral: terceira chamada (fila cheia: 1 perdida)",
    "[ 6.63s] bia reconectou (tentativa 3) · fila entregue: 2",
    "[12.00s] duda → direta p/ ana: \"fechado, câmbio final\"",
]
OPS = [("ana", VERDE), ("bia", VERDE), ("caio", AMBAR), ("duda", VERDE),
       ("enzo", AMBAR)]


def fonte(tam, negrito=False, mono=False):
    if mono:
        nomes = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"]
    else:
        nomes = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if negrito
                 else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
    for n in nomes:
        if os.path.exists(n):
            return ImageFont.truetype(n, tam)
    return ImageFont.load_default()


def cena(quadro=11, total=12):
    img = Image.new("RGB", (W, H), FUNDO)
    d = ImageDraw.Draw(img)
    frac = quadro / max(total - 1, 1)
    # antenas + ondas
    for ax in (150, 670):
        d.line([ax, 86, ax - 52, 14], fill=(154, 165, 131), width=3)
        d.line([ax, 86, ax + 52, 14], fill=(154, 165, 131), width=3)
        d.line([ax - 28, 52, ax + 28, 52], fill=(154, 165, 131), width=2)
        d.ellipse([ax - 56, 10, ax - 48, 18], fill=AMBAR)
        d.ellipse([ax + 48, 10, ax + 56, 18], fill=AMBAR)
    for k in range(3):
        r = 14 + ((quadro * 9 + k * 22) % 66)
        d.arc([670 - r, 30 - r // 2, 670 + r, 30 + r // 2], 200, 340,
              fill=AMBAR, width=2)
    # painel do transceptor
    d.rounded_rectangle([36, 78, 784, 428], 22, fill=PAINEL,
                        outline=(18, 23, 12), width=3)
    d.text((60, 96), "ARA 786 · PY WEBSOCKET LAB", font=fonte(23, True), fill=CREME)
    d.text((760, 104), "127.0.0.1:7860", font=fonte(14, mono=True),
           fill=SUAVE, anchor="rm")
    # dial de frequência
    d.rounded_rectangle([60, 132, 760, 204], 10, fill=CREME,
                        outline=(18, 23, 12), width=3)
    d.text((410, 146), "SALAS — FREQUÊNCIAS DE OPERAÇÃO", font=fonte(12, True),
           fill=(85, 80, 47), anchor="mm")
    for i in range(21):
        x = 88 + i * 32
        alt = 26 if i % 5 == 0 else 14
        d.line([x, 190 - alt, x, 190], fill=(85, 80, 47), width=2)
    for i, num in enumerate(("7.000", "7.100", "7.200", "7.300")):
        d.text((88 + i * 214, 196), num, font=fonte(12, mono=True),
               fill=(51, 48, 31), anchor="mm")
    agulha_x = 250 + int(frac * 300)
    d.line([agulha_x, 138, agulha_x, 200], fill=VERMELHO, width=3)
    # VU meter
    d.rounded_rectangle([60, 220, 240, 322], 10, fill=CREME,
                        outline=(18, 23, 12), width=3)
    d.text((150, 234), "S-METER / VU", font=fonte(12, True),
           fill=(51, 48, 31), anchor="mm")
    d.arc([82, 238, 218, 330], 180, 360, fill=(85, 80, 47), width=2)
    d.arc([172, 252, 218, 330], 300, 360, fill=VERMELHO, width=6)
    ang = math.radians(195 + frac * 130 + 12 * math.sin(quadro * 1.7))
    d.line([150, 308, 150 + 58 * math.cos(ang), 308 + 58 * math.sin(ang)],
           fill=(51, 48, 31), width=3)
    d.ellipse([142, 300, 158, 316], fill=(51, 48, 31))
    # alto-falante furado
    d.rounded_rectangle([60, 334, 240, 408], 10, fill=PAINEL_ESC,
                        outline=(18, 23, 12), width=2)
    for lin in range(4):
        for col in range(9):
            x, y = 82 + col * 17, 352 + lin * 16
            d.ellipse([x - 5, y - 5, x + 5, y + 5], fill=(13, 17, 8))
    # frequências + placar
    for i, (freq, sala, detalhe) in enumerate(
            (("7.050 MHz", "geral", "4 transmissões · 9 entregas"),
             ("7.120 MHz", "dev", "2 transmissões · 4 entregas"))):
        x = 264 + i * 196
        d.rounded_rectangle([x, 220, x + 184, 286], 10, fill=(29, 36, 23),
                            outline=AMBAR if i == (1 if frac > 0.55 else 0)
                            else (87, 102, 61), width=2)
        d.text((x + 14, 230), freq, font=fonte(16, mono=True), fill=CREME)
        d.text((x + 14, 252), sala, font=fonte(16, True), fill=AMBAR)
        d.text((x + 14, 268), detalhe, font=fonte(11), fill=SUAVE)
    d.text((264, 300), "entregas 16 · fila 2 · perdidas 1 · reconexões 1",
           font=fonte(15, True), fill=CREME)
    # botões giratórios + PTT
    for i, rotulo in enumerate(("VOLUME", "SINTONIA")):
        cx, cy = 300 + i * 110, 362
        d.ellipse([cx - 32, cy - 32, cx + 32, cy + 32], fill=(43, 51, 30),
                  outline=(18, 23, 12), width=3)
        ang = math.radians(-90 + frac * 160 + i * 50)
        d.line([cx, cy, cx + 26 * math.cos(ang), cy + 26 * math.sin(ang)],
               fill=CREME, width=4)
        d.text((cx, cy + 44), rotulo, font=fonte(11, True), fill=SUAVE, anchor="mm")
    d.rounded_rectangle([492, 332, 648, 392], 12, fill=VERMELHO,
                        outline=(18, 23, 12), width=3)
    d.text((570, 362), "● PTT", font=fonte(20, True), fill=(255, 255, 255),
           anchor="mm")
    # operadores
    d.text((668, 220), "OPERADORES", font=fonte(12, True), fill=AMBAR)
    for i, (nome, cor) in enumerate(OPS):
        y = 244 + i * 24
        aceso = quadro >= i * 2
        d.ellipse([668, y, 680, y + 12], fill=cor if aceso else (70, 76, 58))
        d.text((688, y - 2), nome, font=fonte(15, True), fill=CREME)
    # caderno de transmissões
    d.rounded_rectangle([36, 436, 784, 456], 6, fill=(246, 239, 219))
    linhas = max(1, round(frac * len(LOG)))
    d.text((48, 440), LOG[linhas - 1], font=fonte(13, mono=True),
           fill=(51, 48, 31))
    return img


def main():
    os.makedirs(os.path.join(RAIZ, "assets"), exist_ok=True)
    cena().save(os.path.join(RAIZ, "assets", "print.png"))
    quadros = [cena(q) for q in range(12)]
    quadros[0].save(os.path.join(RAIZ, "assets", "demo.gif"), save_all=True,
                    append_images=quadros[1:], duration=220, loop=0)
    print("print.png e demo.gif gerados")


if __name__ == "__main__":
    main()

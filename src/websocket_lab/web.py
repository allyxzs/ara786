"""Central de rádio amador: o painel é um transceptor de bancada — dial de
frequência com agulha, VU meter, alto-falante furado, botões giratórios,
chaves basculantes e antenas. Cada sala é uma frequência, cada cliente um
operador com LED de presença, e o registro é o caderno de transmissões."""
import html
import json

from .core import CENARIO_DEMO, relatorio_demo

_FREQS = ["7.050", "7.120", "7.210", "7.300", "14.050", "14.230"]
_COR_PRESENCA = {"online": "#9be15d", "ausente": "#e8b33d", "offline": "#c75146"}


def pagina_html() -> str:
    rel = relatorio_demo()
    t = rel["totais"]
    operadores = "".join(
        f'<li><span class="led" style="background:{_COR_PRESENCA[c["presenca"]]}"></span>'
        f'<b>{html.escape(c["id"])}</b> <small>{c["estado"]}/{c["presenca"]} · '
        f'recebidas {c["recebidas"]} · perdidas {c["perdidas"]}</small></li>'
        for c in rel["clientes"])
    frequencias = "".join(
        f'<button class="freq" data-sala="{html.escape(s["sala"])}">'
        f'{_FREQS[i % len(_FREQS)]} MHz<br><b>{html.escape(s["sala"])}</b>'
        f'<small>{s["mensagens"]} transmissões · {s["entregas"]} entregas</small></button>'
        for i, s in enumerate(rel["salas"]))
    caderno = "\n".join(f'[{e["t"]:>6.2f}s] {e["texto"]}' for e in rel["registro"])
    cenario_txt = html.escape(json.dumps(CENARIO_DEMO, ensure_ascii=False, indent=1))
    ticks = "".join(f'<span style="left:{4 + i * 4.6}%"></span>' for i in range(21))
    furos = "".join("<i></i>" for _ in range(60))
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ARA 786 — Py WebSocket Lab</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#141a10;color:#f2e8c9;
font-family:Georgia,'Times New Roman',serif;padding:26px 14px 44px}}
.antenas{{max-width:980px;margin:0 auto;display:flex;justify-content:space-between;padding:0 70px}}
.antenas svg{{overflow:visible}}
.radio{{max-width:980px;margin:-6px auto 0;background:linear-gradient(180deg,#3a4429,#2b331e);
border:3px solid #171d10;border-radius:22px;padding:24px 28px 28px;
box-shadow:inset 0 2px 0 #57663d,0 18px 40px #000a}}
.placa{{display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px}}
h1{{margin:0;font-size:30px;letter-spacing:2px;text-transform:uppercase}}
.placa small{{color:#b9c29a;letter-spacing:1px}}
.dial{{position:relative;margin:18px 0 6px;background:#f2e8c9;color:#33301f;border-radius:10px;
border:3px solid #171d10;height:104px;overflow:hidden;
box-shadow:inset 0 0 24px #c9b77e}}
.dial .faixa{{position:absolute;left:0;right:0;top:16px;text-align:center;font-size:13px;letter-spacing:3px}}
.dial .ticks span{{position:absolute;bottom:26px;width:2px;height:16px;background:#55502f}}
.dial .ticks span:nth-child(5n+1){{height:28px;width:3px}}
.dial .nums{{position:absolute;left:4%;right:4%;bottom:4px;display:flex;justify-content:space-between;
font-family:monospace;font-size:14px}}
.agulha{{position:absolute;top:8px;bottom:8px;width:3px;background:#c75146;left:38%;
transition:left .7s cubic-bezier(.2,1.6,.4,1);box-shadow:0 0 6px #c7514688}}
.grade{{display:grid;grid-template-columns:250px 1fr 230px;gap:20px;margin-top:18px}}
@media(max-width:820px){{.grade{{grid-template-columns:1fr}}}}
.vu{{background:#f2e8c9;border:3px solid #171d10;border-radius:10px;padding:8px;text-align:center;color:#33301f}}
.vu b{{letter-spacing:2px;font-size:13px}}
.falante{{display:grid;grid-template-columns:repeat(10,1fr);gap:7px;padding:16px;background:#232b17;
border-radius:12px;border:2px solid #171d10}}
.falante i{{width:11px;height:11px;border-radius:50%;background:#0d1108;box-shadow:inset 0 2px 3px #000}}
.freqs{{display:flex;gap:12px;flex-wrap:wrap}}
.freq{{background:#1d2417;color:#f2e8c9;border:2px solid #57663d;border-radius:10px;padding:12px 16px;
font-family:monospace;font-size:16px;cursor:pointer;text-align:left}}
.freq b{{color:#e8b33d}}.freq small{{display:block;color:#b9c29a;margin-top:4px;font-size:12px}}
.freq.ativa{{border-color:#e8b33d;box-shadow:0 0 0 2px #e8b33d55}}
ul.ops{{list-style:none;margin:0;padding:0}}ul.ops li{{padding:6px 0;border-bottom:1px dashed #57663d}}
.led{{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:8px;
box-shadow:0 0 7px currentColor}}ul.ops small{{color:#b9c29a}}
.botoes{{display:flex;gap:26px;align-items:center;margin-top:20px;flex-wrap:wrap}}
.botao{{width:74px;height:74px;border-radius:50%;cursor:pointer;border:3px solid #171d10;
background:radial-gradient(circle at 35% 30%,#6b7a4a,#2b331e 70%);position:relative}}
.botao::after{{content:"";position:absolute;left:50%;top:5px;width:4px;height:20px;background:#f2e8c9;
transform:translateX(-50%);border-radius:2px}}
.botoes figure{{margin:0;text-align:center}}figcaption{{font-size:12px;letter-spacing:2px;color:#b9c29a;margin-top:6px}}
.ptt{{background:#c75146;color:#fff;border:3px solid #171d10;border-radius:14px;padding:16px 30px;
font-size:17px;letter-spacing:2px;cursor:pointer;font-family:inherit}}
.ptt:active{{transform:translateY(2px)}}
.placar{{display:flex;gap:12px;flex-wrap:wrap;margin-top:18px}}
.placar div{{background:#1d2417;border:1px solid #57663d;border-radius:10px;padding:10px 16px}}
.placar b{{display:block;font-size:24px;color:#e8b33d}}
.caderno{{background:#f6efdb;color:#33301f;border-radius:8px;padding:16px 18px;margin-top:20px;
font-family:monospace;font-size:13.5px;white-space:pre-wrap;line-height:1.55;
background-image:repeating-linear-gradient(#f6efdb,#f6efdb 21px,#e3d7b4 22px)}}
textarea{{width:100%;min-height:170px;background:#0d1108;color:#cfe3a8;border:2px solid #57663d;
border-radius:10px;font-family:monospace;padding:12px;margin-top:14px}}
h2{{letter-spacing:2px;text-transform:uppercase;font-size:16px;color:#e8b33d;margin:24px 0 4px}}
footer{{text-align:center;color:#8a966e;font-size:13px;margin-top:20px}}
</style></head><body>
<div class="antenas" aria-hidden="true">
<svg width="120" height="110"><path d="M60 110 L14 8 M60 110 L106 8 M33 58 H87 M45 84 H75" stroke="#9aa583" stroke-width="3" fill="none"/><circle cx="14" cy="8" r="4" fill="#e8b33d"/><circle cx="106" cy="8" r="4" fill="#e8b33d"/></svg>
<svg width="120" height="110"><path d="M60 110 L60 6 M22 34 Q60 12 98 34 M12 58 Q60 30 108 58" stroke="#9aa583" stroke-width="3" fill="none"/><circle cx="60" cy="6" r="4" fill="#c75146"/></svg>
</div>
<main class="radio">
<div class="placa"><h1>ARA 786 · Py WebSocket Lab</h1>
<small>TRANSCEPTOR DE TEMPO REAL · 127.0.0.1:7860 · SIMULAÇÃO LOCAL</small></div>
<div class="dial" title="dial de frequência"><div class="faixa">SALAS — FREQUÊNCIAS DE OPERAÇÃO</div>
<div class="ticks">{ticks}</div><div class="agulha" id="agulha"></div>
<div class="nums"><span>7.000</span><span>7.100</span><span>7.200</span><span>7.300</span></div></div>
<div class="grade">
<section><div class="vu"><b>S-METER / VU</b>
<svg viewBox="0 0 220 110" width="100%"><path d="M20 100 A90 90 0 0 1 200 100" fill="none" stroke="#55502f" stroke-width="2"/>
<path d="M150 38 A90 90 0 0 1 200 100" fill="none" stroke="#c75146" stroke-width="7"/>
<g id="vu-agulha" style="transform-origin:110px 100px;transition:transform .25s">
<line x1="110" y1="100" x2="52" y2="42" stroke="#33301f" stroke-width="3"/></g>
<circle cx="110" cy="100" r="8" fill="#33301f"/>
<text x="30" y="82" font-size="13" font-family="monospace">S1</text>
<text x="104" y="26" font-size="13" font-family="monospace">S9</text>
<text x="168" y="66" font-size="13" font-family="monospace" fill="#c75146">+20</text></svg></div>
<div class="falante" style="margin-top:14px">{furos}</div></section>
<section><h2 style="margin-top:0">Frequências (salas)</h2>
<div class="freqs">{frequencias}</div>
<div class="placar">
<div><b>{t['entregas']}</b>entregas</div>
<div><b>{t['enfileiradas']}</b>na fila</div>
<div><b>{t['perdidas']}</b>perdidas</div>
<div><b>{t['reconexoes']}</b>reconexões</div>
<div><b>{t['fanout_medio']}</b>fan-out médio</div></div>
<p style="color:#b9c29a">{html.escape(rel['veredito'])}.</p>
<div class="botoes">
<figure><div class="botao" id="vol" title="clique para girar"></div><figcaption>VOLUME</figcaption></figure>
<figure><div class="botao" id="sintonia" title="clique para girar"></div><figcaption>SINTONIA</figcaption></figure>
<button class="ptt" id="ptt">● PTT — TRANSMITIR CENÁRIO</button>
</div></section>
<section><h2 style="margin-top:0">Operadores</h2><ul class="ops">{operadores}</ul>
<p style="color:#b9c29a;font-size:14px">LED verde: online · âmbar: ausente · vermelho: offline.
Quem cai volta com backoff exponencial + jitter; a fila do servidor guarda o que chegou no caminho.</p>
</section></div>
<h2>Caderno de transmissões (demo)</h2>
<div class="caderno" id="caderno">{html.escape(caderno)}</div>
<h2>Cenário em JSON — aperte o PTT</h2>
<textarea id="cenario">{cenario_txt}</textarea>
<footer>ARA 786 · porta 7860 · só 127.0.0.1 — nenhum socket de verdade é aberto, é simulação determinística</footer>
</main>
<script>
const agulha=document.getElementById('agulha');
document.querySelectorAll('.freq').forEach((b,i)=>b.onclick=()=>{{
 document.querySelectorAll('.freq').forEach(x=>x.classList.remove('ativa'));
 b.classList.add('ativa'); agulha.style.left=(30+i*34)+'%';
}});
let giro=0;
document.querySelectorAll('.botao').forEach(b=>b.onclick=()=>{{
 giro+=40; b.style.transform='rotate('+giro+'deg)';
 document.getElementById('vu-agulha').style.transform='rotate('+(giro%110)+'deg)';
}});
document.getElementById('ptt').onclick=async()=>{{
 const vu=document.getElementById('vu-agulha');
 vu.style.transform='rotate(105deg)';
 try{{
  const cenario=JSON.parse(document.getElementById('cenario').value);
  const r=await fetch('/api/simular',{{method:'POST',headers:{{'Content-Type':'application/json'}},
   body:JSON.stringify(cenario)}});
  const d=await r.json();
  document.getElementById('caderno').textContent = d.erro ? 'QRN (erro): '+d.erro :
   d.registro.map(e=>'['+e.t.toFixed(2).padStart(6)+'s] '+e.texto).join('\\n')+
   '\\n— '+d.veredito+' · entregas '+d.totais.entregas+' · perdidas '+d.totais.perdidas;
 }}catch(e){{ document.getElementById('caderno').textContent='QRN (JSON inválido): '+e.message; }}
 setTimeout(()=>vu.style.transform='rotate(18deg)',700);
}};
</script></body></html>"""

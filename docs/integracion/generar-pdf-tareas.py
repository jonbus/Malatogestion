import json, html, re, unicodedata
from pathlib import Path
from datetime import date
from json import JSONDecoder

INDEX=Path('/opt/malato-gestion/public/index.html')
txt=INDEX.read_text()
start=txt.index('const DATOS = ')+len('const DATOS = ')
D,end=JSONDecoder().raw_decode(txt[start:])
# aplicar plantilla de actividades si existe
try:
    cfg=json.loads(Path('/opt/malato-gestion/.datos/actividades.json').read_text() or '{}')
    for k in ('tienda','coordinacion','gerencia'):
        if isinstance(cfg.get(k),dict) and cfg[k]: D[k]=cfg[k]
except Exception:
    cfg={}

E=lambda s: html.escape(str(s or ''))
DIAS=[('LUN','Lunes'),('MAR','Martes'),('MIE','Miércoles'),('JUE','Jueves'),('VIE','Viernes'),('SAB','Sábado'),('DOM','Domingo')]
counts={'t':0,'s':0}

def nkey(s):
    s=unicodedata.normalize('NFD',str(s or '')).encode('ascii','ignore').decode().lower()
    s=re.sub(r'[^a-z0-9]+',' ',s).strip()
    return re.sub(r'\s+',' ',s)

def canon_block(sec):
    n=nkey(sec)
    for key,label in [
        ('al llegar','Al llegar'),
        ('primera hornada','Primera hornada'),
        ('segunda hornada','Segunda hornada'),
        ('tercera hornada','Tercera hornada'),
        ('cuarta hornada','Cuarta hornada'),
        ('antes de abrir','Antes de abrir'),
        ('una vez abierta','Una vez abierta la tienda')
    ]:
        if key in n: return key,label
    return n, str(sec or 'Apertura')

def task_key(t):
    if not isinstance(t,dict): return ''
    if t.get('aviso'): return 'aviso:'+nkey(t.get('aviso'))
    k=nkey(t.get('t'))
    k=re.sub(r'\b(si (lo )?hubiera)\b','',k).strip()
    k=re.sub(r'para colocarlo (despues|antes de abrir)','para colocarlo',k).strip()
    return k
blocks_count=0

def nombre_n(D,key,defecto):
    n=(D.get('nombres') or {}).get(key)
    return n or defecto

def task_html(t,num):
    if not isinstance(t,dict): return ''
    if t.get('aviso'):
        return f'<div class="aviso">{E(t["aviso"])}</div>'
    counts['t']+=1
    subs=t.get('partes') or []
    counts['s']+=len(subs)
    note=f'<div class="nota">{E(t["n"])}</div>' if t.get('n') else ''
    opts=''
    if t.get('opciones'):
        opts=f'<div class="opciones"><b>Opciones:</b> {E(" · ".join(t["opciones"]))}</div>'
    sub=''
    if subs:
        sub='<ul class="subs">'+''.join(f'<li>{E(x)}</li>' for x in subs)+'</ul>'
    extra=' <span class="marca">Recuento</span>' if t.get('recuento') else ''
    return f'<div class="task"><span class="num">{num}</span><div class="cuerpo"><div class="t">{E(t.get("t"))}{extra}</div>{note}{sub}{opts}</div></div>'

def block_html(name,tareas):
    global blocks_count
    tareas=[t for t in (tareas or []) if isinstance(t,dict)]
    if not tareas: return ''
    blocks_count+=1
    nvis=sum(1 for t in tareas if not t.get('aviso'))
    body=''.join(task_html(t,i+1) for i,t in enumerate(tareas))
    return f'<section class="block"><h3>{E(name)}<span class="cuenta">{nvis} tareas</span></h3>{body}</section>'

def profile_header(title,sub,color,first=False):
    return f'<div class="profile-head {color}{" first" if first else ""}"><div class="eyebrow">{E(sub)}</div><h2>{E(title)}</h2></div>'

# Tienda
tienda=D['tienda']; T=[]
for tab,label in [('manana','Mañana'),('tarde','Tarde')]:
    P=tienda[tab]
    T.append(f'<h3 class="tab">{label}</h3>')
    T.append(block_html(nombre_n(P,'rutina',f'Rutina de la {label.lower()}'),P.get('rutina')))
    for k,d in DIAS:
        T.append(block_html(nombre_n(P,'porDia',f'Tareas del día · {d}') if False else f'Tareas del día · {d}',(P.get('porDia') or {}).get(k)))
    T.append(block_html(nombre_n(P,'antes','Antes de irse'),P.get('antes')))
T.append('<h3 class="tab">Cierre</h3>')
for s in tienda.get('cierre') or []:
    T.append(block_html(s.get('sec') or 'Cierre',s.get('tareas')))

# Coordinación
coord=D['coordinacion']; C=[]
C.append('<h3 class="tab">Apertura</h3>')
# Apertura unificada: lunes-sábado y domingos/festivos comparten bloques.
# Se fusionan por bloque y se quitan tareas repetidas.
merged={}
seen_global={}
for pat in ('A','B'):
    P=(coord.get('apertura') or {}).get(pat) or {}
    for b in P.get('bloques') or []:
        key,label=canon_block(b.get('sec') or f'Apertura {pat}')
        if key not in merged:
            merged[key]={'label':label,'tareas':[]}
        m=merged[key]
        for t in b.get('tareas') or []:
            if not isinstance(t,dict): continue
            k=task_key(t)
            if k in seen_global:
                ex=seen_global[k]
                if ex is not None and not ex.get('n') and t.get('n'): ex['n']=t['n']
                if ex is not None and not ex.get('partes') and t.get('partes'): ex['partes']=t['partes']
                continue
            seen_global[k]=t
            m['tareas'].append(t)
ORDER=['al llegar','primera hornada','segunda hornada','tercera hornada','cuarta hornada','antes de abrir','una vez abierta']
C.append('<div class="leyenda" style="margin:0 0 6px">Apertura unificada de lunes a sábado y domingos/festivos. Las tareas repetidas aparecen una sola vez.</div>')
for key,m in sorted(merged.items(), key=lambda kv: ORDER.index(kv[0]) if kv[0] in ORDER else 99):
    C.append(block_html(m['label'],m['tareas']))
C.append('<h3 class="tab">El día</h3>')
C.append(block_html(nombre_n(coord.get('dia') or {},'rutina','Rutina · todos los días'),(coord.get('dia') or {}).get('rutina')))
for k,d in DIAS:
    C.append(block_html(f'Tareas del día · {d}',((coord.get('dia') or {}).get('porDia') or {}).get(k)))
C.append('<h3 class="tab">Cierre</h3>')
for s in coord.get('cierre') or []:
    C.append(block_html(s.get('sec') or 'Cierre',s.get('tareas')))

# Jefa
G=D['gerencia']; J=[]
for key,d in [('entrada','Lo primero'),('hoy','Lo de cada día'),('lunes','Los lunes · pedidos'),('martes','Los martes'),('miercoles','Los miércoles'),('mes','Abierto este mes'),('ofertas','Las ofertas'),('frutas','Frutas Tito')]:
    J.append(block_html(nombre_n(G,key,d),G.get(key)))
for b in (G.get('extra') or []):
    J.append(block_html(b.get('nombre') or 'Bloque',b.get('tareas')))

tpl=f'''<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Tareas por perfil</title>
<style>
@page{{size:A4;margin:13mm 13mm 15mm}}
*{{box-sizing:border-box}}
body{{margin:0;background:#fff;color:#13251A;font:9.4pt/1.38 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}}
.cover{{border-bottom:3px solid #1E9A45;padding-bottom:10px;margin-bottom:12px}}
.cover .marca{{font-size:9pt;letter-spacing:.16em;color:#1E9A45;font-weight:900}}
.cover h1{{font-size:25pt;line-height:1.05;margin:6px 0 3px;letter-spacing:-.04em}}
.cover .sub{{color:#5E6E63;font-size:10pt}}
.cover .fecha{{float:right;color:#5E6E63;font-size:8.5pt;text-align:right}}
.kpis{{display:flex;gap:7px;margin:12px 0 4px;flex-wrap:wrap}}
.kpi{{border:1px solid #D6EDDD;border-radius:7px;padding:6px 9px;min-width:105px}}
.kpi span{{display:block;font-size:7pt;text-transform:uppercase;letter-spacing:.08em;color:#5E6E63;font-weight:800}}
.kpi b{{font-size:13pt}}
.leyenda{{font-size:8pt;color:#5E6E63;margin:8px 0 0}}
.profile-head{{break-before:page;border-left:5px solid #1E9A45;padding:5px 0 5px 9px;margin:0 0 10px;background:#F3FBF6}}
.profile-head.first{{break-before:auto;margin-top:12px}}
.profile-head.lila{{border-left-color:#7B4FA5;background:#F7F1FC}}
.profile-head.oro{{border-left-color:#B45309;background:#FFF8E1}}
.eyebrow{{font-size:7pt;letter-spacing:.13em;text-transform:uppercase;color:#5E6E63;font-weight:900}}
.profile-head h2{{font-size:17pt;margin:1px 0 0;letter-spacing:-.03em}}
.tab{{font-size:11pt;margin:12px 0 5px;color:#1E9A45;border-bottom:1px solid #D6EDDD;padding-bottom:2px}}
.profile-head.lila + .tab{{color:#7B4FA5}}
.block{{border:1px solid #D6EDDD;border-radius:7px;padding:7px 9px;margin:0 0 7px;break-inside:avoid;background:#fff}}
.block h3{{font-size:9.8pt;margin:0 0 4px;color:#13251A}}
.cuenta{{float:right;font-size:7pt;color:#5E6E63;font-weight:600;border:1px solid #E4F0E7;border-radius:99px;padding:1px 6px}}
.task{{display:grid;grid-template-columns:17px 1fr;gap:4px;margin:3px 0;break-inside:avoid}}
.num{{font-size:7.5pt;font-weight:800;color:#1E9A45;text-align:right;padding-top:1px}}
.t{{font-weight:650;font-size:9.2pt}}
.nota{{font-size:7.5pt;color:#5E6E63;margin-top:1px}}
.subs{{margin:2px 0 1px 13px;padding-left:11px;color:#5E6E63;font-size:8pt}}
.subs li{{margin:1px 0}}
.opciones{{font-size:7.3pt;color:#5E6E63;margin-top:1px}}
.aviso{{border:1px solid #F0D6A8;background:#FFF9EC;color:#7A4B00;border-radius:6px;padding:4px 6px;font-size:8pt;margin:3px 0}}
.marca{{display:inline-block;border:1px solid #D4E7F2;background:#EEF6FA;color:#2B6CB0;border-radius:99px;padding:0 4px;font-size:6.8pt;font-weight:800}}
.pie{{position:fixed;bottom:0;left:0;right:0;border-top:1px solid #D6EDDD;color:#5E6E63;font-size:7pt;padding-top:3px;display:flex;justify-content:space-between}}
</style></head><body>
<div class="cover"><div class="fecha">Generado el {date.today().strftime('%d/%m/%Y')}<br>MalatoGestión</div><div class="marca">MALATO · GESTIÓN</div><h1>Tareas por perfil</h1><div class="sub">Tienda general · Coordinadoras general · Jefa</div></div>
<div class="kpis"><div class="kpi"><span>Perfiles</span><b>3</b></div><div class="kpi"><span>Bloques</span><b>{blocks_count}</b></div><div class="kpi"><span>Tareas</span><b>{counts['t']}</b></div><div class="kpi"><span>Subtareas</span><b>{counts['s']}</b></div></div>
<div class="leyenda">Cada tarea aparece una sola vez, dentro de su bloque. Las tiendas y coordinadoras comparten la plantilla general; no se repiten por cada perfil.</div>
{profile_header('Tienda general','Tienda · Mañana / Tarde / Cierre','',True)}
{''.join(T)}
{profile_header('Coordinadoras general','Coordinación · Apertura / Día / Cierre','lila')}
{''.join(C)}
{profile_header('Jefa','Jefatura · Día / Semana / Mes','oro')}
{''.join(J)}
<div class="pie"><span>MALATO · TAREAS POR PERFIL</span><span>Informe interno · datos de la app</span></div>
</body></html>'''
Path('/tmp/tareas-perfil.html').write_text(tpl,encoding='utf-8')
print('tareas',counts['t'],'subtareas',counts['s'],'bloques',blocks_count)

import json, datetime, html
from pathlib import Path
BASE=Path('/home/jon/Harness_aplicaciones/Malatogestion')
data=json.load(open(BASE/'docs/_cumplimiento_datos.json'))
days=data['days']; sums=data['sums']; reparto=data['reparto']
DAYS={'LUN':'Lun','MAR':'Mar','MIE':'Mié','JUE':'Jue','VIE':'Vie','SAB':'Sáb','DOM':'Dom'}
def esc(x): return html.escape(str(x))
def cell(h,t):
    pct=round(100*h/t) if t else 0
    cls='good' if pct>=90 else 'mid' if pct>=70 else 'low'
    return f'<div class="c {cls}"><b>{pct}%</b><small>{h}/{t}</small></div>'
def datecell(d):
    return f'<b>{DAYS[d["weekday"]]} {d["label"][:2]}</b><small>{"festivo" if d["fest"] else ""}</small>'
def table(role,name,keys):
    total=sums[role]['__total']
    rows=''
    for d in days:
        vals=''.join(f'<td>{cell(*d[role][k])}</td>' for k in keys)
        rows+=f'<tr><td class="date">{datecell(d)}</td>{vals}<td>' + cell(d[role][keys[0]][0]+d[role][keys[1]][0]+d[role][keys[2]][0],d[role][keys[0]][1]+d[role][keys[1]][1]+d[role][keys[2]][1]) + '</td></tr>'
    total_cells=''.join(f'<td>{cell(*sums[role][k][:2])}</td>' for k in keys)
    rows+=f'<tr class="total"><td>Periodo</td>{total_cells}<td>' + cell(total[0],total[1]) + '</td></tr>'
    return f'''<div class="tablebox"><div class="thead {role}"><span>{name}</span><small>tareas completas / previstas</small></div>
      <table><thead><tr><th>Día</th>{''.join(f'<th>{k}</th>' for k in keys)}<th>Total</th></tr></thead><tbody>{rows}</tbody></table></div>'''
def rep_cell(marks,total):
    pct=round(100*marks/total) if total else 0
    return f'<div class="rcell"><b>{marks}</b><small>{pct}%</small></div>'
def rep_table(role,name,keys):
    R=reparto[role]; rows=''
    for w in R['rows']:
        cells=''.join(f'<td>{rep_cell(w["cells"][k],R["totals"][k])}</td>' for k in keys)
        rows+=f'<tr><td class="worker"><b>{esc(w["nombre"])}</b><small>{esc(w["rol"])}</small></td>{cells}<td class="rtotal">{rep_cell(w["total"],R["total"])}</td></tr>'
    tcells=''.join(f'<td>{rep_cell(R["totals"][k],R["totals"][k])}</td>' for k in keys)
    rows+=f'<tr class="total"><td>Total</td>{tcells}<td class="rtotal">{rep_cell(R["total"],R["total"])}</td></tr>'
    return f'''<div class="tablebox"><div class="thead {role}"><span>{name}</span><small>marcas por trabajadora · % del turno</small></div>
      <table><thead><tr><th>Trabajadora</th>{''.join(f'<th>{k}</th>' for k in keys)}<th>Total</th></tr></thead><tbody>{rows}</tbody></table></div>'''
# insights
def top(role,shift):
    R=reparto[role]; rows=R['rows']; total=R['totals'][shift]
    w=max(rows,key=lambda x:x['cells'][shift]); pct=round(100*w['cells'][shift]/total) if total else 0
    return f'{esc(w["nombre"])} · {pct}%'
ins=[[top('tienda',s) for s in ('Mañana','Tarde','Cierre')],[top('coordinacion',s) for s in ('Apertura','Día','Cierre')]]
tienda=sums['tienda']['__total']; coord=sums['coordinacion']['__total']
HTML=f'''<!doctype html><html lang="es"><head><meta charset="utf-8"><title>MalatoGestión · Cumplimiento por turno</title>
<style>
@page{{size:A4;margin:0}}*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;background:#EEE9DC}}
body{{font-family:Arial,Helvetica,sans-serif;color:#13251A;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.page{{width:210mm;min-height:297mm;padding:14mm 15mm;background:#fff;position:relative;page-break-after:always}}.page:last-child{{page-break-after:auto}}
.topbar{{background:linear-gradient(135deg,#1E9A45,#146B30);color:#fff;border-radius:14px;padding:13px 15px;display:flex;align-items:center;justify-content:space-between}}
.brand{{display:flex;align-items:center;gap:10px}}.mark{{width:38px;height:38px;border-radius:10px;background:#fff;color:#146B30;display:grid;place-items:center;font-size:25px;font-weight:900}}
.brand h1{{font-size:21px;margin:0;line-height:1}}.brand p{{margin:4px 0 0;font-size:10px;opacity:.9}}.topdate{{text-align:right;font-size:9px;line-height:1.30}}.topdate b{{display:block;font-size:12px}}
.eyebrow{{color:#146B30;font-size:10px;font-weight:900;letter-spacing:.10em;text-transform:uppercase;margin:14px 0 3px}}
h1.title{{font-size:29px;line-height:1.05;margin:0 0 6px;letter-spacing:-.02em}}.subtitle{{font-size:13px;color:#5E6E63;margin:0 0 12px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:12px 0 14px}}
.kpi{{background:#F7FDF9;border:1px solid #D6EDDD;border-radius:10px;padding:9px 10px}}.kpi span{{display:block;text-transform:uppercase;font-size:8px;letter-spacing:.08em;color:#5E6E63;font-weight:850}}.kpi b{{display:block;font-size:23px;color:#146B30;line-height:1.1;margin-top:3px}}.kpi small{{display:block;font-size:9px;color:#5E6E63;margin-top:2px}}
h2{{font-size:16px;margin:12px 0 6px;color:#146B30;letter-spacing:-.02em}}h2 small{{font-size:10px;font-weight:400;color:#5E6E63}}
.tablebox{{border:1px solid #D6EDDD;border-radius:10px;overflow:hidden;margin:5px 0 11px;background:#fff}}
.thead{{padding:7px 10px;display:flex;justify-content:space-between;align-items:center;color:#fff}}.thead.tienda{{background:#146B30}}.thead.coordinacion{{background:#6B21A8}}
.thead span{{font-size:13px;font-weight:850}}.thead small{{font-size:8px;opacity:.9}}
table{{width:100%;border-collapse:collapse;font-size:9px}}th{{background:#F3FBF6;color:#5E6E63;text-align:center;font-size:8px;text-transform:uppercase;padding:5px 4px;border-bottom:1px solid #D6EDDD}}th:first-child{{text-align:left;padding-left:8px}}
td{{border-bottom:1px solid #EDF5EF;padding:5px 3px;text-align:center;vertical-align:middle}}tr:last-child td{{border-bottom:0}}td.date{{text-align:left;padding-left:8px;white-space:nowrap}}td.date b{{display:block;font-size:10px}}td.date small{{display:block;font-size:7px;color:#B7791F;min-height:9px}}
.c b{{display:block;font-size:12px;line-height:1.05}}.c small{{display:block;font-size:7px;color:#7A837D;margin-top:1px}}.c.good b{{color:#146B30}}.c.mid b{{color:#B7791F}}.c.low b{{color:#B3261E}}
tr.total td{{background:#F7FDF9;font-weight:850;border-top:1px solid #D6EDDD}}tr.total .c b{{color:#13251A}}
.note{{background:#FFF9EE;border:1px solid #EBCB91;border-radius:9px;padding:8px 10px;margin:8px 0;font-size:9px;line-height:1.45;color:#5A4B32}}.note b{{color:#8A4B00}}
.footer{{position:absolute;bottom:10mm;left:15mm;right:15mm;border-top:1px solid #D6EDDD;padding-top:6px;display:flex;justify-content:space-between;font-size:8px;color:#7A837D}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:8px}}.insight{{border:1px solid #D6EDDD;border-radius:10px;padding:10px;background:#FCFEFD}}.insight h3{{font-size:12px;margin:0 0 5px;color:#146B30}}.insight p{{font-size:9px;line-height:1.5;margin:3px 0;color:#5E6E63}}.insight b{{color:#13251A}}
.rcell b{{display:block;font-size:14px;line-height:1.05}}.rcell small{{display:block;font-size:7px;color:#7A837D;margin-top:1px}}td.worker{{text-align:left;padding-left:8px}}td.worker b{{display:block;font-size:10px}}td.worker small{{display:block;font-size:7px;color:#7A837D;margin-top:1px}}td.rtotal{{background:#F7FDF9;font-weight:850}}
.method{{font-size:9px;line-height:1.5;color:#5E6E63;border-top:1px solid #D6EDDD;margin-top:12px;padding-top:8px}}.method b{{color:#13251A}}
.bigquote{{font-size:15px;line-height:1.35;color:#146B30;font-weight:800;margin:7px 0 10px}}
</style></head><body>
<div class="page">
  <div class="topbar"><div class="brand"><div class="mark">M</div><div><h1>MalatoGestión</h1><p>Informe de cumplimiento y reparto</p></div></div><div class="topdate"><b>07/12/2026 – 14/12/2026</b>Generado: 14/12/2026 · 20:47</div></div>
  <div class="eyebrow">Cumplimiento del turno</div>
  <h1 class="title">Cumplimiento por turno</h1>
  <p class="subtitle">Tareas completas sobre tareas previstas · Tienda y Coordinación · Jefa excluida</p>
  <div class="kpis">
    <div class="kpi"><span>Tienda</span><b>{tienda[2]}%</b><small>{tienda[0]} / {tienda[1]} tareas</small></div>
    <div class="kpi"><span>Coordinación</span><b>{coord[2]}%</b><small>{coord[0]} / {coord[1]} tareas</small></div>
    <div class="kpi"><span>Días</span><b>8</b><small>07/12 – 14/12/2026</small></div>
    <div class="kpi"><span>Turnos</span><b>6</b><small>3 de Tienda · 3 de Coordinación</small></div>
  </div>
  {table('tienda','Tienda',['Mañana','Tarde','Cierre'])}
  {table('coordinacion','Coordinación',['Apertura','Día','Cierre'])}
  <div class="footer"><span>Fuente: plantilla editable y marcas reales de la Orange</span><span>Sin Jefa · 25 marcas fuera del reparto</span></div>
</div>

<div class="page">
  <div class="topbar"><div class="brand"><div class="mark">M</div><div><h1>MalatoGestión</h1><p>Informe de cumplimiento y reparto</p></div></div><div class="topdate"><b>07/12/2026 – 14/12/2026</b>Generado: 14/12/2026 · 20:47</div></div>
  <div class="eyebrow">Reparto por trabajadora y turno</div>
  <h1 class="title">Reparto de tareas<br>por turno</h1>
  <p class="subtitle">Marcas realizadas por cada trabajadora dentro de cada turno · Tienda y Coordinación · Jefa excluida</p>
  {rep_table('tienda','Tienda',['Mañana','Tarde','Cierre'])}
  {rep_table('coordinacion','Coordinación',['Apertura','Día','Cierre'])}
  <div class="two">
    <div class="insight"><h3>Tienda</h3><p>Mañana: <b>{ins[0][0]}</b></p><p>Tarde: <b>{ins[0][1]}</b></p><p>Cierre: <b>{ins[0][2]}</b></p></div>
    <div class="insight"><h3>Coordinación</h3><p>Apertura: <b>{ins[1][0]}</b></p><p>Día: <b>{ins[1][1]}</b></p><p>Cierre: <b>{ins[1][2]}</b></p></div>
  </div>
  <div class="note"><b>Reparto:</b> cada marca es una tarea o subtarea completada. El porcentaje es la parte de las marcas de ese turno que hizo cada trabajadora. La Jefa no aparece en las filas (25 marcas excluidas). Esto <b>no es un cumplimiento individual</b>: la app no asigna tareas a una responsable concreta; el cumplimiento de la página 1 es el del turno.</div>
  <div class="method"><b>Metodología.</b> Cumplimiento = tareas completas / tareas previstas, usando la plantilla editable actual y el patrón de apertura A/B según día o festivo. Se incluyen Mañana/Tarde/Cierre en Tienda y Apertura/Día/Cierre en Coordinación. El reparto cuenta marcas (tareas y subtareas) por trabajadora; su suma es el total de marcas del turno. Los datos son una foto de la Orange del 14/12/2026. El histórico diario usa tareas completas; la cabecera «hoy» suma subtareas (14/12: 46/47 · 98% en el histórico y 50/55 · 91% en la cabecera).</div>
  <div class="footer"><span>MalatoGestión · cumplimiento y reparto</span><span>Generado el 14/12/2026 · 20:47</span></div>
</div>
</body></html>'''
out=BASE/'docs/informes/Informe-cumplimiento-turnos-trabajadoras-2026-12-07_a_2026-12-14.html'
out.write_text(HTML,encoding='utf-8')
print(out, len(HTML))

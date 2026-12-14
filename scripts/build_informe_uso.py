import json, html, datetime
from pathlib import Path
BASE=Path('/home/jon/Harness_aplicaciones/Malatogestion')
data=json.load(open(BASE/'docs/_uso_aggregate.json'))
workers=data['workers']; total=data['total']; by_role=data['by_role']
role_names={'tienda':'Tienda','coordinacion':'Coordinación'}
# colores por puesto
colors={'tienda':['#1E9A45','#2EC258','#116A34'],'coordinacion':['#7E22CE','#A855F7']}
# ordenar para color estable
for role in ('tienda','coordinacion'):
    idx=0
    for w in workers:
        if w['puesto']==role:
            w['color']=colors[role][idx % len(colors[role])]; idx+=1
        w['label']=f"{role_names[w['puesto']]} {w['numero']} · {w['ini']}"
maxmarks=max(w['marks'] for w in workers)
maxshare=max(w['share'] for w in workers)
# semanas: usar etiqueta dd/mm y marcar parcial
weeks=data['weeks']
last_week=weeks[-1]['week'] if weeks else ''

def esc(s): return html.escape(str(s))
# tarjetas
cards=''
for w in workers:
    bar=w['share']/maxshare*100 if maxshare else 0
    cards+=f'''<div class="worker">
      <div class="wtop"><div><div class="wrole">{esc(role_names[w['puesto']])} {w['numero']}</div><div class="wname">{esc(w['ini'])}</div></div><div class="big">{w['share']:.1f}<small>%</small></div></div>
      <div class="bar"><i style="width:{bar:.1f}%;background:{w['color']}"></i></div>
      <div class="stats"><span><b>{w['marks']}</b> marcas</span><span><b>{w['days']}</b> días activos</span><span><b>{w['role_share']:.1f}%</b> de su equipo</span><span><b>{w['per_day']:.1f}</b> / día activo</span></div>
    </div>'''

# ranking rows
rows=''
for i,w in enumerate(workers,1):
    rows+=f'''<tr><td class="rank">{i}</td><td><span class="dot" style="background:{w['color']}"></span><b>{esc(w['label'])}</b></td><td>{w['marks']}</td><td>{w['share']:.1f}%</td><td>{w['role_share']:.1f}%</td><td>{w['days']}</td><td>{w['per_day']:.1f}</td><td>{w['last7']}</td></tr>'''

# weekly stacked chart
maxw=max(x['total'] for x in weeks) if weeks else 1
week_bars=''
for x in weeks:
    segs=''
    # ordenar por trabajador para color estable
    for w in workers:
        val=x['by_worker'].get(w['id'],0)
        if val:
            segs+=f'<i style="height:{val/maxw*100:.1f}%;background:{w["color"]}" title="{esc(w["label"])}: {val}"></i>'
    label=x['week'][8:10]+'/'+x['week'][5:7]
    partial=' <em>parcial</em>' if x['week']==last_week else ''
    week_bars+=f'<div class="wcol"><div class="wval">{x["total"]}</div><div class="stack">{segs}</div><div class="wlab">{label}{partial}</div></div>'

# role split
role_tot=sum(by_role.values()) or 1
tienda_pct=by_role.get('tienda',0)/role_tot*100
coord_pct=by_role.get('coordinacion',0)/role_tot*100

# legends
legend=''
for w in workers:
    legend+=f'<span><i style="background:{w["color"]}"></i>{esc(w["label"])}</span>'

last7=sum(w['last7'] for w in workers)
days=(datetime.date.fromisoformat(data['last'])-datetime.date.fromisoformat(data['first'])).days+1
last7_label=f"del {datetime.date.fromisoformat(data['last7_start']).strftime('%d')} al {datetime.date.fromisoformat(data['last']).strftime('%d/%m')}"
period=f"{datetime.date.fromisoformat(data['first']).strftime('%d/%m/%Y')} – {datetime.date.fromisoformat(data['last']).strftime('%d/%m/%Y')}"
generated='14/12/2026 · 20:22'

coord=[w for w in workers if w['puesto']=='coordinacion']
tienda=[w for w in workers if w['puesto']=='tienda']
lectura_coord='Coordinación: ' + '; '.join(f"{w['ini']} {w['role_share']:.1f}% del equipo y {w['days']} días activos" for w in coord) + '.'
lectura_tienda='Tienda: ' + '; '.join(f"{w['ini']} {w['role_share']:.1f}% del equipo y {w['days']} días activos" for w in tienda) + '.'

HTML=f'''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>MalatoGestión · Informe de uso</title>
<style>
@page{{size:A4;margin:0}}
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;background:#EEE9DC}}
body{{font-family:Arial,Helvetica,sans-serif;color:#13251A;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
.page{{width:210mm;min-height:297mm;padding:14mm 15mm;background:#fff;position:relative;page-break-after:always}}
.page:last-child{{page-break-after:auto}}
.topbar{{background:linear-gradient(135deg,#1E9A45,#146B30);color:#fff;border-radius:14px;padding:13px 15px;display:flex;align-items:center;justify-content:space-between}}
.brand{{display:flex;align-items:center;gap:10px}}.mark{{width:38px;height:38px;border-radius:10px;background:#fff;color:#146B30;display:grid;place-items:center;font-size:25px;font-weight:900}}
.brand h1{{font-size:21px;margin:0;line-height:1}}.brand p{{margin:4px 0 0;font-size:10px;opacity:.9}}
.topdate{{text-align:right;font-size:9px;line-height:1.30}}.topdate b{{display:block;font-size:12px}}
.eyebrow{{color:#146B30;font-size:10px;font-weight:900;letter-spacing:.10em;text-transform:uppercase;margin:14px 0 3px}}
h1.title{{font-size:32px;line-height:1.05;margin:0 0 6px;letter-spacing:-.02em}}
.subtitle{{font-size:13px;color:#5E6E63;margin:0 0 14px}}
.kpis{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:14px 0 16px}}
.kpi{{background:#F7FDF9;border:1px solid #D6EDDD;border-radius:10px;padding:9px 10px}}
.kpi span{{display:block;text-transform:uppercase;font-size:8px;letter-spacing:.08em;color:#5E6E63;font-weight:850}}
.kpi b{{display:block;font-size:24px;color:#146B30;line-height:1.1;margin-top:3px}}
.kpi small{{display:block;font-size:9px;color:#5E6E63;margin-top:2px}}
h2{{font-size:17px;margin:15px 0 7px;color:#146B30;letter-spacing:-.02em}}
h2 small{{font-size:10px;font-weight:400;color:#5E6E63;letter-spacing:0}}
.workers{{display:grid;grid-template-columns:1fr 1fr;gap:9px}}
.worker{{border:1px solid #D6EDDD;border-radius:11px;padding:10px;background:#FCFEFD}}
.wtop{{display:flex;justify-content:space-between;align-items:flex-start;gap:6px}}
.wrole{{font-size:8px;text-transform:uppercase;letter-spacing:.08em;color:#5E6E63;font-weight:850}}
.wname{{font-size:17px;font-weight:800;margin-top:2px}}
.big{{font-size:29px;line-height:1;font-weight:900;color:#146B30}}.big small{{font-size:12px;font-weight:800}}
.bar{{height:7px;background:#E5F1E8;border-radius:99px;margin:9px 0 8px;overflow:hidden}}.bar i{{display:block;height:100%;border-radius:99px}}
.stats{{display:grid;grid-template-columns:1fr 1fr;gap:4px 8px;font-size:9px;color:#5E6E63}}.stats b{{color:#13251A;font-size:10px}}
.note{{background:#FFF9EE;border:1px solid #EBCB91;border-radius:10px;padding:9px 11px;margin:13px 0;font-size:10px;line-height:1.45;color:#5A4B32}}
.note b{{color:#8A4B00}}
.footer{{position:absolute;bottom:10mm;left:15mm;right:15mm;border-top:1px solid #D6EDDD;padding-top:6px;display:flex;justify-content:space-between;font-size:8px;color:#7A837D}}
.chart{{border:1px solid #D6EDDD;border-radius:11px;padding:12px 12px 8px;background:#FCFEFD}}
.week-chart{{height:170px;display:flex;align-items:flex-end;gap:14px;border-bottom:1px solid #D6EDDD;padding:0 6px}}
.wcol{{flex:1;height:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center;min-width:0}}
.wval{{font-size:9px;font-weight:800;color:#395045;margin-bottom:3px}}
.stack{{width:38px;max-width:75%;height:calc(100% - 20px);display:flex;flex-direction:column-reverse;border-radius:5px 5px 0 0;overflow:hidden}}
.stack i{{display:block;width:100%}}.wlab{{font-size:8px;color:#5E6E63;margin-top:5px;white-space:nowrap}}.wlab em{{font-style:normal;color:#B7791F;font-weight:700}}
.legend{{display:flex;gap:8px 14px;flex-wrap:wrap;margin-top:10px;font-size:8px;color:#5E6E63}}.legend span{{display:flex;align-items:center;gap:4px}}.legend i{{display:inline-block;width:10px;height:10px;border-radius:3px}}
table{{width:100%;border-collapse:collapse;margin-top:8px;font-size:10px}}th{{text-align:left;font-size:8px;text-transform:uppercase;color:#5E6E63;border-bottom:1px solid #D6EDDD;padding:5px 4px}}td{{padding:6px 4px;border-bottom:1px solid #EDF5EF}}td.rank{{color:#8A938F;font-weight:800}}tr:last-child td{{border-bottom:none}}.dot{{display:inline-block;width:8px;height:8px;border-radius:50%;margin-right:5px}}
.two{{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:8px}}
.card{{border:1px solid #D6EDDD;border-radius:11px;padding:11px;background:#FCFEFD}}.card h3{{font-size:12px;margin:0 0 4px;color:#146B30}}.card p{{font-size:10px;line-height:1.45;color:#5E6E63;margin:0}}
.rolebar{{height:14px;border-radius:99px;overflow:hidden;display:flex;margin:9px 0 5px}}.rolebar i{{display:block;height:100%}}
.method{{font-size:9px;line-height:1.5;color:#5E6E63;border-top:1px solid #D6EDDD;margin-top:13px;padding-top:8px}}.method b{{color:#13251A}}
.pill{{display:inline-block;background:#F3E8FF;color:#6B21A8;border:1px solid #D8B4FE;border-radius:99px;padding:3px 8px;font-size:9px;font-weight:800;margin-top:4px}}
@media print{{.page{{box-shadow:none}}}}
</style></head><body>
<div class="page">
  <div class="topbar"><div class="brand"><div class="mark">M</div><div><h1>MalatoGestión</h1><p>Informe de uso del equipo</p></div></div><div class="topdate"><b>{period}</b>Generado: {generated}</div></div>
  <div class="eyebrow">Uso de la aplicación · Tienda y Coordinación</div>
  <h1 class="title">¿Quién está usando<br>más la app?</h1>
  <p class="subtitle">Marcas de tareas y subtareas completadas por cada trabajadora. La Jefa queda excluida de este informe.</p>
  <div class="kpis">
    <div class="kpi"><span>Marcas totales</span><b>{total:,}</b><small>tareas y subtareas</small></div>
    <div class="kpi"><span>Trabajadoras</span><b>{len(workers)}</b><small>2 coordinación · 3 tienda</small></div>
    <div class="kpi"><span>Días del periodo</span><b>{days}</b><small>{period}</small></div>
    <div class="kpi"><span>Últimos 7 días</span><b>{last7}</b><small>{last7_label}</small></div>
  </div>
  <h2>Uso relativo por trabajadora <small>% sobre el total de Tienda + Coordinación</small></h2>
  <div class="workers">{cards}</div>
  <div class="note"><b>Cómo se lee:</b> el porcentaje es la parte de las marcas totales que hizo cada persona. «De su equipo» compara solo dentro de Tienda o dentro de Coordinación. No es un porcentaje de cumplimiento individual: el cumplimiento que calcula la app es por turno/puesto. Para medir cumplimiento individual habría que asignar las tareas a una responsable concreta.</div>
  <div class="footer"><span>Fuente: estado real de la Orange · marcas de tareas</span><span>Sin Jefa · {data["excluded_jefa"]} marcas excluidas</span></div>
</div>

<div class="page">
  <div class="topbar"><div class="brand"><div class="mark">M</div><div><h1>MalatoGestión</h1><p>Informe de uso · detalle</p></div></div><div class="topdate"><b>{period}</b>Versión 2026.12.14-1</div></div>
  <div class="eyebrow">Actividad semanal</div>
  <h2>Evolución de las marcas <small>semana a semana · la última semana está incompleta</small></h2>
  <div class="chart"><div class="week-chart">{week_bars}</div><div class="legend">{legend}</div></div>

  <div class="eyebrow">Ranking</div>
  <h2>Detalle por trabajadora</h2>
  <table><thead><tr><th>#</th><th>Trabajadora</th><th>Marcas</th><th>% total</th><th>% equipo</th><th>Días activos</th><th>Media/día</th><th>Últimos 7</th></tr></thead><tbody>{rows}</tbody></table>

  <div class="two">
    <div class="card"><h3>Reparto por equipo</h3><p>Tienda concentra el {tienda_pct:.1f}% de las marcas y Coordinación el {coord_pct:.1f}%.</p><div class="rolebar"><i style="width:{tienda_pct:.1f}%;background:#1E9A45"></i><i style="width:{coord_pct:.1f}%;background:#7E22CE"></i></div><p>Tienda {by_role.get("tienda",0):,} · Coordinación {by_role.get("coordinacion",0):,}</p></div>
    <div class="card"><h3>Lectura rápida</h3><p>{lectura_coord}</p><p style="margin-top:5px">{lectura_tienda}</p></div>
  </div>

  <div class="method"><b>Metodología.</b> Se han contado las marcas guardadas en <b>estado real de la Orange</b> (tareas y subtareas completadas). El periodo va del <b>{datetime.date.fromisoformat(data['first']).strftime('%d/%m/%Y')} al {datetime.date.fromisoformat(data['last']).strftime('%d/%m/%Y')}</b>. El porcentaje de uso es <b>marcas de la trabajadora / marcas totales de Tienda + Coordinación</b>. Los «días activos» son días distintos con al menos una marca. La Jefa ({data["excluded_jefa"]} marcas) queda excluida. La última semana es parcial: solo incluye hasta el {datetime.date.fromisoformat(data["last"]).strftime('%d/%m')}.<br><br><b>Limitación importante:</b> la app no asigna cada tarea a una persona concreta; guarda quién la marca. Por eso este informe mide <b>uso/participación</b>, no rendimiento individual. Para obtener un % de cumplimiento por trabajadora habría que añadir una «responsable asignada» a cada tarea.</div>
  <div class="footer"><span>MalatoGestión · informe de uso</span><span>Generado el 14/12/2026 · 20:22</span></div>
</div>
</body></html>'''
out=BASE/f"docs/informes/Informe-uso-trabajadoras-{datetime.date.fromisoformat(data['first']):%Y-%m-%d}_a_{datetime.date.fromisoformat(data['last']):%Y-%m-%d}.html"
out.write_text(HTML,encoding='utf-8')
print(out, len(HTML))

import json, re, datetime, collections
from pathlib import Path
BASE=Path('/home/jon/Harness_aplicaciones/Malatogestion')
EST=json.load(open(BASE/'docs/_estado_uso.json'))['estado']
D=json.load(open(BASE/'docs/_actividades_uso.json'))
marcas=EST.get('marcas',{})
START=datetime.date(2026,12,7); END=datetime.date(2026,12,14)
DAYS=['LUN','MAR','MIE','JUE','VIE','SAB','DOM']; FEST=set(D['gerencia'].get('festivos',[]))
WORKERS={'co1':('Coordinación 1','S.M.'),'co2':('Coordinación 2','Y.M.'),'op1':('Tienda 1','T.1.'),'op2':('Tienda 2','S.A.'),'op3':('Tienda 3','Artxi')}
def wd(f): return DAYS[f.weekday()]
def nolab(f): return f.weekday()==6 or f.isoformat() in FEST
def marked(f,page,key): return f.isoformat()+'|'+page+'|'+key in marcas
def is_done(f,page,pre,idx,t):
    key=pre+str(idx); parts=t.get('partes') or []
    if parts: return all(marked(f,page,key+'.'+str(j)) for j in range(len(parts)))
    return marked(f,page,key)
def count(f,page,pre,tareas):
    h=n=0
    for i,t in enumerate(tareas or []):
        if t.get('aviso') or t.get('activa') is False: continue
        n+=1
        if is_done(f,page,pre,i,t): h+=1
    return h,n
def shifts(f,role):
    out={}; daytask='DOM' if nolab(f) else wd(f)
    if role=='tienda':
        for sh,name in (('manana','Mañana'),('tarde','Tarde')):
            P=D['tienda'][sh]; h=n=0
            for arr,pre in ((P.get('rutina') or [],sh[0]+'r'),(P.get('porDia',{}).get(daytask) or [],sh[0]+'d'),(P.get('antes') or [],sh[0]+'a')):
                hh,nn=count(f,'op',pre,arr); h+=hh; n+=nn
            out[name]=(h,n)
        h=n=0
        for si,sec in enumerate(D['tienda'].get('cierre') or []):
            hh,nn=count(f,'op',str(si)+'_',sec.get('tareas') or []); h+=hh; n+=nn
        out['Cierre']=(h,n)
    else:
        pat='B' if nolab(f) else 'A'; ap=D['coordinacion']['apertura'][pat]; h=n=0
        for bi,b in enumerate(ap.get('bloques') or []):
            hh,nn=count(f,'co',pat+str(bi)+'_',b.get('tareas') or []); h+=hh; n+=nn
        out['Apertura']=(h,n)
        h=n=0
        for arr,pre in ((D['coordinacion']['dia'].get('rutina') or [],'dr'),(D['coordinacion']['dia'].get('porDia',{}).get(daytask) or [],'dd')):
            hh,nn=count(f,'co',pre,arr); h+=hh; n+=nn
        out['Día']=(h,n)
        h=n=0
        for si,sec in enumerate(D['coordinacion'].get('cierre') or []):
            hh,nn=count(f,'co','c'+str(si)+'_',sec.get('tareas') or []); h+=hh; n+=nn
        out['Cierre']=(h,n)
    return out
# daily data
days=[]
d=START
while d<=END:
    days.append({'date':d.isoformat(),'label':d.strftime('%d/%m'),'weekday':wd(d),'fest':d.isoformat() in FEST,
                 'tienda':shifts(d,'tienda'),'coordinacion':shifts(d,'coordinacion')})
    d+=datetime.timedelta(days=1)
# summaries
sums={}
for role,keys in (('tienda',['Mañana','Tarde','Cierre']),('coordinacion',['Apertura','Día','Cierre'])):
    sums[role]={}
    for sh in keys:
        h=sum(x[role][sh][0] for x in days); n=sum(x[role][sh][1] for x in days)
        sums[role][sh]=(h,n,round(100*h/n) if n else 0)
    h=sum(x[role][k][0] for x in days for k in keys); n=sum(x[role][k][1] for x in days for k in keys)
    sums[role]['__total']=(h,n,round(100*h/n) if n else 0)
# worker marks by shift
def shift_of(key):
    key=key.split('.')[0]
    if re.match(r'^[AB]\d+_',key): return 'Apertura'
    if re.match(r'^(dr|dd)\d+$',key): return 'Día'
    if re.match(r'^c\d+_',key): return 'Cierre'
    if re.match(r'^(mr|md|ma)\d+$',key): return 'Mañana'
    if re.match(r'^(tr|td|ta)\d+$',key): return 'Tarde'
    if re.match(r'^\d+_',key): return 'Cierre'
    return None
worker_marks={q:collections.Counter() for q in WORKERS}
for k,v in marcas.items():
    dia=k.split('|')[0]
    if dia<START.isoformat(): continue
    q=(v or {}).get('q') if isinstance(v,dict) else None
    if q not in WORKERS: continue
    key=k.split('|')[2]
    sh=shift_of(key)
    if sh: worker_marks[q][sh]+=1
reparto={}
for role,qs,keys in (('tienda',['op1','op2','op3'],['Mañana','Tarde','Cierre']),('coordinacion',['co1','co2'],['Apertura','Día','Cierre'])):
    totals={sh:sum(worker_marks[q][sh] for q in qs) for sh in keys}
    rows=[]
    for q in qs:
        cells={sh:worker_marks[q][sh] for sh in keys}
        rows.append({'id':q,'nombre':WORKERS[q][1],'rol':WORKERS[q][0],'cells':cells,'total':sum(cells.values()),
                     'pct':{sh:round(100*cells[sh]/totals[sh]) if totals[sh] else 0 for sh in keys}})
    rows.sort(key=lambda x:(-x['total'],x['id']))
    reparto[role]={'rows':rows,'totals':totals,'total':sum(totals.values())}
# jefa excluded (marks in period by q ge1)
jefa=sum(1 for k,v in marcas.items() if k.split('|')[0]>=START.isoformat() and isinstance(v,dict) and v.get('q')=='ge1')
out={'start':START.isoformat(),'end':END.isoformat(),'days':days,'sums':sums,'reparto':reparto,'jefa':jefa}
(BASE/'docs/_cumplimiento_datos.json').write_text(json.dumps(out,ensure_ascii=False,indent=1))
print('total jefa',jefa)
for role in ('tienda','coordinacion'):
    print(role,{k:v for k,v in sums[role].items()})
    for r in reparto[role]['rows']: print(r['nombre'],r['cells'],r['pct'],r['total'])

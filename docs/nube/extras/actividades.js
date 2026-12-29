/* Actividades por perfil · Jefa. Reproduce el boceto dentro de la app. */
(function(){
  const PERFILES = [
    { id:"g-tienda", nombre:"Tienda genérico", tipo:"tienda", generico:true,  nota:"aplica a 3 tiendas" },
    { id:"t1", nombre:"Tienda 1", tipo:"tienda", generico:false },
    { id:"t2", nombre:"Tienda 2", tipo:"tienda", generico:false },
    { id:"t3", nombre:"Tienda 3", tipo:"tienda", generico:false },
    { id:"g-coord", nombre:"Coordinación genérico", tipo:"coordinacion", generico:true, nota:"aplica a 2 coordinadoras" },
    { id:"g-asador", nombre:"Asador", tipo:"asador", generico:true, nota:"solo sábados, domingos y festivos" },
    { id:"c1", nombre:"Coordinación 1", tipo:"coordinacion", generico:false },
    { id:"c2", nombre:"Coordinación 2", tipo:"coordinacion", generico:false },
    { id:"jefa", nombre:"Jefa", tipo:"gerencia", generico:false }
  ];
  const DIAS=[["LUN","Lunes"],["MAR","Martes"],["MIE","Miércoles"],["JUE","Jueves"],["VIE","Viernes"],["SAB","Sábado"],["DOM","Domingo"]];
  const NOMBRE_DIA={LUN:"lunes",MAR:"martes",MIE:"miércoles",JUE:"jueves",VIE:"viernes",SAB:"sábado",DOM:"domingo"};
  let ACT=null, filtro="Todos", perfilAbierto="g-tienda";
  let modoEstado=false, fechaEstado="";
  let perfilSel="g-tienda", fTab="Mañana", qPerfil="";
  let fPerfil="Todos", fBloque="Todos", fEstado="Todos", fTexto="";
  const STATUS_PROFILES = [
    {id:"g-tienda", nombre:"Tienda general", tipo:"tienda", base:"g-tienda"},
    {id:"g-coord", nombre:"Coordinadoras general", tipo:"coordinacion", base:"g-coord"},
    {id:"jefa", nombre:"Jefa", tipo:"gerencia", base:"jefa"}
  ];
  let diaAct=(typeof semanaDe==="function" && typeof fechaSel!=="undefined" && fechaSel)?semanaDe(fechaSel):"LUN";
  const bloquesAbiertos=new Set(), tareasAbiertas=new Set();
  const $=s=>document.querySelector(s);
  const esc=s=>String(s==null?"":s).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");
  const clone=o=>JSON.parse(JSON.stringify(o||{}));

  function snapshot(){ return { tienda:clone(DATOS.tienda), coordinacion:clone(DATOS.coordinacion), gerencia:clone(DATOS.gerencia), asador:clone(DATOS.asador) }; }
  function asegurar(){ if(!ACT||typeof ACT!=="object") ACT=snapshot(); ACT.tienda=ACT.tienda||clone(DATOS.tienda); ACT.coordinacion=ACT.coordinacion||clone(DATOS.coordinacion); ACT.gerencia=ACT.gerencia||clone(DATOS.gerencia); ACT.asador=ACT.asador||clone(DATOS.asador); }
  function aplicar(){ if(!ACT) return; try{ if(ACT.tienda) DATOS.tienda=ACT.tienda; if(ACT.coordinacion) DATOS.coordinacion=ACT.coordinacion; if(ACT.gerencia) DATOS.gerencia=ACT.gerencia; if(ACT.asador) DATOS.asador=ACT.asador; }catch(e){} }
  window.aplicarActividades=aplicar;
  async function cargarConfig(){
    try{
      const r=await fetch("/api/actividades",{cache:"no-store"}); if(!r.ok) return;
      const d=await r.json();
      if(d&&d.ok&&d.actividades&&typeof d.actividades==="object"&&Object.keys(d.actividades).length){
        ACT=d.actividades; aplicar();
        if(typeof pinta==="function"&&typeof quien!=="undefined"&&quien){ try{pinta();}catch(e){} }
      }
    }catch(e){}
  }

  function perfil(id){ return PERFILES.find(p=>p.id===id); }
  function genericoDe(tipo){ return PERFILES.find(p=>p.generico&&p.tipo===tipo); }
  function dataDe(p){ if(p.tipo==="tienda") return ACT.tienda; if(p.tipo==="coordinacion") return ACT.coordinacion; if(p.tipo==="asador") return ACT.asador; return ACT.gerencia; }

  function limpiarSec(v){ return String(v || "").replace(/^(?:L-S|DyF)\s*·\s*/i, "").replace(/^BLOQUE\s*\d+\s*·\s*/i, "").trim(); }
  function nombreDe(D,key,def){ return (D.nombres && D.nombres[key]) || def; }
  function ponerNombre(D,key,valor){ D.nombres = D.nombres || {}; D.nombres[key] = String(valor || "").trim() || (D.nombres[key] || ""); }
  function nombreDiaDe(D,def){ return (D.nombres && D.nombres.porDia && D.nombres.porDia[diaAct]) || def; }
  function ponerNombreDia(D,valor){ D.nombres = D.nombres || {}; D.nombres.porDia = D.nombres.porDia || {}; D.nombres.porDia[diaAct] = String(valor || "").trim() || D.nombres.porDia[diaAct] || ""; }

  function bloquesDe(p){
    asegurar();
    const D=dataDe(p);
    if(p.tipo==="tienda"){
      const out=[];
      ["manana","tarde"].forEach(t=>{
        const n=t==="manana"?"Mañana":"Tarde";
        out.push({id:t+":rutina", nombre:nombreDe(D[t],"rutina","Rutina de la "+n.toLowerCase()), momento:n, arr:D[t].rutina, pre:t[0]+"r", setNombre:v=>ponerNombre(D[t],"rutina",v)});
        out.push({id:t+":dia", nombre:nombreDiaDe(D[t],"Tareas del día · "+(NOMBRE_DIA[diaAct]||"día")), momento:n, arr:D[t].porDia[diaAct], pre:t[0]+"d", setNombre:v=>ponerNombreDia(D[t],v)});
        out.push({id:t+":antes", nombre:nombreDe(D[t],"antes","Antes de irse"), momento:n, arr:D[t].antes, pre:t[0]+"a", setNombre:v=>ponerNombre(D[t],"antes",v)});
      });
      (D.cierre||[]).forEach((s,i)=>out.push({id:"cierre:"+i, nombre:String(s.sec||""), momento:"Cierre", arr:s.tareas, pre:i+"_", cierre:true, idx:i, setNombre:v=>s.sec=String(v||"").trim()}));
      return out;
    }
    if(p.tipo==="asador"){
      const out=[];
      ["sabado","domingo"].forEach(d=>{
        const x=(D.inicio||{})[d];
        if(!x) return;
        out.push({id:"asador:inicio:"+d, nombre:x.titulo || ("Tareas ordinarias de "+d),
          momento:"Inicio de jornada", arr:x.tareas||[], pre:d==="sabado"?"is":"id",
          setNombre:v=>{x.titulo=String(v||"").trim()||x.titulo;}});
      });
      (D.enAsador||[]).forEach((b,i)=>{
        out.push({id:"asador:en:"+i, nombre:b.titulo || ("Bloque "+(i+1)),
          momento:"En el Asador", arr:b.tareas||[], pre:"e"+i+"_",
          setNombre:v=>{b.titulo=String(v||"").trim()||b.titulo;}});
      });
      return out;
    }
    if(p.tipo==="coordinacion"){
      const out=[];
      ["A","B"].forEach(pat=>{ (D.apertura[pat].bloques||[]).forEach((b,i)=>{
        const sigla = pat==="A" ? "L-S" : "DyF";
        const grupoNombre = pat==="A" ? "L-S · Lunes a sábado" : "DyF · Domingos y festivos";
        out.push({id:"ap:"+pat+":"+i, grupo:grupoNombre, grupoTipo:(pat==="A"?"ls":"dyf"), nombre:(sigla+" · "+(limpiarSec(b.sec) || ("Apertura "+pat+" · bloque "+(i+1)))), momento:"Apertura", arr:b.tareas, pre:pat+i+"_", cierre:false, setNombre:v=>b.sec=limpiarSec(v)});
      }); });
      out.push({id:"dia:rutina",nombre:nombreDe(D.dia,"rutina","Rutina · todos los días"),momento:"Día",arr:D.dia.rutina,pre:"dr",setNombre:v=>ponerNombre(D.dia,"rutina",v)});
      out.push({id:"dia:dia",nombre:nombreDiaDe(D.dia,"Lo de hoy · "+(NOMBRE_DIA[diaAct]||"día")),momento:"Día",arr:D.dia.porDia[diaAct],pre:"dd",setNombre:v=>ponerNombreDia(D.dia,v)});
      (D.cierre||[]).forEach((s,i)=>out.push({id:"cci:"+i,nombre:limpiarSec(s.sec),momento:"Cierre",arr:s.tareas,pre:"c"+i+"_",cierre:true,idx:i,setNombre:v=>s.sec=limpiarSec(v)}));
      return out;
    }
    const specs=[
      ["entrada","Lo primero","Día","ge"],
      ["hoy","Lo de cada día","Día","gh"],
      ["lunes","Los lunes · pedidos","Lunes","gl"],
      ["martes","Los martes","Martes","gm"],
      ["mes","Abierto este mes","Mes","gv"],
      ["ofertas","Las ofertas","Mes","go"],
      ["miercoles","Los miércoles","Miércoles","gmi"],
      ["frutas","Frutas Tito","Día","gf"]
    ];
    const out=[];
    specs.forEach(([key,def,momento,pre])=>{
      if(D.ocultos && D.ocultos[key]) return;
      out.push({id:"g:"+key,key,nombre:nombreDe(D,key,def),momento,arr:D[key],pre,quitar:true,setNombre:v=>ponerNombre(D,key,v)});
    });
    (D.extra||[]).forEach((b,i)=>{
      out.push({id:"gx:"+i,key:"gx:"+i,nombre:b.nombre||"Bloque nuevo",momento:b.momento||"Día",arr:b.tareas||[],pre:"gx"+i+"_",quitar:true,extra:i,
        setNombre:v=>{b.nombre=String(v||"").trim()||b.nombre;}});
    });
    return out;
  }

  function inherited(p){ return p.generico?null:genericoDe(p.tipo); }
  function nActs(p){ if(p.tipo==="gerencia"||p.tipo==="asador") return bloquesDe(p).reduce((s,b)=>s+(b.arr||[]).length,0); const g=inherited(p); const gg=g?bloquesDe(g):[]; return gg.reduce((s,b)=>s+(b.arr||[]).length,0); }
  function totalDefiniciones(){ const count=(p)=>bloquesDe(p).reduce((s,b)=>s+(b.arr||[]).length,0); return count(PERFILES.find(p=>p.id==="g-tienda"))+count(PERFILES.find(p=>p.id==="g-coord"))+count(PERFILES.find(p=>p.id==="jefa")); }
  function totalBloques(){ return bloquesDe(PERFILES.find(p=>p.id==="g-tienda")).length+bloquesDe(PERFILES.find(p=>p.id==="g-coord")).length+bloquesDe(PERFILES.find(p=>p.id==="jefa")).length; }
  function totalActivas(){ let n=0; ["g-tienda","g-coord","jefa"].forEach(id=>{ const p=perfil(id); bloquesDe(p).forEach(b=>n+=(b.arr||[]).filter(t=>t.activa!==false).length); }); return n; }
  function visibles(){ return filtro==="Todos"?PERFILES:PERFILES.filter(p=>p.id===filtro); }

  function pintarFilaTarea(p,b,i,t,editable,taskKey){
    if(t.aviso) return "";
    const partes=Array.isArray(t.partes)?t.partes:[];
    const abierto=tareasAbiertas.has(taskKey);
    return `<tr class="act-tarea ${t.activa===false?"off":""}">
      <td><button class="mini-check ${t.activa!==false?"on":""}" type="button" data-act-toggle-t data-b="${esc(b.id)}" data-i="${i}" ${editable?"":"disabled"} aria-label="Activa">${t.activa!==false?"✓":""}</button>
        <input class="act-input" value="${esc(t.t)}" data-act-t data-b="${esc(b.id)}" data-i="${i}" ${editable?"":"readonly"}>
        ${t.n?`<div class="act-nota">${esc(t.n)}</div>`:""}</td>
      <td><button class="sub-toggle" type="button" data-act-toggle-sub data-key="${esc(taskKey)}">${abierto?"▾":"▸"} ${partes.length} subtarea${partes.length===1?"":"s"}</button>
        ${editable?`<button class="mini-add" type="button" data-act-add-sub data-b="${esc(b.id)}" data-i="${i}">+</button>`:""}</td>
      <td><button class="switch ${t.activa!==false?"on":""}" type="button" data-act-switch data-b="${esc(b.id)}" data-i="${i}" ${editable?"":"disabled"}><span></span></button></td>
      <td>${editable?`<button class="mini-del" type="button" data-act-del-t data-b="${esc(b.id)}" data-i="${i}">Quitar</button>`:""}</td>
    </tr>` + (abierto?`<tr class="act-sub"><td colspan="4"><div class="sub-lista">
      ${partes.map((s,j)=>`<div class="sub-fila"><span class="sub-bullet">↳</span><input class="sub-input" value="${esc(s)}" data-act-sub data-b="${esc(b.id)}" data-i="${i}" data-j="${j}" ${editable?"":"readonly"}>${editable?`<button class="sub-x" type="button" data-act-del-sub data-b="${esc(b.id)}" data-i="${i}" data-j="${j}">×</button>`:""}</div>`).join("")}
      ${editable?`<button class="mini-add" type="button" data-act-add-sub data-b="${esc(b.id)}" data-i="${i}">+ Subtarea</button>`:""}
    </div></td></tr>`:"");
  }

  function tabsDe(p){
    if(p.tipo==="tienda") return ["Mañana","Tarde","Cierre"];
    if(p.tipo==="coordinacion") return ["Apertura","Día","Cierre"];
    const vistos=[];
    bloquesDe(p).forEach(b=>{ if(!vistos.includes(b.momento)) vistos.push(b.momento); });
    return vistos.length?vistos:["Día"];
  }
  function nBloquesPerfil(p){
    if(p.tipo==="gerencia") return bloquesDe(p).length;
    if(p.tipo==="asador") return bloquesDe(p).length;
    const g=inherited(p); return g?bloquesDe(g).length:0;
  }
  function nActsPerfil(p){
    if(p.tipo==="gerencia") return bloquesDe(p).reduce((s,b)=>s+b.arr.length,0);
    if(p.tipo==="asador") return bloquesDe(p).reduce((s,b)=>s+(b.arr||[]).length,0);
    const g=inherited(p); return g?bloquesDe(g).reduce((s,b)=>s+b.arr.length,0):0;
  }
  function progresoBloque(b){
    let tot=0, hec=0;
    const esAsador=String(b.id||"").startsWith("asador:");
    const marca=(f,k)=>esAsador && typeof hechaRolEn==="function" ? hechaRolEn(f,"as",k) : hechaEn(f,k);
    (b.arr||[]).forEach((t,i)=>{
      if(t.aviso) return;
      const partes=Array.isArray(t.partes)?t.partes:[];
      if(partes.length){ tot+=partes.length; partes.forEach((_,j)=>{ if(marca(fechaSel,b.pre+i+"."+j)) hec++; }); }
      else { tot++; if(marca(fechaSel,b.pre+i)) hec++; }
    });
    return {tot,hec,pct:tot?Math.round(100*hec/tot):0};
  }
  function tareaHTML(b,i,t,editable){
    if(t.aviso) return "";
    const partes=Array.isArray(t.partes)?t.partes:[];
    const key=b.id+"|"+i;
    const abierto=tareasAbiertas.has(key);
    const activa=t.activa!==false;
    if(!editable){
      return `<div class="tarea ro"><span class="dot ${activa?"on":""}"></span><span class="t-read">${esc(t.t)}</span>${partes.length?`<span class="cuenta">${partes.length} sub</span>`:""}</div>` +
        (t.n?`<span class="t-n-ro">${esc(t.n)}</span>`:"") +
        (partes.length?`<div class="subpanel ro"><div class="sub-lista">${partes.map(s=>`<div class="sub-fila"><span class="sub-bullet">↳</span><span>${esc(s)}</span></div>`).join("")}</div></div>`:"");
    }
    return `<div class="tarea ${activa?"":"inactiva"}">
      <span class="dot ${activa?"on":""}"></span>
      <input class="t-input" value="${esc(t.t)}" data-act-t data-b="${esc(b.id)}" data-i="${i}" maxlength="300" aria-label="Actividad">
      <button class="sub-toggle" type="button" data-act-toggle-sub data-key="${esc(key)}">${abierto?"▾":"▸"} ${partes.length} subtarea${partes.length===1?"":"s"}</button>
      <button class="switch ${activa?"on":""}" type="button" data-act-switch data-b="${esc(b.id)}" data-i="${i}" aria-label="Activa"><span></span></button>
      <button class="mini-del" type="button" data-act-del-t data-b="${esc(b.id)}" data-i="${i}">Quitar</button>
      <input class="t-n" data-act-n data-b="${esc(b.id)}" data-i="${i}" value="${esc(t.n||"")}" placeholder="Observación (opcional)" maxlength="300">
    </div>` +
    (abierto?`<div class="subpanel"><div class="sub-lista">
      ${partes.map((sub,j)=>`<div class="sub-fila"><span class="sub-bullet">↳</span><input class="sub-input" value="${esc(sub)}" data-act-sub data-b="${esc(b.id)}" data-i="${i}" data-j="${j}" maxlength="200"><button class="sub-x" type="button" data-act-del-sub data-b="${esc(b.id)}" data-i="${i}" data-j="${j}">×</button></div>`).join("")}
      <button class="mini-add" type="button" data-act-add-sub data-b="${esc(b.id)}" data-i="${i}">+ Subtarea</button>
    </div></div>`:"");
  }

  function pintar(){
    asegurar();
    perfilAbierto=perfilSel;
    const p=perfil(perfilSel) || PERFILES[0];
    const editable=p.generico || p.id==="jefa";
    const base=editable ? p : genericoDe(p.tipo);
    const tabs=tabsDe(p);
    if(!tabs.includes(fTab)) fTab=tabs[0];
    const bloques=bloquesDe(base).filter(b=>b.momento===fTab);
    const grupos=[
      {t:"Genéricos", ps:PERFILES.filter(x=>x.generico && x.tipo!=="asador")},
      {t:"Tiendas", ps:PERFILES.filter(x=>x.tipo==="tienda"&&!x.generico)},
      {t:"Coordinación", ps:PERFILES.filter(x=>x.tipo==="coordinacion"&&!x.generico)},
      {t:"Asador", ps:PERFILES.filter(x=>x.tipo==="asador")},
      {t:"Jefatura", ps:PERFILES.filter(x=>x.tipo==="gerencia")}
    ];
    let html=`<style>
      .act-app{display:grid;grid-template-columns:232px 1fr;width:calc(100vw - 32px);max-width:1180px;margin-left:50%;transform:translateX(-50%);min-height:calc(100vh - 190px);background:#fff;border:1px solid #D6EDDD;border-radius:14px;overflow:hidden;color:#13251A;font:14px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}
      .act-rail{background:#fff;border-right:1px solid #D6EDDD;padding:11px 8px 12px;min-width:0}
      .act-rail h3{margin:0 0 2px;font-size:17px;color:#1E9A45;letter-spacing:-.03em}
      .act-rail .sub{font-size:9.5px;color:#5E6E63;margin:0 0 9px}
      .act-buscar{display:flex;align-items:center;gap:5px;background:#F7FDF9;border:1px solid #D6EDDD;border-radius:8px;height:39px;padding:0 9px;color:#5E6E63;margin-bottom:8px}
      .act-buscar input{border:0;outline:0;background:transparent;font:inherit;font-size:11px;width:100%;color:#13251A}
      .act-grupo{font-size:7.5px;font-weight:900;letter-spacing:.12em;color:#5E6E63;text-transform:uppercase;margin:10px 4px 3px;display:flex;justify-content:space-between}
      .grupo-bloques{display:flex;align-items:center;gap:7px;margin:12px 4px 5px;padding:4px 7px;border-left:3px solid #1E9A45;background:#F3FBF6;font-size:9.5px;font-weight:900;letter-spacing:.05em;color:#1E6B36}
      .grupo-bloques.dyf{border-left-color:#7B4FA5;background:#F7F1FC;color:#5E357F}
      .grupo-bloques:after{content:"";flex:1;height:1px;background:currentColor;opacity:.22}
      .pick{width:100%;display:flex;align-items:center;gap:7px;border:1px solid transparent;background:transparent;border-radius:8px;padding:6px;text-align:left;font:inherit;color:#13251A;cursor:pointer;min-height:45px}
      .pick:hover{background:#F7FDF9}.pick.on{background:#EAF8EF;border-color:#B9E3C6}
      .pick .ini{width:29px;height:29px;border-radius:8px;background:#EEF6FA;color:#2B6CB0;display:grid;place-items:center;font-size:10px;font-weight:900;flex:0 0 auto}
      .pick.gen .ini{background:#1E9A45;color:#fff}
      .pick .txt{flex:1;min-width:0}.pick b{display:block;font-size:11px;line-height:1.15;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.pick small{display:block;font-size:8.5px;color:#5E6E63;margin-top:1px}
      .pick .num{font-size:8.5px;color:#5E6E63;font-weight:800}
      .act-main{min-width:0;max-width:none!important;width:100%;margin:0;padding:0;display:flex;flex-direction:column;background:#FBFEFC}
      .detalle{padding:13px 16px 10px;border-bottom:1px solid #EAF3ED}
      .miga{font-size:9px;color:#5E6E63;margin-bottom:2px}.miga b{color:#1E9A45}
      .det-head{display:flex;justify-content:space-between;gap:8px;align-items:flex-start;flex-wrap:wrap}
      .det-head h2{font-size:22px;margin:0;letter-spacing:-.035em}.det-tag{display:inline-block;background:#EEF6FA;border:1px solid #D4E7F2;color:#2B6CB0;border-radius:99px;padding:2px 7px;font-size:8px;font-weight:850;margin-top:4px}
      .det-acciones{display:flex;gap:5px;flex-wrap:wrap}
      .tab{background:#fff;border:1px solid #D6EDDD;border-radius:99px;padding:6px 10px;font:inherit;font-size:10px;font-weight:800;color:#5E6E63;cursor:pointer;min-height:34px}
      .tab.on{background:#1E9A45;border-color:#1E9A45;color:#fff}
      .tabs{display:flex;gap:5px;flex-wrap:wrap;margin:9px 0 0}
      .aviso-heredado{background:#F7FBFD;border:1px solid #DCEBF3;color:#2B6CB0;border-radius:8px;padding:7px 9px;font-size:10px;margin:9px 0;display:flex;justify-content:space-between;gap:8px;align-items:center;flex-wrap:wrap}
      .bloques{padding:9px 16px 70px;overflow:auto;flex:1}
      .bloque{background:#fff;border:1px solid #D6EDDD;border-radius:10px;margin-bottom:7px;overflow:hidden}
      .bcab{display:flex;align-items:flex-start;gap:7px;padding:9px 10px;min-height:62px;cursor:pointer}
      .bcab .toggle{width:26px;height:26px;border:1px solid #CDE7D6;background:#fff;color:#1E9A45;border-radius:7px;font-weight:900;cursor:pointer;flex:0 0 auto;margin-top:1px}
      .bcab .toggle.open{background:#1E9A45;border-color:#1E9A45;color:#fff}
      .bhead{flex:1;min-width:0;display:flex;flex-direction:column;gap:3px}
      .bname-input{border:1px solid transparent;background:transparent;border-radius:5px;padding:2px 4px;font:inherit;font-size:13px;font-weight:850;color:#13251A;flex:1;min-width:80px;width:100%}
      .bname-input:hover{border-color:#D6EDDD;background:#fff}.bname-input:focus{outline:none;border-color:#2EC258;background:#fff;box-shadow:0 0 0 3px rgba(46,194,88,.12)}
      .bcab .bname-ro{flex:1;font-size:13px;font-weight:850;min-width:80px;padding:2px 4px;color:#13251A}
      .bmeta{display:flex;align-items:center;gap:7px;min-width:0}
      .bcab .cuenta{font-size:9.8px;color:#5E6E63;white-space:nowrap;font-weight:650}
      .bcab .prog{width:72px;height:6px;border-radius:99px;background:#E9F2EC;overflow:hidden;flex:0 1 auto;min-width:38px}.bcab .prog span{display:block;height:100%;background:#1E9A45;border-radius:99px}
      .bcab .acciones-b{display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end;flex:0 0 auto;max-width:150px}
      .tareas{display:none;border-top:1px solid #F0F6F2;padding:2px 9px 7px}.bloque.abierto .tareas{display:block}
      .tarea{display:flex;align-items:center;gap:5px;padding:6px 1px;border-bottom:1px solid #F5FAF7;min-height:36px;flex-wrap:wrap}
      .t-n{flex:1 1 100%;margin:2px 0 1px 18px;border:1px solid transparent;background:transparent;border-radius:5px;padding:2px 4px;font:inherit;font-size:9.5px;color:#5E6E63;width:calc(100% - 18px)}
      .t-n:hover{border-color:#D6EDDD;background:#fff}.t-n:focus{outline:none;border-color:#2EC258;background:#fff;box-shadow:0 0 0 3px rgba(46,194,88,.12)}
      .t-n-ro{flex:1 1 100%;margin:0 0 3px 22px;font-size:9.5px;color:#7A877D}
      .tarea .dot{width:7px;height:7px;border-radius:50%;background:#D9E7DE;flex:0 0 auto}.tarea .dot.on{background:#1E9A45}
      .t-input{border:1px solid transparent;background:transparent;border-radius:5px;padding:3px 4px;font:inherit;font-size:11px;color:#13251A;flex:1;min-width:100px;width:100%}
      .t-input:hover{border-color:#D6EDDD;background:#fff}.t-input:focus{outline:none;border-color:#2EC258;background:#fff;box-shadow:0 0 0 3px rgba(46,194,88,.12)}
      .t-read{flex:1;font-size:11px;color:#5E6E63;padding:3px 2px}
      .tarea.inactiva .t-input{color:#8B9490;text-decoration:line-through}
      .sub-toggle{border:0;background:transparent;color:#2B6CB0;font:inherit;font-size:8.5px;font-weight:800;cursor:pointer;padding:2px;white-space:nowrap}
      .switch{width:30px;height:18px;border-radius:99px;border:0;background:#D9E7DE;position:relative;cursor:pointer;padding:0;flex:0 0 auto}
      .switch:after{content:"";position:absolute;left:3px;top:3px;width:12px;height:12px;border-radius:50%;background:#fff;transition:.15s}.switch.on{background:#1E9A45}.switch.on:after{left:15px}
      .mini-del{border:1px solid #F0C9C9;background:#fff;color:#B3261E;border-radius:5px;padding:3px 5px;font:inherit;font-size:8px;font-weight:700;cursor:pointer;flex:0 0 auto}
      .mini-add{border:1px dashed #9FD8AE;background:#F7FDF9;color:#1E9A45;border-radius:6px;padding:4px 6px;font:inherit;font-size:8.5px;font-weight:800;cursor:pointer}
      .subpanel{margin:0 0 4px 18px;border-left:2px solid #D6EDDD;padding:0 0 3px 7px}
      .sub-lista{display:flex;flex-direction:column;gap:1px}
      .sub-fila{display:flex;align-items:center;gap:4px;min-height:27px}.sub-bullet{color:#A8B7AE;font-size:9px}
      .sub-input{border:1px solid transparent;background:transparent;border-radius:4px;padding:2px 4px;font:inherit;font-size:10px;color:#5E6E63;flex:1;min-width:80px}
      .sub-input:focus{outline:none;border-color:#2EC258;background:#fff}
      .sub-x{border:1px solid #F0C9C9;background:#fff;color:#B3261E;border-radius:4px;width:18px;height:18px;font:inherit;font-size:11px;cursor:pointer;padding:0}
      .bloques .vacio{padding:18px;text-align:center;color:#5E6E63;font-size:11px}
      .act-foot{position:sticky;bottom:0;background:#fff;border-top:1px solid #D6EDDD;padding:8px 16px;display:flex;justify-content:space-between;align-items:center;gap:8px;z-index:3}
      .act-foot .pista{font-size:9px;color:#5E6E63}.act-foot .acc{display:flex;gap:5px}
      .act-save{border:0;border-radius:8px;background:#1E9A45;color:#fff;padding:8px 11px;font:inherit;font-size:10.5px;font-weight:800;cursor:pointer;min-height:38px}
      .act-btn{border:1px solid #D6EDDD;background:#fff;color:#13251A;border-radius:8px;padding:8px 10px;font:inherit;font-size:10px;font-weight:800;cursor:pointer;min-height:38px}
      .act-btn.primary{background:#1E9A45;border-color:#1E9A45;color:#fff}
      .act-btn.link{border:0;background:transparent;color:#2B6CB0;padding:4px}
      @media(max-width:860px){.act-app{grid-template-columns:1fr;min-height:0}.act-rail{border-right:0;border-bottom:1px solid #D6EDDD;max-height:265px;overflow:auto}.bloques{padding:8px 10px 70px}.detalle{padding:10px 11px}.act-foot{padding:7px 10px}.act-foot .pista{display:none}}
    </style>
    <div class="act-app">
      <aside class="act-rail">
        <h3>Perfiles</h3><p class="sub">Elige a quién quieres gestionar</p>
        <label class="act-buscar">⌕ <input id="act-q" value="${esc(qPerfil)}" placeholder="Buscar perfil…"></label>
        ${grupos.map(g=>{
          const ps=g.ps.filter(x=>!qPerfil || x.nombre.toLowerCase().includes(qPerfil.toLowerCase()));
          if(!ps.length) return "";
          return `<div class="act-grupo"><span>${g.t}</span><span>${ps.length}</span></div>` + ps.map(x=>{
            const gen=x.generico;
            return `<button class="pick ${gen?"gen":""} ${x.id===perfilSel?"on":""}" type="button" data-pick="${x.id}">
              <span class="ini">${gen?(x.tipo==="tienda"?"T":x.tipo==="asador"?"A":"C"):(x.id==="jefa"?"J":(x.tipo==="coordinacion"?"C":"")+x.nombre.replace(/\D/g,""))}</span>
              <span class="txt"><b>${esc(x.nombre)}</b><small>${gen?(x.tipo==="tienda"?"Aplica a 3 tiendas":x.tipo==="asador"?"Puesto de fin de semana":"Aplica a 2 coordinadoras"):(x.id==="jefa"?"Solo Jefa":"Hereda de "+esc(genericoDe(x.tipo)?.nombre||""))}</small></span>
              <span class="num">${nBloquesPerfil(x)}</span>
            </button>`;
          }).join("");
        }).join("")}
      </aside>
      <main class="act-main">
        <div class="detalle">
          <div class="miga">Perfiles / <b>${esc(p.nombre)}</b></div>
          <div class="det-head"><div><h2>${esc(p.nombre)}</h2>${p.generico?`<span class="det-tag">${p.tipo==="tienda"?"Aplica a 3 tiendas":p.tipo==="asador"?"Puesto de fin de semana":"Aplica a 2 coordinadoras"}</span>`:p.id==="jefa"?`<span class="det-tag">Solo Jefa</span>`:`<span class="det-tag">Hereda de ${esc(base.nombre)}</span>`}</div>
            <div class="det-acciones">
              ${(p.generico&&p.tipo!=="gerencia"&&p.tipo!=="asador")||p.id==="jefa"?`<button class="act-btn" type="button" data-act-add-bloque="${p.id}">+ Bloque</button>`:""}
              ${p.id==="jefa"&&Object.keys(ACT.gerencia.ocultos||{}).filter(k=>ACT.gerencia.ocultos[k]).length?`<button class="act-btn" type="button" data-restaurar-bloques>Restaurar bloques (${Object.keys(ACT.gerencia.ocultos||{}).filter(k=>ACT.gerencia.ocultos[k]).length})</button>`:""}
              ${p.tipo!=="asador"?`<button class="act-btn" type="button" data-estado-perfil>Estado de este perfil</button>
              <button class="act-btn primary" type="button" data-act-ver-estado>Ver estado</button>`:""}
            </div>
          </div>
          <div class="tabs">${tabs.map(t=>`<button class="tab ${t===fTab?"on":""}" type="button" data-tab="${esc(t)}">${esc(t)} <span style="opacity:.65">${bloquesDe(base).filter(b=>b.momento===t).length}</span></button>`).join("")}</div>
        </div>
        ${!editable?`<div class="aviso-heredado"><span>Este perfil hereda de <b>${esc(base.nombre)}</b>. Los cambios se hacen en el genérico y afectan a todos los del mismo tipo.</span><button class="act-btn link" type="button" data-editar-generico="${base.id}">Editar ${esc(base.nombre)} →</button></div>`:""}
        <div class="bloques">
          ${bloques.length?bloques.map((b,bi)=>{
            const abierto=bloquesAbiertos.has(b.id);
            const pr=progresoBloque(b);
            const grupo=(b.grupo && b.grupo !== (bloques[bi-1]?.grupo || ""))?`<div class="grupo-bloques ${b.grupoTipo||""}">${esc(b.grupo)}</div>`:"";
            return grupo + `<div class="bloque ${abierto?"abierto":""}">
              <div class="bcab" data-block="${esc(b.id)}">
                <button class="toggle ${abierto?"open":""}" type="button" data-toggle-b="${esc(b.id)}" aria-expanded="${abierto}">${abierto?"−":"+"}</button>
                <div class="bhead">
                  ${editable?`<input class="bname-input" data-act-bnom data-b="${esc(b.id)}" value="${esc(b.nombre)}" aria-label="Nombre del bloque">`:`<span class="bname-ro">${esc(b.nombre)}</span>`}
                  <div class="bmeta"><span class="cuenta">${pr.hec} de ${pr.tot} hechas</span><span class="prog"><span style="width:${pr.pct}%"></span></span></div>
                </div>
                ${editable?`<span class="acciones-b"><button class="mini-add" type="button" data-act-add-t="${esc(b.id)}">+ Actividad</button>${b.cierre||b.quitar?`<button class="mini-del" type="button" data-act-del-b="${esc(b.id)}">Quitar bloque</button>`:""}</span>`:""}
              </div>
              ${abierto?`<div class="tareas">${b.arr.map((t,i)=>tareaHTML(b,i,t,editable)).join("")||`<div class="vacio">Sin actividades.</div>`}</div>`:""}
            </div>`;
          }).join(""):`<div class="vacio">No hay bloques en este momento.</div>`}
        </div>
        <div class="act-foot"><span class="pista">${editable?"Los cambios del genérico se aplican a todos los del mismo tipo.":"Vista heredada · solo lectura"}</span><div class="acc">${p.tipo!=="asador"?`<button class="act-btn" type="button" data-act-ver-estado>Ver estado</button>`:""}<button class="act-save" type="button" data-act-save>Guardar cambios</button></div></div>
      </main>
    </div>`;
    /* la barra de días: se puede mirar cualquier día, no solo el de hoy (D-413).
       El Asador tiene sábado y domingo en el mismo perfil, así que no la necesita. */
    if(p.tipo !== "asador"){
      html = `<div class="act-dias" style="display:flex;gap:5px;flex-wrap:wrap;justify-content:center;margin:6px 0 8px">` +
        DIAS.map(([k, n]) => `<button type="button" data-dia-act="${k}" style="font:800 12px/1 system-ui;padding:7px 10px;border-radius:999px;cursor:pointer;border:1px solid ${diaAct === k ? "#1E7A3C" : "#DDE3DF"};background:${diaAct === k ? "#1E7A3C" : "#fff"};color:${diaAct === k ? "#fff" : "#4B5A50"}">${n}</button>`).join("") +
        `</div>` + html;
    }
    const c=document.getElementById("cuerpo"); c.innerHTML=html;
    c.querySelectorAll("[data-dia-act]").forEach(x => x.addEventListener("click", ()=>{
      diaAct = x.dataset.diaAct; pintar();
    }));
    const sub=document.getElementById("sub"); if(sub)sub.textContent="Actividades · Jefa";
    // eventos
    c.querySelectorAll("[data-pick]").forEach(x=>x.addEventListener("click",()=>{perfilSel=x.dataset.pick;fTab=tabsDe(perfil(perfilSel))[0];pintaActividades();}));
    c.querySelectorAll("[data-tab]").forEach(x=>x.addEventListener("click",()=>{fTab=x.dataset.tab;bloquesAbiertos.clear();pintaActividades();}));
    c.querySelectorAll("[data-toggle-b]").forEach(x=>x.addEventListener("click",e=>{e.stopPropagation();const k=x.dataset.toggleB;if(bloquesAbiertos.has(k))bloquesAbiertos.delete(k);else bloquesAbiertos.add(k);pintaActividades();}));
    c.querySelectorAll("[data-block]").forEach(x=>x.addEventListener("click",e=>{if(e.target.closest("button,input,select"))return;const k=x.dataset.block;if(bloquesAbiertos.has(k))bloquesAbiertos.delete(k);else bloquesAbiertos.add(k);pintaActividades();}));
    c.querySelectorAll("[data-act-bnom]").forEach(inp=>inp.addEventListener("input",()=>{const b=bloquesDe(perfil(perfilAbierto)).find(y=>y.id===inp.dataset.b);if(b&&b.setNombre)b.setNombre(inp.value);}));
    c.querySelectorAll("[data-act-add-t]").forEach(x=>x.addEventListener("click",()=>{const b=bloquesDe(perfil(perfilAbierto)).find(y=>y.id===x.dataset.actAddT);if(b){b.arr.push({t:"Nueva actividad",n:"",partes:[]});bloquesAbiertos.add(b.id);pintaActividades();}}));
    c.querySelectorAll("[data-act-add-bloque]").forEach(x=>x.addEventListener("click",()=>{addBloque(x.dataset.actAddBloque);pintaActividades();}));
    c.querySelectorAll("[data-act-del-b]").forEach(x=>x.addEventListener("click",()=>{delBloque(x.dataset.actDelB);}));
    c.querySelectorAll("[data-restaurar-bloques]").forEach(x=>x.addEventListener("click",()=>{ACT.gerencia.ocultos={};pintaActividades();}));
    c.querySelectorAll("[data-act-toggle-sub]").forEach(x=>x.addEventListener("click",()=>{const k=x.dataset.key;if(tareasAbiertas.has(k))tareasAbiertas.delete(k);else tareasAbiertas.add(k);pintaActividades();}));
    const bDe=el=>bloquesDe(perfil(perfilAbierto)).find(y=>y.id===el.dataset.b);
    c.querySelectorAll("[data-act-del-t]").forEach(x=>x.addEventListener("click",()=>{const b=bDe(x),i=Number(x.dataset.i);if(b&&confirm("¿Quitar la actividad?")){b.arr.splice(i,1);pintaActividades();}}));
    c.querySelectorAll("[data-act-add-sub]").forEach(x=>x.addEventListener("click",()=>{const b=bDe(x),i=Number(x.dataset.i),t=b&&b.arr[i];if(t){t.partes=Array.isArray(t.partes)?t.partes:[];t.partes.push("Nueva subtarea");tareasAbiertas.add(b.id+"|"+i);pintaActividades();}}));
    c.querySelectorAll("[data-act-del-sub]").forEach(x=>x.addEventListener("click",()=>{const b=bDe(x),i=Number(x.dataset.i),j=Number(x.dataset.j),t=b&&b.arr[i];if(t&&Array.isArray(t.partes)&&confirm("¿Quitar la subtarea?")){t.partes.splice(j,1);pintaActividades();}}));
    c.querySelectorAll("[data-act-t]").forEach(inp=>inp.addEventListener("input",()=>{const b=bDe(inp),i=Number(inp.dataset.i);if(b&&b.arr[i])b.arr[i].t=inp.value;}));
    c.querySelectorAll("[data-act-n]").forEach(inp=>inp.addEventListener("input",()=>{const b=bDe(inp),i=Number(inp.dataset.i);if(b&&b.arr[i])b.arr[i].n=inp.value;}));
    c.querySelectorAll("[data-act-sub]").forEach(inp=>inp.addEventListener("input",()=>{const b=bDe(inp),i=Number(inp.dataset.i),j=Number(inp.dataset.j),t=b&&b.arr[i];if(t&&Array.isArray(t.partes))t.partes[j]=inp.value;}));
    c.querySelectorAll("[data-act-switch]").forEach(x=>x.addEventListener("click",()=>{const b=bDe(x),i=Number(x.dataset.i),t=b&&b.arr[i];if(t){t.activa=!t.activa;pintaActividades();}}));
    c.querySelectorAll("[data-act-save]").forEach(x=>x.addEventListener("click",guardar));
    c.querySelectorAll("[data-act-ver-estado]").forEach(x=>x.addEventListener("click",()=>{modoEstado=true;pintaActividades();}));
    c.querySelectorAll("[data-estado-perfil]").forEach(x=>x.addEventListener("click",()=>{fPerfil=p.nombre;modoEstado=true;pintaActividades();}));
    c.querySelectorAll("[data-editar-generico]").forEach(x=>x.addEventListener("click",()=>{perfilSel=x.dataset.editarGenerico;fTab=tabsDe(perfil(perfilSel))[0];pintaActividades();}));
    c.querySelector("#act-q").addEventListener("input",e=>{qPerfil=e.target.value;pintaActividades();setTimeout(()=>{const i=document.getElementById("act-q");if(i){i.focus();i.setSelectionRange(i.value.length,i.value.length)}},0);});
  }

  function addBloque(id){
    const p=perfil(id); if(!p) return;
    if(p.tipo==="asador") return;
    if(p.id==="jefa"){
      ACT.gerencia.extra=Array.isArray(ACT.gerencia.extra)?ACT.gerencia.extra:[];
      ACT.gerencia.extra.push({nombre:"Bloque nuevo",momento:"Día",tareas:[{t:"Nueva actividad",n:"",partes:[]}]});
      fTab="Día"; bloquesAbiertos.add("gx:"+(ACT.gerencia.extra.length-1));
      return;
    }
    if(p.tipo==="gerencia") return;
    const D=p.tipo==="tienda"?ACT.tienda:ACT.coordinacion;
    D.cierre=D.cierre||[]; D.cierre.push({sec:"NUEVO BLOQUE · cierre",tareas:[]});
    fTab="Cierre"; bloquesAbiertos.add("cierre:"+(D.cierre.length-1));
  }
  function delBloque(key){
    const p=perfil(perfilAbierto);
    if(p.tipo==="asador") return;
    const b=bloquesDe(p).find(x=>x.id===key); if(!b) return;
    if(!confirm("¿Quitar el bloque «"+b.nombre+"»?")) return;
    if(b.extra!==undefined){
      ACT.gerencia.extra.splice(b.extra,1);
    } else if(p.id==="jefa"){
      ACT.gerencia.ocultos=ACT.gerencia.ocultos||{}; ACT.gerencia.ocultos[b.key]=true;
    } else if(b.cierre){
      const D=p.tipo==="tienda"?ACT.tienda:ACT.coordinacion; D.cierre.splice(b.idx,1);
    } else return;
    pintaActividades();
  }

  async function guardar(){
    try{
      const r=await fetch("/api/actividades",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(ACT)});
      if(!r.ok) throw new Error("HTTP "+r.status);
      const d=await r.json(); if(!d.ok) throw new Error(d.error||"no se pudo guardar");
      ACT=d.actividades||ACT; aplicar();
      if(typeof ponerSync==="function")ponerSync("ok","Actividades guardadas"); else alert("Actividades guardadas");
      pintaActividades();
    }catch(e){ if(typeof ponerSync==="function")ponerSync("error","No se pudieron guardar"); else alert("No se pudo guardar"); }
  }

  function estadoTarea(t, pre, i){
    if(t.activa === false) return "Inactiva";
    const parts = Array.isArray(t.partes) ? t.partes : [];
    const key = pre + i;
    if(parts.length){
      const hechas = parts.filter((_,j)=>hechaEn(fechaEstado, key + "." + j)).length;
      return hechas === parts.length ? "Hecha" : (hechas > 0 ? "Parcial" : "Pendiente");
    }
    return hechaEn(fechaEstado, key) ? "Hecha" : "Pendiente";
  }
  function estadoParte(t, pre, i, j){
    if(t.activa === false) return "Inactiva";
    return hechaEn(fechaEstado, pre + i + "." + j) ? "Hecha" : "Pendiente";
  }
  function filasEstado(){
    asegurar();
    const rows=[];
    const perfilesBase = [
      {nombre:"Tienda general", base:perfil("g-tienda")},
      {nombre:"Coordinadoras general", base:perfil("g-coord")},
      {nombre:"Jefa", base:perfil("jefa")}
    ];
    perfilesBase.forEach(({nombre,base})=>{
      if(!base) return;
      bloquesDe(base).forEach(b=>{
        (b.arr||[]).forEach((t,i)=>{
          if(t.aviso) return;
          const est=estadoTarea(t,b.pre,i);
          rows.push({perfil:nombre, bloque:b.nombre, actividad:t.t, subtarea:"—", estado:est, tipo:"tarea"});
          (Array.isArray(t.partes)?t.partes:[]).forEach((sub,j)=>{
            rows.push({perfil:nombre, bloque:b.nombre, actividad:t.t, subtarea:sub, estado:estadoParte(t,b.pre,i,j), tipo:"subtarea"});
          });
        });
      });
    });
    /* Los perfiles específicos no tienen actividades propias en la app.
       Si en el futuro las tuvieran, se añadirían aquí SOLO esas actividades,
       nunca las heredadas del general. */
    return rows;
  }

  function pintaEstado(focusSearch){
    asegurar();
    if(!fechaEstado) fechaEstado = (typeof fechaSel !== "undefined" && fechaSel) ? fechaSel : ((typeof DIA !== "undefined" && DIA) ? DIA : new Date().toLocaleDateString("en-CA"));
    const todas=filasEstado();
    const perfiles=[...new Set(todas.map(x=>x.perfil))];
    if(fPerfil!=="Todos" && !perfiles.includes(fPerfil)) fPerfil="Todos";
    const bloques=[...new Set(todas.map(x=>x.bloque))];
    const filtradas=todas.filter(x=>{
      if(fPerfil!=="Todos" && x.perfil!==fPerfil) return false;
      if(fBloque!=="Todos" && x.bloque!==fBloque) return false;
      if(fEstado!=="Todos" && x.estado!==fEstado) return false;
      if(fTexto){
        const q=fTexto.toLowerCase();
        if(!((x.perfil+" "+x.bloque+" "+x.actividad+" "+x.subtarea+" "+x.estado).toLowerCase().includes(q))) return false;
      }
      return true;
    });
    const tareas=todas.filter(x=>x.tipo==="tarea");
    const cuenta=(e)=>tareas.filter(x=>x.estado===e).length;
    const c = document.getElementById("cuerpo");
    let html=`<style>
      .est-wrap{max-width:1150px;margin:0 auto;color:#13251A;font:14px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}
      .est-cab{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:flex-start;margin-bottom:8px}
      .est-cab h2{margin:0;font-size:21px;color:#1E9A45;letter-spacing:-.03em}
      .est-cab p{margin:3px 0 0;font-size:11px;color:#5E6E63}
      .est-filtros{display:flex;gap:6px;flex-wrap:wrap;align-items:center;background:#F7FDF9;border:1px solid #D6EDDD;border-radius:9px;padding:8px;margin:8px 0}
      .est-filtros label{font-size:8.5px;font-weight:850;letter-spacing:.08em;text-transform:uppercase;color:#5E6E63}
      .est-filtros select,.est-filtros input{border:1px solid #D6EDDD;border-radius:7px;padding:6px 7px;font:inherit;font-size:11px;background:#fff;color:#13251A}
      .est-filtros input[type=text]{width:170px}
      .est-kpis{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}
      .est-kpi{border:1px solid #D6EDDD;background:#fff;border-radius:7px;padding:5px 8px;font-size:10px;color:#5E6E63}
      .est-kpi b{color:#13251A;font-size:12px}
      .est-tabla{width:100%;border-collapse:collapse;background:#fff;border:1px solid #D6EDDD;border-radius:10px;overflow:hidden;font-size:11px}
      .est-tabla th{position:sticky;top:0;background:#F0F8F3;text-align:left;font-size:8px;text-transform:uppercase;letter-spacing:.08em;color:#5E6E63;padding:7px 8px;border-bottom:1px solid #D6EDDD;z-index:1}
      .est-tabla td{padding:5px 8px;border-bottom:1px solid #F0F6F2;vertical-align:top}
      .est-tabla tr:nth-child(even) td{background:#FCFEFD}
      .est-tabla tr.sub td{color:#5E6E63;background:#FBFDFE}
      .est-tabla td.perfil{font-weight:750}
      .est-tabla td.bloque{color:#1E9A45;font-weight:650}
      .est-badge{display:inline-block;border-radius:99px;padding:2px 6px;font-size:8.5px;font-weight:850}
      .est-badge.ok{background:#E7F7ED;color:#1E7A3B;border:1px solid #BEE3CB}
      .est-badge.parcial{background:#FFF7E6;color:#8A4B00;border:1px solid #F3D39B}
      .est-badge.pend{background:#FFF0F0;color:#9B1C1C;border:1px solid #F3C7C7}
      .est-badge.off{background:#F3F4F4;color:#6B7280;border:1px solid #D9DEDC}
      .est-vacio{padding:22px;text-align:center;color:#5E6E63;font-size:12px}
      .est-nota{font-size:9.5px;color:#5E6E63;margin:8px 0}
      .act-save{border:0;border-radius:8px;background:#1E9A45;color:#fff;padding:8px 11px;font:inherit;font-size:10.5px;font-weight:800;cursor:pointer;min-height:38px}
      .mini-add{border:1px dashed #9FD8AE;background:#F7FDF9;color:#1E9A45;border-radius:6px;padding:5px 7px;font:inherit;font-size:9px;font-weight:800;cursor:pointer}
      @media(max-width:700px){.est-tabla th:nth-child(1),.est-tabla td:nth-child(1){display:none}.est-filtros input[type=text]{width:100%}}
      @media print{
        @page{size:A4 landscape;margin:9mm}
        body{background:#fff}
        body *{visibility:hidden}
        #cuerpo,#cuerpo *{visibility:visible}
        #cuerpo{position:absolute;left:0;top:0;width:100%;margin:0;padding:0}
        .est-wrap{max-width:none;width:100%;margin:0}
        .est-cab{margin:0 0 7px;border-bottom:2px solid #1E9A45;padding-bottom:5px}
        .est-cab p{font-size:8pt}
        .est-filtros,.est-kpis,.est-nota,[data-est-volver],[data-est-imprimir]{display:none!important}
        .est-tabla{font-size:8pt;border:1px solid #999}
        .est-tabla th{position:static;background:#EAF8EF!important;-webkit-print-color-adjust:exact;print-color-adjust:exact;font-size:7pt}
        .est-tabla td{padding:3px 4px;border:1px solid #bbb}
        .est-tabla thead{display:table-header-group}
        .est-tabla tr{break-inside:avoid}
        .est-badge{-webkit-print-color-adjust:exact;print-color-adjust:exact}
      }
    </style><div class="est-wrap">
      <div class="est-cab"><div><h2>Estado de las tareas</h2><p>Tabla de solo lectura · tareas y subtareas por perfil, bloque y estado · ${esc(fechaEstado)}</p></div>
      <div style="display:flex;gap:5px;flex-wrap:wrap"><button class="act-save" type="button" data-est-imprimir>Imprimir / guardar PDF</button><button class="act-btn" type="button" data-est-volver>Volver a editar</button></div></div>
      <div class="est-filtros">
        <label for="est-perfil">Perfil</label><select id="est-perfil"><option>Todos</option>${perfiles.map(x=>`<option ${fPerfil===x?"selected":""}>${esc(x)}</option>`).join("")}</select>
        <label for="est-bloque">Bloque</label><select id="est-bloque"><option>Todos</option>${bloques.map(x=>`<option ${fBloque===x?"selected":""}>${esc(x)}</option>`).join("")}</select>
        <label for="est-estado">Estado</label><select id="est-estado"><option>Todos</option>${["Hecha","Parcial","Pendiente","Inactiva"].map(x=>`<option ${fEstado===x?"selected":""}>${x}</option>`).join("")}</select>
        <label for="est-texto">Buscar</label><input type="text" id="est-texto" value="${esc(fTexto)}" placeholder="perfil, tarea, subtarea…">
        <label for="est-fecha">Fecha</label><input type="date" id="est-fecha" value="${esc(fechaEstado)}">
        <button class="mini-add" type="button" data-est-limpiar>Limpiar</button>
      </div>
      <div class="est-kpis"><span class="est-kpi">Tareas <b>${tareas.length}</b></span><span class="est-kpi">Hechas <b>${cuenta("Hecha")}</b></span><span class="est-kpi">Parciales <b>${cuenta("Parcial")}</b></span><span class="est-kpi">Pendientes <b>${cuenta("Pendiente")}</b></span><span class="est-kpi">Inactivas <b>${cuenta("Inactiva")}</b></span><span class="est-kpi">Filas visibles <b>${filtradas.length}</b></span></div>
      <table class="est-tabla"><thead><tr><th>Perfil</th><th>Bloque</th><th>Actividad</th><th>Subtarea</th><th>Estado</th></tr></thead><tbody>
      ${filtradas.length?filtradas.map(x=>`<tr class="${x.tipo==="subtarea"?"sub":""}"><td class="perfil">${esc(x.perfil)}</td><td class="bloque">${esc(x.bloque)}</td><td>${esc(x.actividad)}</td><td>${esc(x.subtarea)}</td><td><span class="est-badge ${x.estado==="Hecha"?"ok":x.estado==="Parcial"?"parcial":x.estado==="Inactiva"?"off":"pend"}">${x.estado}</span></td></tr>`).join(""):`<tr><td colspan="5" class="est-vacio">No hay filas con esos filtros.</td></tr>`}
      </tbody></table>
      <div class="est-nota">Tienda 1/2/3 y Coordinación 1/2 no tienen actividades propias en la app: por eso solo aparece la general, sin repetir tareas. Si alguna tuviera actividades propias, saldrían aquí solo esas. El estado se lee de las marcas de la fecha elegida.</div>
    </div>`;
    c.innerHTML=html;
    const s=document.getElementById("sub"); if(s)s.textContent="Estado de tareas · Jefa";
    document.querySelector('[data-est-volver]').addEventListener("click",()=>{modoEstado=false;pintaActividades();});
    document.querySelector('[data-est-imprimir]').addEventListener("click",()=>window.print());
    document.getElementById("est-perfil").addEventListener("change",e=>{fPerfil=e.target.value;pintaEstado();});
    document.getElementById("est-bloque").addEventListener("change",e=>{fBloque=e.target.value;pintaEstado();});
    document.getElementById("est-estado").addEventListener("change",e=>{fEstado=e.target.value;pintaEstado();});
    document.getElementById("est-fecha").addEventListener("change",e=>{fechaEstado=e.target.value;pintaEstado();});
    document.getElementById("est-texto").addEventListener("input",e=>{fTexto=e.target.value;pintaEstado(true);});
    document.querySelector("[data-est-limpiar]").addEventListener("click",()=>{fPerfil="Todos";fBloque="Todos";fEstado="Todos";fTexto="";pintaEstado();});
    if(focusSearch){const i=document.getElementById("est-texto");if(i){i.focus();i.setSelectionRange(i.value.length,i.value.length);}}
  }

  let fechaInforme="";
  function fechaAyer(){
    const base=(typeof DIA!=="undefined"&&DIA)?DIA:new Date().toLocaleDateString("en-CA");
    const d=new Date(base+"T12:00:00"); d.setDate(d.getDate()-1);
    return d.toISOString().slice(0,10);
  }
  function equipoInforme(fecha){
    const salida={tienda:[],coordinacion:[]};
    try{
      const G=(typeof GENTE!=="undefined")?GENTE:[];
      G.forEach(g=>{
        if(g.puesto!=="tienda" && g.puesto!=="coordinacion") return;
        const t=turnoDe(g.puesto,g.numero,fecha);
        if(!t || !t.trabaja) return;
        if(typeof ausenciaDe==="function" && ausenciaDe(g.puesto,g.numero,fecha)) return;
        const key=(g.puesto==="tienda"?"op":"co")+g.numero;
        const ini=(typeof INICIALES!=="undefined" && INICIALES[key] && INICIALES[key].ini) || g.nombre;
        salida[g.puesto].push({ini,label:g.nombre,horas:t.horas});
      });
    }catch(e){}
    return salida;
  }

  function filasInforme(fecha){
    asegurar();
    const D=DATOS;
    const wd=(()=>{const d=new Date(fecha+"T12:00:00");return ["DOM","LUN","MAR","MIE","JUE","VIE","SAB"][d.getDay()]})();
    const fest=(typeof esFestivo==="function" && esFestivo(fecha)) || ((D.gerencia.festivos||[]).includes(fecha));
    const noLab=(wd==="DOM" || fest);
    const diaTareas=noLab?"DOM":wd;
    const nd={LUN:"lunes",MAR:"martes",MIE:"miércoles",JUE:"jueves",VIE:"viernes",SAB:"sábado",DOM:"domingo"};
    const nombre=(DD,key,def)=>(DD.nombres && DD.nombres[key]) || def;
    const nombreDia=(DD,def)=>((DD.nombres && DD.nombres.porDia && DD.nombres.porDia[wd]) || def);
    const rows=[];
    const add=(perfil,bloque,tareas,pre)=>{
      (tareas||[]).forEach((t,i)=>{
        if(!t || t.aviso || t.activa===false) return;
        const partes = Array.isArray(t.partes) ? t.partes : [];
        rows.push({perfil,bloque,actividad:t.t,subtarea:"—",estado:estadoTarea(t,pre,i),
                   tipo:"tarea",hoja:partes.length===0});
        partes.forEach((sub,j)=>{
          rows.push({perfil,bloque,actividad:t.t,subtarea:sub,estado:estadoParte(t,pre,i,j),
                     tipo:"subtarea",hoja:true});
        });
      });
    };
    /* Tienda: rutina + el día que corresponde + cierre */
    ["manana","tarde"].forEach(tab=>{
      const M=D.tienda[tab], et=tab==="manana"?"Mañana":"Tarde";
      add("Tienda general",nombre(M,"rutina","Rutina de la "+et.toLowerCase()),M.rutina,tab[0]+"r");
      add("Tienda general",nombreDia(M,"Tareas del día · "+nd[diaTareas]),(M.porDia||{})[diaTareas],tab[0]+"d");
      add("Tienda general",nombre(M,"antes","Antes de irse"),M.antes,tab[0]+"a");
    });
    (D.tienda.cierre||[]).forEach((s,i)=>add("Tienda general",s.sec||"Cierre",s.tareas,i+"_"));
    /* Coordinación: A de lunes a sábado, B domingos/festivos */
    const pat=noLab?"B":"A";
    const AP=D.coordinacion.apertura[pat] || {};
    (AP.bloques||[]).forEach((b,i)=>{
      const nom=limpiarSec(b.sec)||("Apertura "+pat+" · bloque "+(i+1));
      add("Coordinadoras general","Apertura · "+AP.nombre+" · "+nom,b.tareas,pat+i+"_");
    });
    const DC=D.coordinacion.dia || {};
    add("Coordinadoras general",nombre(DC,"rutina","Rutina · todos los días"),DC.rutina,"dr");
    add("Coordinadoras general",nombreDia(DC,"Lo de hoy · "+nd[diaTareas]),(DC.porDia||{})[diaTareas],"dd");
    (D.coordinacion.cierre||[]).forEach((s,i)=>add("Coordinadoras general",s.sec||"Cierre",s.tareas,"c"+i+"_"));
    /* Jefa: solo los bloques del día; en domingo/festivo no hay parte de Jefa */
    if(!noLab){
      const G=D.gerencia, GN=G.nombres||{};
      add("Jefa",GN.entrada||"Lo primero",G.entrada,"ge");
      add("Jefa",GN.hoy||"Lo de cada día",G.hoy,"gh");
      if(wd==="LUN") add("Jefa",GN.lunes||"Los lunes · pedidos",G.lunes,"gl");
      if(wd==="MAR") add("Jefa",GN.martes||"Los martes",G.martes,"gm");
      if(wd==="MIE") add("Jefa",GN.miercoles||"Los miércoles",G.miercoles,"gmi");
      if(wd==="LUN" || wd==="VIE") add("Jefa",GN.frutas||"Frutas Tito",G.frutas,"gf");
    }
    return {rows,wd,fest,noLab,nd};
  }

  function etiquetaDiaCorta(fecha){
    const d=new Date(fecha+"T12:00:00");
    const wd=["Dom","Lun","Mar","Mié","Jue","Vie","Sáb"][d.getDay()];
    return wd+" "+d.getDate();
  }
  function complianceDias(tipo){
    const base=(typeof DIA!=="undefined"&&DIA)?DIA:new Date().toLocaleDateString("en-CA");
    const perfil=tipo==="coordinacion"?"Coordinadoras general":"Tienda general";
    const prev=fechaEstado;
    const dias=[];
    for(let i=5;i>=1;i--){
      const f=sumarDias(base,-i);
      fechaEstado=f;
      const info=filasInforme(f);
      const ts=info.rows.filter(x=>x.hoja && x.perfil===perfil);
      const hechas=ts.filter(x=>x.estado==="Hecha").length;
      const total=ts.length;
      dias.push({fecha:f,label:etiquetaDiaCorta(f),pct:total?Math.round(hechas*100/total):0,hechas,total,fest:(typeof esFestivo==="function"&&esFestivo(f))});
    }
    fechaEstado=prev;
    const promedio=dias.length?Math.round(dias.reduce((a,x)=>a+x.pct,0)/dias.length):0;
    return {tipo,nombre:tipo==="coordinacion"?"Coordinación":"Tienda",dias,promedio};
  }
  window.cumplimientoCinco=complianceDias;
  function compliancePerfilDias(perfil, dias=5){
    const base=(typeof DIA!=="undefined"&&DIA)?DIA:new Date().toLocaleDateString("en-CA");
    const prev=fechaEstado;
    const salida=[];
    for(let i=dias-1;i>=0;i--){
      const f=sumarDias(base,-i);
      fechaEstado=f;
      let ts=[];
      try{
        const info=filasInforme(f);
        ts=info.rows.filter(x=>x.hoja && x.perfil===perfil);
      }catch(e){}
      const hechas=ts.filter(x=>x.estado==="Hecha").length;
      const total=ts.length;
      salida.push({fecha:f,label:etiquetaDiaCorta(f),pct:total?Math.round(hechas*100/total):0,hechas,total});
    }
    fechaEstado=prev;
    return salida;
  }
  window.cumplimientoPerfilDias=compliancePerfilDias;
  function abrirCumplimiento(tipo){
    tipo=tipo==="coordinacion"?"coordinacion":"tienda";
    const d=complianceDias(tipo);
    const lila=tipo==="coordinacion";
    const desde=d.dias[0]?.fecha||"", hasta=d.dias[d.dias.length-1]?.fecha||"";
    const bars=d.dias.map(x=>`<div class="cum-col"><span class="cum-val">${x.pct}%</span><div class="cum-fill ${x.fest?"fest":""}" style="height:${Math.max(0,x.pct)}%"></div></div>`).join("");
    const days=d.dias.map(x=>`<span><b>${x.pct}%</b><em>${x.hechas}/${x.total}</em><small>${esc(x.label)}${x.fest?" · festivo":""}</small></span>`).join("");
    document.querySelectorAll("#cumple-modal").forEach(e=>e.remove());
    document.body.insertAdjacentHTML("beforeend",`<style>
      #cumple-modal{position:fixed;inset:0;z-index:99999;background:rgba(19,37,26,.5);display:flex;align-items:flex-end;padding:10px}
      #cumple-modal .cum-sheet{width:100%;background:#fff;border-radius:20px 20px 13px 13px;padding:15px 13px 15px;color:#13251A;font:13px/1.35 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;box-shadow:0 20px 50px rgba(0,0,0,.3)}
      #cumple-modal .cum-head{display:flex;justify-content:space-between;align-items:flex-start;gap:8px}
      #cumple-modal .cum-eye{font-size:7px;letter-spacing:.12em;text-transform:uppercase;color:#1E9A45;font-weight:900}
      #cumple-modal.lila .cum-eye{color:#7B4FA5}
      #cumple-modal h2{font-size:19px;letter-spacing:-.04em;margin:2px 0 0}
      #cumple-modal .cum-close{border:1px solid #D6EDDD;background:#F7FDF9;border-radius:50%;width:28px;height:28px;font-size:16px;line-height:1;color:#5E6E63;cursor:pointer}
      #cumple-modal .cum-avg{display:flex;align-items:baseline;gap:7px;margin:8px 0 4px}
      #cumple-modal .cum-avg b{font-size:32px;line-height:1;letter-spacing:-.05em;color:#1E9A45}
      #cumple-modal.lila .cum-avg b{color:#7B4FA5}
      #cumple-modal .cum-avg span{font-size:9px;color:#5E6E63;font-weight:650}
      #cumple-modal .cum-chart{height:145px;display:grid;grid-template-columns:repeat(5,1fr);gap:9px;align-items:end;border-bottom:1px solid #D6EDDD;padding:10px 3px 0;margin-top:8px;background:repeating-linear-gradient(to top,transparent 0 35px,#F1F8F3 35px 36px)}
      #cumple-modal .cum-col{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;min-width:0}
      #cumple-modal .cum-val{font-size:7.5px;font-weight:850;color:#395045;margin-bottom:2px}
      #cumple-modal .cum-fill{width:24px;max-width:80%;border-radius:5px 5px 0 0;background:#1E9A45}
      #cumple-modal.lila .cum-fill{background:#7B4FA5}
      #cumple-modal .cum-fill.fest{background:#A77BCA}
      #cumple-modal .cum-days{display:grid;grid-template-columns:repeat(5,1fr);gap:9px;margin:5px 3px 0;text-align:center}
      #cumple-modal .cum-days span{font-size:7px;font-weight:750;color:#5E6E63;line-height:1.15}
      #cumple-modal .cum-days b{display:block;font-size:9px;color:#1E9A45;font-weight:900}
      #cumple-modal.lila .cum-days b{color:#7B4FA5}
      #cumple-modal .cum-days em{display:block;font-style:normal;font-size:7px;color:#395045;font-weight:750;margin-top:1px}
      #cumple-modal .cum-days small{display:block;font-size:6px;color:#7B4FA5;font-weight:800}
      #cumple-modal .cum-note{font-size:8px;color:#5E6E63;margin-top:10px;border-top:1px solid #EEF6F1;padding-top:7px}
    </style><div id="cumple-modal" class="${lila?"lila":""}"><div class="cum-sheet"><div class="cum-head"><div><div class="cum-eye">${esc(d.nombre)} · últimos 5 días</div><h2>Cumplimiento</h2></div><button class="cum-close" type="button" aria-label="Cerrar">×</button></div><div class="cum-avg"><b>${d.promedio}%</b><span>media de cumplimiento</span></div><div class="cum-chart">${bars}</div><div class="cum-days">${days}</div><div class="cum-note">Del ${esc(desde)} al ${esc(hasta)} · tareas cerradas sobre las previstas. Ejemplo de cálculo con los últimos 5 días cerrados.</div></div></div>`);
    const modal=document.getElementById("cumple-modal");
    modal.addEventListener("click",e=>{if(e.target===modal)modal.remove();});
    modal.querySelector(".cum-close").addEventListener("click",()=>modal.remove());
  }
  window.abrirCumplimiento=abrirCumplimiento;

  function pintaInformeJefe(fecha){
    asegurar();
    const hoy=(typeof DIA!=="undefined"&&DIA)?DIA:new Date().toLocaleDateString("en-CA");
    fecha=fecha||fechaInforme||fechaAyer();
    fechaInforme=fecha; fechaEstado=fecha;
    const informe=filasInforme(fecha);
    const equipo=equipoInforme(fecha);
    const rows=informe.rows;
    const tareas=rows.filter(x=>x.tipo==="tarea");
    const subtareas=rows.filter(x=>x.tipo==="subtarea");
    const cuenta=(e)=>tareas.filter(x=>x.estado===e).length;
    const hechas=cuenta("Hecha"),parciales=cuenta("Parcial"),pendientes=cuenta("Pendiente"),inactivas=cuenta("Inactiva");
    const total=tareas.length, pct=total?Math.round(hechas*100/total):0;
    const nombres=["Tienda general","Coordinadoras general","Jefa"];
    const clases={"Tienda general":"t","Coordinadoras general":"c","Jefa":"j"};
    const perfiles=nombres.map(nombre=>{
      const ts=tareas.filter(x=>x.perfil===nombre);
      const hs=ts.filter(x=>x.estado==="Hecha").length;
      const bloques=[...new Set(ts.map(x=>x.bloque))].map(bl=>{
        const bs=ts.filter(x=>x.bloque===bl);
        return {nombre:bl,total:bs.length,hechas:bs.filter(x=>x.estado==="Hecha").length};
      });
      return {nombre,clase:clases[nombre],total:ts.length,hechas:hs,pct:ts.length?Math.round(hs*100/ts.length):0,bloques};
    }).filter(p=>p.total>0);
    const listaPend=tareas.filter(x=>x.estado==="Pendiente"||x.estado==="Parcial");
    const etiqueta=(f)=>{
      try{ return typeof bonito==="function"?bonito(f):f; }catch(e){ return f; }
    };
    const c=document.getElementById("cuerpo");
    c.innerHTML=`<style>
      .inf-wrap{max-width:1150px;margin:0 auto;color:#13251A;font:13px/1.4 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif}
      .inf-head{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;align-items:flex-start;border-bottom:2px solid #1E9A45;padding:0 0 10px;margin-bottom:10px}
      .inf-kicker{font-size:7px;letter-spacing:.14em;text-transform:uppercase;color:#1E9A45;font-weight:900}
      .inf-head h2{margin:2px 0 1px;font-size:25px;letter-spacing:-.04em;color:#13251A}
      .inf-date{font-size:13px;font-weight:750;color:#1E6B36;text-transform:capitalize}
      .inf-context{display:inline-block;font-size:8px;font-weight:850;letter-spacing:.04em;text-transform:uppercase;color:#6B3F91;background:#F7F1FC;border:1px solid #DCC8F0;border-radius:99px;padding:2px 7px;margin:4px 0 0}
      .inf-sub{font-size:10px;color:#5E6E63;margin:3px 0 0}
      .inf-actions{display:flex;gap:5px;flex-wrap:wrap;align-items:center;justify-content:flex-end}
      .inf-actions label{display:flex;align-items:center;gap:4px;font-size:8px;font-weight:850;letter-spacing:.06em;text-transform:uppercase;color:#5E6E63}
      .inf-actions input{font:inherit;font-size:10px;border:1px solid #D6EDDD;border-radius:7px;padding:6px;background:#fff;color:#13251A}
      .inf-btn{border:1px solid #D6EDDD;background:#fff;color:#13251A;border-radius:7px;padding:7px 9px;font:inherit;font-size:10px;font-weight:800;cursor:pointer;min-height:34px}
      .inf-btn.primary{background:#1E9A45;border-color:#1E9A45;color:#fff}
      .inf-kpis{display:grid;grid-template-columns:repeat(5,1fr);gap:6px;margin:0 0 10px}
      .inf-kpi{border:1px solid #D6EDDD;background:#fff;border-radius:8px;padding:6px 8px}
      .inf-kpi span{display:block;font-size:7px;text-transform:uppercase;letter-spacing:.08em;color:#5E6E63;font-weight:850}
      .inf-kpi b{display:block;font-size:17px;line-height:1.1;margin-top:2px;color:#13251A}
      .inf-kpi small{font-size:7.5px;color:#5E6E63}
      .inf-kpi.good b{color:#1E7A3B}.inf-kpi.warn b{color:#A05A00}.inf-kpi.bad b{color:#9B1C1C}
      .inf-team{border:1px solid #D6EDDD;background:#fff;border-radius:9px;padding:7px 9px;margin:0 0 10px}
      .inf-team-head{display:flex;justify-content:space-between;align-items:baseline;gap:8px;font-size:9px;font-weight:850;color:#1E6B36}
      .inf-team-head small{font-size:7.5px;font-weight:650;color:#5E6E63;text-transform:uppercase;letter-spacing:.05em}
      .inf-team-groups{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:5px}
      .inf-team-group{display:flex;gap:6px;align-items:flex-start;min-width:0}
      .inf-team-label{font-size:7.5px;font-weight:850;text-transform:uppercase;letter-spacing:.06em;color:#5E6E63;white-space:nowrap;padding-top:2px}
      .inf-team-names{display:flex;flex-wrap:wrap;gap:4px;min-width:0}
      .inf-who{display:flex;flex-direction:column;background:#F3FBF6;border:1px solid #D6EDDD;border-radius:6px;padding:3px 6px;min-width:0}
      .inf-who b{font-size:10px;color:#13251A;line-height:1.1}
      .inf-who small{font-size:7px;color:#5E6E63;line-height:1.2;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
      .inf-nobody{font-size:9px;color:#5E6E63;padding:4px 0}
      .inf-profiles{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:12px}
      .inf-profile{border:1px solid #D6EDDD;border-radius:10px;background:#fff;padding:8px 9px;min-width:0}
      .inf-profile.t{border-top:3px solid #1E9A45}.inf-profile.c{border-top:3px solid #7B4FA5}.inf-profile.j{border-top:3px solid #B45309}
      .inf-ph{display:flex;justify-content:space-between;gap:6px;align-items:baseline}
      .inf-ph h3{margin:0;font-size:11px;font-weight:850}
      .inf-ph b{font-size:11px;color:#1E6B36}
      .inf-track{height:6px;border-radius:9px;background:#EEF3EF;overflow:hidden;margin:5px 0 7px}
      .inf-track i{display:block;height:100%;background:#1E9A45;border-radius:9px}
      .inf-profile.c .inf-track i{background:#7B4FA5}.inf-profile.j .inf-track i{background:#B45309}
      .inf-block{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:5px;align-items:center;font-size:9px;padding:3px 0;border-bottom:1px solid #F0F6F2}
      .inf-block:last-child{border-bottom:0}
      .inf-block .bn{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:#395045}
      .inf-block .bc{font-size:8px;color:#5E6E63;white-space:nowrap}
      .inf-block .ib{grid-column:1/-1;height:3px;background:#EEF3EF;border-radius:9px;overflow:hidden;margin-top:-1px}
      .inf-block .ib i{display:block;height:100%;background:#8CCBA0;border-radius:9px}
      .inf-title{display:flex;align-items:baseline;gap:6px;margin:12px 0 5px}
      .inf-title h3{margin:0;font-size:14px;color:#1E6B36;letter-spacing:-.02em}
      .inf-title span{font-size:9px;color:#5E6E63}
      .inf-list{background:#fff;border:1px solid #D6EDDD;border-radius:9px;overflow:hidden}
      .inf-pending{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:6px;align-items:start;padding:6px 8px;border-bottom:1px solid #F0F6F2}
      .inf-pending:last-child{border-bottom:0}
      .inf-pending b{font-size:10px;display:block;font-weight:750}
      .inf-pending small{font-size:8px;color:#5E6E63;display:block;margin-top:1px}
      .inf-badge{display:inline-block;border-radius:99px;padding:2px 6px;font-size:7.5px;font-weight:850;white-space:nowrap}
      .inf-badge.p{background:#FFF0F0;color:#9B1C1C;border:1px solid #F3C7C7}
      .inf-badge.x{background:#FFF7E6;color:#8A4B00;border:1px solid #F3D39B}
      .inf-empty{padding:18px;text-align:center;color:#5E6E63;font-size:11px}
      .inf-note{font-size:8.5px;color:#5E6E63;margin-top:8px}
      @media(max-width:700px){.inf-kpis{grid-template-columns:repeat(2,1fr)}.inf-profiles{grid-template-columns:1fr}.inf-actions{justify-content:flex-start}.inf-head h2{font-size:22px}.inf-team-groups{grid-template-columns:1fr}}
      @media print{
        @page{size:A4;margin:10mm}
        body{background:#fff}
        body *{visibility:hidden}
        #cuerpo,#cuerpo *{visibility:visible}
        #cuerpo{position:absolute;left:0;top:0;width:100%;margin:0;padding:0}
        .inf-wrap{max-width:none;width:100%}
        .inf-actions,.inf-note{display:none!important}
        .inf-profiles{grid-template-columns:repeat(3,1fr)}
        .inf-profile,.inf-kpi{break-inside:avoid}
      }
    </style><div class="inf-wrap">
      <div class="inf-head"><div><div class="inf-kicker">Jefa · Informe diario</div><h2>Informes de actividades</h2><div class="inf-date">${esc(etiqueta(fecha))}</div><div class="inf-context">${informe.noLab?"Domingo / festivo":"Lunes a sábado"} · ${informe.noLab?"Apertura DyF":"Apertura L-S"}</div><div class="inf-sub">Tareas que corresponden a este día · estado leído de las marcas</div></div>
        <div class="inf-actions"><label>Fecha <input type="date" id="inf-fecha" max="${esc(hoy)}" value="${esc(fecha)}"></label><button class="inf-btn" type="button" data-inf-ayer>Ayer</button><button class="inf-btn primary" type="button" data-inf-imprimir>Imprimir / PDF</button><button class="inf-btn" type="button" data-inf-volver>Volver</button></div></div>
      <div class="inf-kpis">
        <div class="inf-kpi"><span>Tareas</span><b>${total}</b><small>${subtareas.length} subtareas</small></div>
        <div class="inf-kpi good"><span>Hechas</span><b>${hechas}</b><small>${pct} % del total</small></div>
        <div class="inf-kpi warn"><span>Parciales</span><b>${parciales}</b><small>a medias</small></div>
        <div class="inf-kpi bad"><span>Pendientes</span><b>${pendientes}</b><small>sin terminar</small></div>
        <div class="inf-kpi"><span>Inactivas</span><b>${inactivas}</b><small>no cuentan</small></div>
      </div>
      <div class="inf-team">
        <div class="inf-team-head"><span>Equipo del día</span><small>${informe.noLab?"Domingo / festivo":"Lunes a sábado"}</small></div>
        <div class="inf-team-groups">
          <div class="inf-team-group"><span class="inf-team-label">Tienda</span><div class="inf-team-names">${equipo.tienda.length?equipo.tienda.map(p=>`<span class="inf-who"><b>${esc(p.ini)}</b><small>${esc(p.label)} · ${p.horas} h</small></span>`).join(""):`<span class="inf-nobody">Sin turno</span>`}</div></div>
          <div class="inf-team-group"><span class="inf-team-label">Coordinación</span><div class="inf-team-names">${equipo.coordinacion.length?equipo.coordinacion.map(p=>`<span class="inf-who"><b>${esc(p.ini)}</b><small>${esc(p.label)} · ${p.horas} h</small></span>`).join(""):`<span class="inf-nobody">Sin turno</span>`}</div></div>
        </div>
      </div>
      ${perfiles.length?`<div class="inf-profiles">${perfiles.map(pr=>`<div class="inf-profile ${pr.clase}"><div class="inf-ph"><h3>${esc(pr.nombre)}</h3><b>${pr.hechas}/${pr.total}</b></div><div class="inf-track"><i style="width:${pr.pct}%"></i></div>${pr.bloques.map(bl=>`<div class="inf-block"><span class="bn">${esc(bl.nombre)}</span><span class="bc">${bl.hechas}/${bl.total}</span><span class="ib"><i style="width:${bl.total?Math.round(bl.hechas*100/bl.total):0}%"></i></span></div>`).join("")}</div>`).join("")}</div>`:`<div class="inf-empty">No hay tareas definidas para mostrar.</div>`}
      <div class="inf-title"><h3>Tareas pendientes o parciales</h3><span>${listaPend.length} en total</span></div>
      <div class="inf-list">${listaPend.length?listaPend.slice(0,30).map(x=>`<div class="inf-pending"><div><b>${esc(x.actividad)}</b><small>${esc(x.perfil)} · ${esc(x.bloque)}</small></div><span class="inf-badge ${x.estado==="Parcial"?"x":"p"}">${esc(x.estado)}</span></div>`).join(""):`<div class="inf-empty">Todo lo del día está hecho.</div>`}</div>
      ${listaPend.length>30?`<div class="inf-note">Se muestran los primeros 30 pendientes. El total es ${listaPend.length}.</div>`:``}
      <div class="inf-note">Informe generado desde MalatoGestión. Las tareas se cuentan una sola vez por perfil general.</div>
    </div>`;
    const sub=document.getElementById("sub"); if(sub) sub.textContent="Informes de actividades · Jefa";
    const f=document.getElementById("inf-fecha"); if(f) f.addEventListener("change",e=>pintaInformeJefe(e.target.value||fechaAyer()));
    document.querySelector("[data-inf-ayer]").addEventListener("click",()=>pintaInformeJefe(fechaAyer()));
    document.querySelector("[data-inf-imprimir]").addEventListener("click",()=>window.print());
    document.querySelector("[data-inf-volver]").addEventListener("click",()=>{tab="menu";pintaTabs();pinta();});
  }
  window.pintaInformeJefe=pintaInformeJefe;

  function pintaActividades(){ if(!document.getElementById("cuerpo"))return; if(modoEstado){pintaEstado();return;} asegurar(); pintar(); }
  window.pintaActividades=pintaActividades;
window.diaActividades = () => diaAct;   /* qué día se está mirando (D-413) */
  window.cargarActividades=async function(){ await cargarConfig(); aplicar(); };
  // abrir ejemplo como el boceto
  bloquesAbiertos.add("manana:rutina");
  tareasAbiertas.add("manana:rutina|1");
  cargarConfig();
})();

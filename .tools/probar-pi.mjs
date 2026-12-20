/* Prueba de la pantalla contra la app de la Pi, con sus datos de verdad.
   No crea, no tickea y no borra nada: solo lee /api/estado y pinta.
   Conduce Chrome sin ventana por el protocolo de depuración (CDP).

   node .tools/probar-pi.mjs
   BASE=http://otra:3001/ node .tools/probar-pi.mjs
*/

const PUERTO = 9333;
const PAGINA = (process.env.BASE || 'http://100.120.34.2:3001/').replace(/\/?$/, '/');
const CHROME = process.env.CHROME || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe';
/* perfil nuevo en cada pasada: si no, el navegador recuerda que ya se entró
   por la puerta y esa comprobación saldría «no» sin que pase nada */
const PERFIL = process.env.TEMP + '\\dsh-cdp-' + process.pid + '-' + Date.now();

import { spawn } from 'node:child_process';
import { setTimeout as espera } from 'node:timers/promises';
import fs from 'node:fs';

const chrome = spawn(CHROME, [
  '--headless=new', '--disable-gpu', '--no-first-run', '--no-default-browser-check',
  `--remote-debugging-port=${PUERTO}`, `--user-data-dir=${PERFIL}`, 'about:blank'
], { stdio: 'ignore', detached: false });

let salida = {};
let arrastrada = null;
let versionAntes = null;
try {
  /* esperar al endpoint de depuración */
  let lista = null;
  for (let i = 0; i < 40; i++) {
    try {
      const r = await fetch(`http://127.0.0.1:${PUERTO}/json/list`);
      lista = await r.json();
      if (lista.some(t => t.type === 'page')) break;
    } catch (e) { /* todavía no */ }
    await espera(250);
  }
  if (!lista) throw new Error('Chrome no abrió la depuración');
  const destino = lista.find(t => t.type === 'page');
  const ws = new WebSocket(destino.webSocketDebuggerUrl);
  await new Promise((ok, mal) => { ws.onopen = ok; ws.onerror = () => mal(new Error('no conecta el WebSocket')); });

  let id = 0;
  const pend = new Map();
  ws.onmessage = e => {
    const m = JSON.parse(e.data);
    if (m.id && pend.has(m.id)) { const p = pend.get(m.id); pend.delete(m.id); m.error ? p.mal(new Error(JSON.stringify(m.error))) : p.ok(m.result); }
  };
  const enviar = (method, params) => new Promise((ok, mal) => {
    const n = ++id; pend.set(n, { ok, mal });
    ws.send(JSON.stringify({ id: n, method, params: params || {} }));
  });
  const evaluar = async expr => {
    const r = await enviar('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true });
    if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
    return r.result.value;
  };
  const listo = async () => {
    for (let i = 0; i < 40; i++) {
      const s = await evaluar('document.readyState').catch(() => '');
      if (s === 'complete') return true;
      await espera(250);
    }
    return false;
  };

  await enviar('Page.enable');
  await enviar('Runtime.enable');
  await enviar('Page.addScriptToEvaluateOnNewDocument', {
    source: `window.__errores = [];
      addEventListener('error', e => window.__errores.push(String(e.message) + ' @' + e.lineno));
      addEventListener('unhandledrejection', e => window.__errores.push('promesa: ' + ((e.reason && e.reason.message) || e.reason)));`
  });

  await enviar('Page.navigate', { url: PAGINA });
  await espera(800);
  await listo();

  /* 0 · la puerta con contraseña sigue puesta */
  salida.puertaPuesta = await evaluar(
    `(() => { const p = document.getElementById('puerta-clave'); 
             return !!p && getComputedStyle(p).display !== 'none'; })()`);

  /* se pasa la puerta como lo haría alguien que ya entró (localStorage) */
  await evaluar(`localStorage.setItem('malato-entrado', '1')`);
  await enviar('Page.reload', {});
  await espera(800);
  await listo();

  /* lo que TIENE que salir, sacado de los datos de verdad (no de notas fijas) */
  const est = await fetch(PAGINA + 'api/estado').then(r => r.json());
  versionAntes = est.version;
  /* las personales las ve su puesto O ella misma (para: 'co2'), como hace la app */
  const visibles = (est.notas || []).filter(n => n.tipo !== 'personal' || n.para === 'coordinacion' || n.para === 'co2');
  const esDe = (n, tipo) => (tipo === 'personal' ? n.tipo === 'personal' : n.tipo !== 'personal');
  salida.esperadoPendGeneral = visibles.filter(n => !n.hecha && esDe(n, 'general')).length;
  salida.esperadoPendPersonal = visibles.filter(n => !n.hecha && esDe(n, 'personal')).length;
  salida.esperadoHistGeneral = visibles.filter(n => n.hecha && esDe(n, 'general')).length;

  /* 1 · Notas: primero Personal o General; y dentro, los tres botones (D-317) */
  const res = await evaluar(`(async () => {
    const r = {};
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    const boton = re => [...document.querySelectorAll('#cuerpo button')]
        .find(b => re.test((b.textContent || '').trim()));
    quien = { puesto: 'coordinacion', numero: 2, id: 'co2' };
    document.getElementById('login').hidden = true;
    document.getElementById('app').hidden = false;
    await cargar();
    r.notasEnApi = (notas || []).length;
    tab = 'notas'; fechaSel = DIA; /* las notas ya tienen su pantalla (D-409) */
    notasTipo = ''; notasVista = ''; formNota = false; pinta(); await espera(300);
    r.dosOpciones = !!(boton(/^Personal/) && boton(/^General/));
    if (boton(/^General/)) { boton(/^General/).click(); await espera(300); }
    r.tresBotones = ['Crear nota', 'Ver notas', 'Histórico'].every(t => !!boton(new RegExp(t)));
    if (boton(/Ver notas/)) { boton(/Ver notas/).click(); await espera(300); }
    r.pendientes = document.querySelectorAll('#cuerpo .nota-fila').length;
    r.conFechaDelante = [...document.querySelectorAll('#cuerpo .nota-fila')]
      .every(f => !!f.querySelector('.nota-fecha'));
    if (boton(/Histórico/)) { boton(/Histórico/).click(); await espera(300); }
    r.historicas = document.querySelectorAll('#cuerpo .nota-fila').length;
    r.historicoConFechas = [...document.querySelectorAll('#cuerpo .nota-fila')]
      .every(f => /→/.test(((f.querySelector('.nota-fecha') || {}).textContent || '')));
    r.deshacer = [...document.querySelectorAll('#cuerpo .nota-fila')]
      .every(f => !!f.querySelector('.nota-deshacer'));
    if (boton(/Personal \\/ General/)) { boton(/Personal \\/ General/).click(); await espera(300); }
    if (boton(/^Personal/)) { boton(/^Personal/).click(); await espera(300); }
    if (boton(/Ver notas/)) { boton(/Ver notas/).click(); await espera(300); }
    r.personalPendientes = document.querySelectorAll('#cuerpo .nota-fila').length;
    r.todasPersonales = [...document.querySelectorAll('#cuerpo .nota-fila')]
      .every(f => /personal/.test(f.textContent || ''));
    notasTipo = ''; notasVista = ''; pinta();
    r.errores = window.__errores || [];
    return r;
  })()`);
  salida = Object.assign(salida, res);

  /* 3 · el alta de un encargo con varios productos, SIN guardar nada */
  const enc = await evaluar(`(async () => {
    const r = {};
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    const boton = re => [...document.querySelectorAll('#cuerpo button')]
        .find(x => re.test((x.textContent || '').trim()));
    tab = 'calendario'; fechaSel = DIA; pinta();
    const p = boton(/Encargos/);
    if (!p) return { error: 'no sale la pestaña Encargos' };
    p.click(); await espera(250);
    const z = boton(/^Zuaza$/);
    if (!z) return { error: 'no sale el botón Zuaza' };
    z.click(); await espera(250);
    const lineas = () => document.querySelectorAll('.enc-linea');
    r.lineas = lineas().length;
    r.selects = document.querySelectorAll('.enc-linea select').length;
    r.botonOtro = !!boton(/otro producto/);
    if (r.botonOtro) { boton(/otro producto/).click(); await espera(250); }
    r.lineasConDos = lineas().length;
    r.selectsConDos = document.querySelectorAll('.enc-linea select').length;
    r.notas = document.querySelectorAll('.enc-linea .enc-nota-linea').length;
    r.hayObservacion = !!document.getElementById('enc-nota');
    /* y se cierra el formulario sin guardar: no se manda nada */
    if (typeof abrirCal === 'function') { abrirCal('encargos'); }
    return r;
  })()`);
  salida.encargos = enc;

  /* 3b · borrar pregunta primero (y si se dice que no, no borra nada) */
  const borrar = await evaluar(`(async () => {
    const r = {};
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    tab = 'calendario'; fechaSel = DIA; calBloque = 'encargos'; pinta();
    await espera(300);
    const botones = [...document.querySelectorAll('#cuerpo button')];
    const elim = botones.find(b => /Eliminar/.test(b.textContent || ''));
    r.hayBoton = !!elim;
    if (!elim) return r;
    const antes = (encargosFecha || []).length;
    elim.click(); await espera(400);
    const m = document.getElementById('confirmar-borrar');
    r.pregunta = !!m && /¿Borrar este encargo\\?/.test(m.textContent || '');
    r.noBorraSolo = (encargosFecha || []).length === antes;
    if (m) {
      const no = [...m.querySelectorAll('button')].find(b => /No, dejarlo/.test(b.textContent || ''));
      if (no) no.click();
      await espera(400);
    }
    r.seCierra = !document.getElementById('confirmar-borrar');
    r.sinBorrar = (encargosFecha || []).length === antes;
    return r;
  })()`);
  salida.borrar = borrar;

  /* 3c · el recordatorio del pedido del pan: sale, se abre y se puede aplazar
     (aplazar no escribe nada: sólo espera media hora en ese móvil) */
  const pan = await evaluar(`(async () => {
    const r = {};
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    quien = { puesto: 'coordinacion', numero: 2, id: 'co2' };
    prestado = ''; tab = 'menu';
    const horaAntes = HORA_PEDIDO_PAN;
    HORA_PEDIDO_PAN = 0; pedidoPanSnooze = 0; pinta(); await espera(300);
    r.toca = pedidoPanToca();
    const caja = document.getElementById('pedido-pan');
    r.hayAviso = !!caja;
    r.parpadea = caja ? !!caja.querySelector('.aviso-pan.late') : false;
    r.texto = caja ? caja.textContent.replace(/\\s+/g, ' ').trim() : '';
    if (caja) { caja.querySelector('.aviso-pan').click(); await espera(300); }
    const m = document.querySelector('#pedido-pan .conf-caja');
    r.abreResumen = !!m;
    r.resumen = m ? m.textContent.replace(/\\s+/g, ' ').trim().slice(0, 90) : '';
    r.lineas = [...document.querySelectorAll('#pedido-pan .ped-linea')].length;
    if (m) {
      const no = [...m.querySelectorAll('button')].find(b => /Más tarde/.test(b.textContent || ''));
      if (no) no.click();
      await espera(300);
    }
    r.seCierra = !document.getElementById('pedido-pan');
    HORA_PEDIDO_PAN = horaAntes; pedidoPanSnooze = 0; pinta();
    return r;
  })()`);
  salida.pan = pan;

  /* 3d · el calendario laboral: formato calendario, semanas numeradas,
     colores, leyenda y los dos avisos (D-321/D-322) */
  const laboral = await evaluar(`(async () => {
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    const r = {};
    const textos = sel => [...document.querySelectorAll(sel)]
      .map(x => (x.textContent || '').replace(/\\s+/g, ' ').trim());
    quien = { puesto: 'coordinacion', numero: 2, id: 'co2' };
    document.getElementById('login').hidden = true;
    document.getElementById('app').hidden = false;
    await cargar();
    tab = 'menu'; prestado = ''; pintaTabs(); pinta(); await espera(250);
    const b = [...document.querySelectorAll('#cuerpo button')]
      .find(x => /Calendario laboral/.test(x.textContent || ''));
    r.hayBoton = !!b;
    /* la fila del día, con tres botones, y la agenda abajo a la derecha (D-324) */
    /* el menu nuevo (D-393): los bloques del dia y el calendario abajo */
    r.filaDia = [...document.querySelectorAll('#cuerpo .mn-bloque')]
      .map(x => (x.textContent || '').trim());
    const abajo = document.querySelector('#cuerpo .mn-abajo');
    r.agendaDer = !!abajo && /Calendario laboral/.test(abajo.textContent || '');
    r.grupos = [...document.querySelectorAll('#cuerpo .mn-card')].length;
    r.agendaUltima = !!abajo && /Calendario laboral/.test(abajo.textContent || '');
    if (b) { b.click(); await espera(350); }
    r.casillas = document.querySelectorAll('#cuerpo .lab-dia').length;
    r.semanas = textos('#cuerpo .lab-num');
    r.semanasBuenas = r.semanas.length > 0 && r.semanas.every(s => /^S[1-4]$/.test(s));
    r.conTramo = textos('#cuerpo .lab-dia span').filter(t => /–/.test(t)).length;
    r.colores = document.querySelectorAll('#cuerpo .lab-dia.tipo-manana').length +
      document.querySelectorAll('#cuerpo .lab-dia.tipo-tarde').length;
    r.leyenda = textos('#cuerpo .lab-chip').length;
    r.leyendaNombres = textos('#cuerpo .lab-chip').map(x => x.replace(/\\s+/g, ' ').trim());
    /* el 25 de diciembre: sólo el color, sin texto */
    r.dia25 = (() => {
      const antes = mesLaboral;
      mesLaboral = '2026-12'; pinta();
      const c = [...document.querySelectorAll('#cuerpo .lab-dia')]
        .find(x => ((x.querySelector('b') || {}).textContent || '') === '25');
      const txt = c ? (c.textContent || '').replace(/\\s+/g, ' ').trim() : '';
      const clase = c ? c.className : '';
      mesLaboral = antes; pinta();
      return { txt, clase };
    })();
    /* la lista de festivos del mes, debajo de la leyenda */
    r.festivosDic = (() => {
      const antes = mesLaboral;
      mesLaboral = '2026-12'; pinta();
      const t = textos('#cuerpo .lab-festivos').join(' | ');
      mesLaboral = antes; pinta();
      return [t];
    })();
    r.festivosNov = (() => {
      const antes = mesLaboral;
      mesLaboral = '2026-11'; pinta();
      const t = textos('#cuerpo .lab-festivos').join(' | ');
      mesLaboral = antes; pinta();
      return [t];
    })();
    /* enero de 2027 también tiene sus festivos */
    r.enero2027 = festivosDe(2027).filter(x => x.f.slice(5, 7) === '01').map(x => x.nombre);
    /* el verano (D-330): tardes de tienda 17:30–21:30 de lunes a sábado;
       coordinación, entradas de las 7 a las 8 de lunes a viernes */
    r.veranoTarde = tramoDe('tienda', { clave: 'B', horas: 4.5 }, '2026-06-10');
    r.veranoDomingo = tramoDe('tienda', { clave: 'C', horas: 4.5 }, '2026-06-21');
    r.veranoFestivo = tramoDe('tienda', { clave: 'B', horas: 4.5 }, '2026-08-15');
    r.veranoManana = tramoDe('tienda', { clave: 'A', horas: 3.5 }, '2026-06-10');
    r.veranoCoord = tramoDe('coordinacion', { horas: 7.5 }, '2026-06-10');
    r.veranoCoordSabado = tramoDe('coordinacion', { horas: 7.5 }, '2026-06-13');
    r.veranoSeptiembre = tramoDe('coordinacion', { horas: 7.5 }, '2026-09-15');
    r.finVerano = tramoDe('coordinacion', { horas: 7.5 }, '2026-09-16');
    r.fueraVerano = tramoDe('tienda', { clave: 'B', horas: 4.5 }, '2026-11-10');
    /* el domingo de tienda: 9:00–15:00 y 17:00–21:30 todo el año (D-331) */
    r.domingoTienda = tramoDe('tienda', { clave: 'C', horas: 10.5 }, '2026-11-15');
    r.domingoVerano = tramoDe('tienda', { clave: 'C', horas: 10.5 }, '2026-06-21');
    /* la Tienda 1, el lunes de mañana, entra a las 11:30 (D-332) */
    r.lunesTienda1 = tramoDe('tienda', { clave: 'B', horas: 3.5 }, '2026-11-23', 1);
    r.lunesTienda2 = tramoDe('tienda', { clave: 'B', horas: 3.5 }, '2026-11-23', 2);
    r.martesTienda1 = tramoDe('tienda', { clave: 'B', horas: 3.5 }, '2026-11-24', 1);
    /* un festivo entre semana con su horario, sin el nombre (8 de diciembre) */
    r.dia8 = (() => {
      const antes = mesLaboral;
      mesLaboral = '2026-12'; pinta();
      const c = [...document.querySelectorAll('#cuerpo .lab-dia')]
        .find(x => ((x.querySelector('b') || {}).textContent || '') === '8');
      const txt = c ? (c.textContent || '').replace(/\\s+/g, ' ').trim() : '';
      const clase = c ? c.className : '';
      mesLaboral = antes; pinta();
      return { txt, clase };
    })();
    /* el 25 de diciembre y el 1 de enero la tienda cierra (D-325) */
    r.cerrado25 = diaCerrado('2026-12-25') && !turnoDe('gerencia', 1, '2026-12-25').trabaja;
    r.cerrado1 = diaCerrado('2027-01-01') && !turnoDe('tienda', 1, '2027-01-01').trabaja;
    r.abierto29 = !diaCerrado('2026-12-29') && turnoDe('gerencia', 1, '2026-12-29').trabaja;
    /* sin horas: ni «3,5 h» ni totales */
    r.sinHoras = !/[0-9](,[0-9])? h\\b/.test(document.getElementById('cuerpo').textContent || '');
    const avisos = textos('#cuerpo .aviso-item');
    r.causasMayores = avisos.some(t => /causas mayores/.test(t));
    r.vacaciones = avisos.some(t => /junio, julio, agosto/.test(t) &&
      /primera quincena de septiembre/.test(t));
    /* el cuadro de «Para arreglar» vive en El día y tiene que estar enganchado (D-346, D-379) */
    quien = { puesto: 'coordinacion', numero: 2, id: 'co2' }; tab = 'dia'; pinta(); await espera(300);
    const caja = document.getElementById('arr-txt');
    r.arreglarEnganchado = caja ? /textoArreglo/.test(caja.getAttribute('oninput') || '') : false;
    r.panHora = HORA_PEDIDO_PAN;
    r.panResumen = (resumenPedidoPan().lineas || []).length;
    return r;
  })()`);
  salida.laboral = laboral;
  /* 4b · al añadir una tarea se elige EXTRA o EN CASCADA, y el desplegable de
     cascadas sale de las mismas del botón «Cascadas» (D-316) */
  const casc = await evaluar(`(async () => {
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    const r = {};
    const boton = re => [...document.querySelectorAll('#cuerpo button')]
        .find(b => re.test((b.textContent || '').trim()));
    quien = { puesto: 'coordinacion', numero: 2, id: 'co2' };
    prestado = ''; tab = 'calendario'; fechaSel = DIA; calBloque = '';
    textoTarea = ''; abrirCal('tareas');   /* como lo abre la app */
    await espera(350);
    r.hayExtra = !!boton(/^Extra$/);
    /* la tarea nueva es del puesto de quien la escribe (D-320) */
    r.puestoPorDefecto = (document.getElementById('tarea-puesto') || {}).value || '';
    r.hayEnCascada = !!boton(/^En cascada$/);
    r.sinSelectorEnExtra = !document.getElementById('tarea-cadena');
    if (boton(/^En cascada$/)) { boton(/^En cascada$/).click(); await espera(350); }
    const sel = document.getElementById('tarea-cadena');
    r.haySelector = !!sel;
    r.opciones = sel ? sel.options.length - 1 : 0;
    r.cadenas = cadenasDeCascadas().length;
    if (sel && sel.options.length > 1) {
      sel.value = sel.options[1].value;
      sel.dispatchEvent(new Event('change'));
      await espera(350);
      r.tareaCargada = textoTarea;
      r.cargados = (cascHijos || []).length;
      r.puestoCargado = puestoTarea;
      r.sigueAbierto = !!document.getElementById('tarea-txt');
    }
    if (boton(/^Extra$/)) { boton(/^Extra$/).click(); await espera(300); }
    r.limpiaAlVolver = !document.getElementById('tarea-cadena') && (cascHijos || []).length === 0;
    /* se cierra sin añadir nada */
    formTarea = false; modoTarea = 'extra'; cascHijos = []; pinta();
    return r;
  })()`);
  salida.cascadas = casc;

  /* 4 · el lunes de coordinación trae la tarea de los encargos de la semana
     (los bloques vienen plegados: hay que abrirlo como lo haría alguien) */
  const lunes = await evaluar(`(async () => {
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    const r = {};
    const d = new Date(DIA + 'T12:00:00');
    const w = (d.getDay() + 6) % 7;              /* 0 = lunes */
    d.setDate(d.getDate() + ((7 - w) % 7));      /* el lunes de esta semana */
    const M = d.toLocaleDateString('en-CA');
    tab = 'dia'; fechaSel = M; pinta();
    await espera(250);
    r.dia = M;
    /* el día va por bloques: el botón «Lo de hoy · Lunes» y se entra (D-377) */
    const boton = [...document.querySelectorAll('#cuerpo .ap-fila')]
      .find(x => /Lo de hoy · Lunes/.test(x.textContent || ''));
    r.cabecera = !!boton;
    r.cuantas = boton ? ((boton.textContent || '').match(/\\d+ de \\d+/) || [''])[0] : '';
    r.completo = boton ? /completo/.test(boton.textContent || '') : false;
    if (boton) { boton.click(); await espera(350); }
    /* la fila de verdad, no el texto suelto por cualquier sitio */
    const fila = [...document.querySelectorAll('#cuerpo .item')].find(x =>
      /Guardar los encargos de la semana/.test(
        ((x.querySelector('.txt b') || {}).textContent) || ''));
    r.tarea = !!fila;
    r.nota = fila ? fila.textContent.includes('no se arrastran') : false;

    /* el Recuento Asador: lo hace tienda ese mismo lunes, y sin visto bueno */
    quien = { puesto: 'tienda', numero: 1, id: 'op1' };
    prestado = ''; tab = 'manana'; fechaSel = M; pinta(); await espera(250);
    /* los bloques vienen plegados: se abren para ver las tareas */
    for (let i = 0; i < 14; i++) {
      const c = [...document.querySelectorAll('#cuerpo h2.plega')]
        .find(h => ((h.querySelector('.flecha') || {}).textContent || '') === '▸');
      if (!c) break;
      c.click(); await espera(120);
    }
    /* el recuento va dentro de «Lo de hoy · Lunes» (D-412): se abre ese bloque */
    bloquesAbierto['tienda-' + tab] = '1'; pinta(); await espera(250);
    const ht = document.getElementById('cuerpo').innerHTML;
    r.recuentoTienda = ht.includes('Recuento Asador');
    r.guardarRecuento = ht.includes('Guardar el recuento');
    r.vistoBueno = ht.includes('visto bueno');

    /* y coordinación ya no lo tiene */
    quien = { puesto: 'coordinacion', numero: 2, id: 'co2' };
    prestado = ''; tab = 'dia'; pinta(); await espera(250);
    r.recuentoCoordinacion = document.getElementById('cuerpo').innerHTML
      .includes('Recuento Asador');
    return r;
  })()`);
  salida.lunes = lunes;

  /* 5 · «hacer de otro puesto»: los botones y el aviso, SIN tickear nada */
  const hacerDe = await evaluar(`(async () => {
    const r = {};
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    const boton = re => [...document.querySelectorAll('#cuerpo button')]
        .find(x => re.test((x.getAttribute('onclick') || '') + ' ' + (x.textContent || '')));

    /* coordinación tiene «Hacer de Tienda» */
    quien = { puesto: 'coordinacion', numero: 2, id: 'co2' };
    prestado = ''; tab = 'menu'; pintaTabs(); pinta(); await espera(250);
    r.coordinacionVeTienda = document.getElementById('cuerpo').innerHTML.includes('Hacer de Tienda');
    /* «Hacer de» viene plegado: se abre como lo haria alguien (D-393) */
    const pliegue = document.querySelector('#cuerpo .mn-plegable');
    if (pliegue) { pliegue.click(); await espera(300); }
    const b = boton(/abrirDeOtro\\('tienda','manana'\\)/);
    r.hayBotonTienda = !!b;
    if (b) { b.click(); await espera(300); }
    r.abreTienda = prestado === 'tienda' && tab === 'manana';
    r.avisoTienda = document.getElementById('cuerpo').innerHTML.includes('Lo que tickees queda en la lista de');
    r.botonVolver = !!document.getElementById('cuerpo').innerHTML.match(/Salir y volver a mi menú/);
    r.banda = !!document.querySelector('.prestado-banda');
    r.marco = document.body.classList.contains('haciendo-de');
    r.cabeceraMarca = /TAREAS DE TIENDA/.test(document.getElementById('sub').textContent || '');
    r.botonSalir = [...document.querySelectorAll('#tabs .tab')]
      .some(x => /Salir de/.test(x.textContent || ''));

    /* y la Jefa tiene «Hacer de Coordinación» */
    quien = { puesto: 'gerencia', numero: 1, id: 'ge1' };
    prestado = ''; tab = 'menu'; pintaTabs(); pinta(); await espera(250);
    r.jefaVeCoordinacion = document.getElementById('cuerpo').innerHTML.includes('Hacer de Coordinación');
    const pliegue2 = document.querySelector('#cuerpo .mn-plegable');
    if (pliegue2) { pliegue2.click(); await espera(300); }
    const b2 = boton(/abrirDeOtro\\('coordinacion','dia'\\)/);
    r.hayBotonCoordinacion = !!b2;
    if (b2) { b2.click(); await espera(300); }
    r.abreCoordinacion = prestado === 'coordinacion' && tab === 'dia';
    r.avisoCoordinacion = document.getElementById('cuerpo').innerHTML.includes('Lo que tickees queda en la lista de');

    /* y tienda tiene «Hacer de Coordinación» */
    quien = { puesto: 'tienda', numero: 1, id: 'op1' };
    prestado = ''; tab = 'menu'; pintaTabs(); pinta(); await espera(250);
    r.tiendaVeCoordinacion = document.getElementById('cuerpo').innerHTML.includes('Hacer de Coordinación');

    /* se vuelve sin tickear: no se ha escrito nada */
    volverAMiMenu();
    return r;
  })()`);
  salida.hacerDe = hacerDe;

  /* 5b · la clave de la Jefa se recuerda una semana en el dispositivo (D-310) */
  const jefa = await evaluar(`(async () => {
    const r = {};
    r.dias = Math.round(((horaCierreJefa() - Date.now()) / 86400000) * 10) / 10;
    const antes = localStorage.getItem('gerencia-hasta');
    localStorage.setItem('gerencia-hasta', String(Date.now() + 7 * 86400000));
    r.abierta = gerenciaAbierta();
    localStorage.setItem('gerencia-hasta', String(Date.now() - 1000));
    r.caducada = gerenciaAbierta();
    if (antes === null) localStorage.removeItem('gerencia-hasta');
    else localStorage.setItem('gerencia-hasta', antes);
    return r;
  })()`);
  salida.jefa = jefa;

  /* 5d · la pestaña «Turno» de la Jefa es la tabla semanal de turnos (D-418):
     se ve la tabla dentro de la app y se puede editar una casilla; la información
     antigua ya no sale. No manda nada al servidor: la edición va a localStorage
     del navegador y al final se deja como estaba. */
  const turnosJefa = await evaluar(`(async () => {
    const r = {};
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    const limpio = t => String(t || '').replace(/\\s+/g, ' ').trim();
    try {
      /* la Jefa entra en «Turno» */
      quien = { puesto: 'gerencia', numero: 1, id: 'ge1', ini: 'J' };
      prestado = ''; tab = 'turno'; fechaSel = DIA;
      pintaTabs(); pinta();
      await espera(400);
      const marco = document.querySelector('#cuerpo #turnosAEmbed');
      r.hayIframe = !!marco;
      r.ancho = document.body.classList.contains('turnos-ancho');
      const textoCuerpo = limpio(document.getElementById('cuerpo').textContent);
      r.sinInfoVieja = !/Los siete días siguientes/.test(textoCuerpo) && !/trabajan este día/.test(textoCuerpo) && !/quién trabaja y en qué turno/.test(textoCuerpo);
      r.sub = limpio(document.getElementById('sub').textContent);
      /* esperar a que la tabla esté pintada dentro del iframe */
      let doc = null;
      for (let i = 0; i < 60; i++) {
        try { doc = marco && marco.contentDocument; if (doc && doc.querySelector('.semana-panel .tabla .celda')) break; } catch (e) {}
        await espera(150);
      }
      r.tablaDentro = !!(doc && doc.querySelector('.semana-panel .tabla'));
      r.filas = doc ? doc.querySelectorAll('.semana-panel tbody tr').length : 0;
      r.celdas = doc ? doc.querySelectorAll('.semana-panel .celda').length : 0;
      r.dias = doc ? doc.querySelectorAll('.semana-panel thead th.col-dia').length : 0;
      r.cabeceraSemana = doc ? limpio((doc.querySelector('.semana-panel .tabla-cab h2') || {}).textContent) : '';
      r.totalSemana = doc ? limpio((doc.querySelector('#total-semana') || {}).textContent) : '';
      r.rotacion = doc ? doc.querySelectorAll('.semana-panel .rotacion .rchip').length : 0;
      r.cabeceras = doc ? [...doc.querySelectorAll('.semana-panel thead th.col-res')].map(x => limpio(x.textContent)) : [];
      r.leyenda = doc ? limpio((doc.querySelector('.leyenda') || {}).textContent) : '';
      r.cabeceraDemoOculta = doc ? (!doc.querySelector('.cab') || doc.defaultView.getComputedStyle(doc.querySelector('.cab')).display === 'none') : false;
      r.notasDemoOcultas = doc ? (!doc.querySelector('.notas') || doc.defaultView.getComputedStyle(doc.querySelector('.notas')).display === 'none') : false;
      r.mismoAncho = !!(doc && (doc.defaultView.matchMedia('(min-width:1120px)').matches === (marco.getBoundingClientRect().width >= 1120)));
      /* D-419 · los papeles de nóminas de la Jefa: botones «Crear Excel» y «PDF del mes»
         encima de la tabla, con el Excel y los 5 PDF incrustados. Los botones se pulsan
         con la descarga interceptada: no se saca ningún fichero al disco. */
      const N = {};
      const barra = document.querySelector('#cuerpo .turno-papeles');
      const bExcel = document.querySelector('#btn-nomina-excel');
      const bPdf = document.querySelector('#btn-nomina-pdf');
      const selMes = document.querySelector('#nomina-mes');
      N.barra = !!barra;
      N.encimaDeLaTabla = !!(barra && marco && (barra.compareDocumentPosition(marco) & Node.DOCUMENT_POSITION_FOLLOWING));
      N.fueraDelIframe = !!(barra && marco && barra.closest('#turnosAEmbed') === null && !marco.contains(barra));
      N.iframes = document.querySelectorAll('#cuerpo iframe').length;
      N.botonExcel = bExcel ? limpio(bExcel.textContent) : '';
      N.botonPdf = bPdf ? limpio(bPdf.textContent) : '';
      N.meses = selMes ? [...selMes.options].map(x => x.value) : [];
      N.mesesTexto = selMes ? [...selMes.options].map(x => limpio(x.textContent)) : [];
      N.mesPorDefecto = selMes ? selMes.value : '';
      N.nominaMesDeSemana = (typeof nominaMesDeSemana === 'function') ? nominaMesDeSemana() : '';
      const primeros = async (blob, n) => {
        if (!blob) return '';
        const ab = await blob.slice(0, n).arrayBuffer();
        return [...new Uint8Array(ab)].map(b => String.fromCharCode(b)).join('');
      };
      const bx = (typeof nominaBlob === 'function') ? nominaBlob('nominas-xlsx-b64', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet') : null;
      N.excelTam = bx ? bx.size : 0;
      N.excelFirma = await primeros(bx, 2);
      N.pdfs = {};
      for (const slug of ['junio', 'julio', 'agosto', 'septiembre', 'octubre']) {
        const b = (typeof nominaBlob === 'function') ? nominaBlob('nomina-pdf-' + slug + '-b64', 'application/pdf') : null;
        N.pdfs[slug] = { tam: b ? b.size : 0, firma: await primeros(b, 4), tipo: b ? b.type : '' };
      }
      const descargaOriginal = window.descargarArchivo;
      const capturas = [];
      try {
        window.descargarArchivo = (blob, nombre) => { capturas.push({ nombre, tam: blob ? blob.size : 0, tipo: blob ? blob.type : '' }); };
        if (bExcel) bExcel.click();
        if (selMes) selMes.value = 'julio';
        if (bPdf) bPdf.click();
        await espera(150);
      } finally { window.descargarArchivo = descargaOriginal; }
      N.descargas = capturas.slice();
      N.aviso = limpio((document.getElementById('nomina-aviso') || {}).textContent);
      r.nominas = N;
      /* editar una casilla: OP 3 · martes 16 jun (pi=2, di=1) → +2 h en la entrada y guardar */
      const E = {};
      if (doc) {
        const win = marco.contentWindow;
        const celda = doc.querySelector('.semana-panel .celda[data-pi="2"][data-di="1"]');
        E.antes = celda ? limpio(celda.textContent) : '';
        if (celda) {
          celda.click();
          await espera(350);
          E.editorAbierto = !!(doc.querySelector('#editor') && !doc.querySelector('#editor').hidden);
          const ini = doc.querySelector('#ed-ini1');
          E.iniAntes = ini ? ini.value : '';
          const mas2 = doc.querySelector('.at[data-acc="ini1:120"]');
          if (mas2) mas2.click();
          await espera(250);
          E.iniDespues = ini ? ini.value : '';
          const guardar = doc.querySelector('#ed-guardar');
          if (guardar) guardar.click();
          await espera(650);
          const celda2 = doc.querySelector('.semana-panel .celda[data-pi="2"][data-di="1"]');
          E.despues = celda2 ? limpio(celda2.textContent) : '';
          E.editada = !!(celda2 && celda2.classList.contains('editada'));
          E.total = limpio((doc.querySelector('#total-semana') || {}).textContent);
          const pie = doc.querySelectorAll('.semana-panel tfoot td');
          E.martes = pie[1] ? limpio(pie[1].textContent) : '';
          const filaOP3 = doc.querySelectorAll('.semana-panel tbody tr')[2];
          E.porPersonaOP3 = filaOP3 ? limpio((filaOP3.querySelector('td.c-tot') || {}).textContent) : '';
          try {
            const raw = win.localStorage.getItem('malato.turnos.diasA.v1');
            E.guardado = !!(raw && /19:30/.test(raw) && /"ediciones"/.test(raw));
          } catch (e) { E.guardado = false; }
          /* volver a datos de partida: la tabla queda como al principio */
          const reset = doc.querySelector('#btn-reset');
          if (reset) { reset.click(); await espera(400); }
          const si = doc.querySelector('#conf-si');
          if (si) { si.click(); await espera(650); }
          const celda3 = doc.querySelector('.semana-panel .celda[data-pi="2"][data-di="1"]');
          E.restaurada = celda3 ? limpio(celda3.textContent) : '';
          E.totalFinal = limpio((doc.querySelector('#total-semana') || {}).textContent);
          E.sinEdiciones = false;
          try {
            const d2 = JSON.parse(win.localStorage.getItem('malato.turnos.diasA.v1') || '{}');
            E.sinEdiciones = Object.keys(d2.ediciones || {}).length === 0;
          } catch (e) { E.sinEdiciones = false; }
          try { win.localStorage.removeItem('malato.turnos.diasA.v1'); } catch (e) {}
        }
      }
      r.edicion = E;
      /* repintar la misma pestaña no recarga la tabla (no se pierde la semana ni el scroll) */
      const marcoAntes = document.querySelector('#cuerpo #turnosAEmbed');
      pinta(); await espera(300);
      r.mismoIframe = document.querySelector('#cuerpo #turnosAEmbed') === marcoAntes;
      /* «El día» (general) de coordinación sigue siendo el de siempre: no se ha tocado */
      quien = { puesto: 'coordinacion', numero: 2, id: 'co2' }; prestado = ''; tab = 'general'; pinta();
      await espera(300);
      r.generalCoord = limpio(document.getElementById('cuerpo').textContent).includes('trabajan este día');
      r.sinIframeCoord = !document.querySelector('#cuerpo #turnosAEmbed');
      r.anchoFuera = !document.body.classList.contains('turnos-ancho');
      /* «El día» (general) de la Jefa sigue siendo su pantalla de tareas */
      quien = { puesto: 'gerencia', numero: 1, id: 'ge1', ini: 'J' }; prestado = ''; tab = 'general'; pinta();
      await espera(300);
      r.generalJefaSinIframe = !document.querySelector('#cuerpo #turnosAEmbed');
      r.generalJefaTareas = !!(document.querySelector('#cuerpo') && document.querySelector('#cuerpo').children.length > 0) && !/Semana 1/.test(limpio(document.getElementById('cuerpo').textContent));
      r.errores = (window.__errores || []).slice();
    } catch (e) { r.excepcion = String(e && e.stack || e); }
    return r;
  })()`);
  salida.turnosJefa = turnosJefa;

  /* 5c · TODA tarea de Actividades se tiene que poder tickear (D-417).
     Recorre tienda, coordinación y la Jefa; abre los bloques, prueba cada
     fila (casilla -> marca de verdad; si tiene partes, abre las partes y
     marca la primera) y lo deshace todo. También comprueba «SIN HACER»,
     «pasadas a este día» y «hacer de otro puesto». No manda nada al
     servidor: durante la prueba se paran el envío y el refresco de fondo y
     al final se deja el estado local como estaba. */
  const actividades = await evaluar(`(async () => {
    const r = { ok: false, probados: 0, conPartes: 0, conPartesReales: 0,
                arrPartes: 0, pasadasPartes: 0, hayPartes: false, hayPartesPorDia: false,
                fallos: [], sinCaja: [], pantallas: [] };
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    const fallo = (ctx, motivo, fila) => {
      if (r.fallos.length < 40) r.fallos.push({ ctx: ctx, motivo: motivo,
        k: fila ? (fila.dataset.k || '') : '',
        t: fila ? (((fila.querySelector('.txt b') || {}).textContent) || '') : '' });
    };
    if (typeof window.cargarActividades !== 'function') {
      fallo('inicio', 'el panel de Actividades no está cargado');
      return r;
    }
    const orig = { quien: quien, prestado: prestado, tab: tab, fechaSel: fechaSel,
      patron: patron, bloquesAbierto: Object.assign({}, bloquesAbierto),
      PLEGADOS: Object.assign({}, PLEGADOS), cargar: cargar, programarEnvio: programarEnvio,
      lanzarCascada: lanzarCascada, apuntarEnRegistro: apuntarEnRegistro,
      mandarEncargo: mandarEncargo, enviarEstadoTarea: enviarEstadoTarea };
    quien = { puesto: 'coordinacion', numero: 1, id: 'co1' }; prestado = '';
    await cargar();
    const snapM = JSON.parse(JSON.stringify(marcas || {}));
    const snapE = JSON.parse(JSON.stringify(estados || {}));
    const snapT = JSON.parse(JSON.stringify(traslados || {}));
    /* que nada de fuera pise las marcas ni se cuele nada al servidor:
       ni el envío de marcas, ni el registro, ni las cascadas que nacen al
       marcar una tarea, ni el encargo de la bollería. La prueba se deshace
       a sí misma y no tiene que dejar ni una marca ni un encargo. */
    cargar = async function(){ return true; };
    programarEnvio = function(){};
    lanzarCascada = async function(){};
    apuntarEnRegistro = function(){};
    mandarEncargo = async function(){};
    enviarEstadoTarea = async function(){};
    await window.cargarActividades();

    /* ¿hay tareas con partes en las actividades cargadas? así la prueba sabe
       si tiene que haberlas probado o si de verdad no hay ninguna */
    const conPartesEn = o => {
      if (!o || typeof o !== 'object') return false;
      if (Array.isArray(o)) return o.some(conPartesEn);
      if (typeof o.t === 'string' && !o.aviso && (o.partes || []).length) return true;
      return Object.keys(o).some(k => conPartesEn(o[k]));
    };
    r.hayPartes = conPartesEn(DATOS.tienda) || conPartesEn(DATOS.coordinacion) || conPartesEn(DATOS.gerencia);
    r.hayPartesPorDia = [DATOS.tienda.manana, DATOS.tienda.tarde, DATOS.coordinacion.dia].some(D =>
      Object.keys((D && D.porDia) || {}).some(w =>
        ((D.porDia || {})[w] || []).some(t => t && !t.aviso && (t.partes || []).length)));

    let baseM = snapM, baseE = snapE;
    const restaurarBase = () => {
      marcas = JSON.parse(JSON.stringify(baseM));
      estados = JSON.parse(JSON.stringify(baseE));
      pendientes = {};
    };
    const restaurarTodo = () => {
      marcas = JSON.parse(JSON.stringify(snapM));
      estados = JSON.parse(JSON.stringify(snapE));
      traslados = JSON.parse(JSON.stringify(snapT));
      pendientes = {};
      baseM = snapM; baseE = snapE;
    };
    const textoFila = fila => (((fila.querySelector('.txt b') || {}).textContent) || '');
    const tablaDe = nombre => {
      if (nombre === 'tienda-manana') return DATOS.tienda.manana.porDia || {};
      if (nombre === 'tienda-tarde') return DATOS.tienda.tarde.porDia || {};
      return DATOS.coordinacion.dia.porDia || {};
    };
    const fechaConDia = w => {
      for (let i = 0; i < 7; i++) { const c = sumarDias(DIA, -i); if (semanaDe(c) === w) return c; }
      return DIA;
    };
    const filaActual = ref => {
      const items = [...document.querySelectorAll('#cuerpo .item')];
      if (ref.k && !/^(arr|pas)/.test(ref.k))
        return items.find(it => it.dataset.k === ref.k) || null;
      return items.find(it => {
        if (!it.dataset.k || !it.dataset.k.startsWith(ref.k.slice(0, 3))) return false;
        if (textoFila(it) !== ref.titulo) return false;
        const e = it.querySelector(ref.k.startsWith('arr') ? '.arrastre-de' : '.venia');
        return (e ? e.textContent : '') === ref.extra;
      }) || null;
    };

    const probarFila = async (ctx, tablaNombre, fila) => {
      const k = fila.dataset.k || '';
      if (!k || k.startsWith('enc') || fila.classList.contains('es-extra')) return;
      const ref = { k: k, titulo: textoFila(fila),
        extra: (((fila.querySelector('.arrastre-de') || fila.querySelector('.venia') || {}).textContent) || ''),
        panel: !!fila.querySelector('.partes'), nPartes: fila.querySelectorAll('.parte').length };
      const pref = (typeof puestoQueSeHace === 'function' ? puestoQueSeHace() : quien.puesto) === 'tienda' ? 'op' : 'co';
      let origen = null;
      if (k.startsWith('arr')) {
        const a = ARR[k];
        if (!a) { fallo(ctx, 'no hay datos de la tarea de SIN HACER (' + k + ')', fila); return; }
        origen = { f: a.f, kk: a.k };
        const lista = tablaDe(tablaNombre)[semanaDe(a.f)] || [];
        const idx = parseInt(String(a.k).replace(/^[a-z]+/, ''), 10);
        if (!lista[idx] || lista[idx].t !== a.t.t)
          fallo(ctx, 'SIN HACER saca la tarea de otra tabla (' + ((lista[idx] && lista[idx].t) || 'no está') + ')', fila);
        if ((a.partes || []).length) r.arrPartes++;
      } else if (k.startsWith('pas')) {
        const a = PAS[k];
        if (!a) { fallo(ctx, 'no hay datos de la tarea pasada (' + k + ')', fila); return; }
        origen = { f: a.f, kk: a.k };
        const lista = tablaDe(tablaNombre)[semanaDe(a.f)] || [];
        const idx = parseInt(String(a.k).replace(/^[a-z]+/, ''), 10);
        if (!lista[idx] || lista[idx].t !== a.t.t)
          fallo(ctx, 'la tarea pasada no sale de la tabla de esta pantalla', fila);
      }
      r.probados++;
      if (ref.panel) r.conPartes++;
      if (ref.nPartes) r.conPartesReales++;
      const antes = JSON.parse(JSON.stringify(marcas || {}));
      fila.querySelector('.caja').click();
      await espera(5);
      const nuevas = Object.keys(marcas).filter(x => !(x in antes));
      if (ref.panel) {
        const esperadaAb = origen
          ? (origen.f + '|' + pref + '|ab:' + origen.kk)
          : (fechaSel + '|' + pref + '|ab:' + k);
        if (!nuevas.includes(esperadaAb) && !(esperadaAb in antes)) {   /* ya abierta en datos reales: el clic la cierra, vale */
          fallo(ctx, 'la casilla de una tarea con partes no la abre; esperaba ' + esperadaAb + ' y salió ' + JSON.stringify(nuevas), fila);
        } else if (nuevas.includes(esperadaAb)) {   /* si ya estaba abierta en datos reales, el clic la cierra */
          const nf = filaActual(ref);
          if (!nf) fallo(ctx, 'la fila desaparece al abrir las partes', fila);
          else {
            if (!nf.classList.contains('abierta')) fallo(ctx, 'la fila no queda abierta', nf);
            const pn = nf.querySelector('.partes');
            if (pn && getComputedStyle(pn).display === 'none') fallo(ctx, 'las partes siguen ocultas', nf);
            if (ref.nPartes) {
              const p = nf.querySelector('.parte');
              if (!p) fallo(ctx, 'no hay ninguna parte que pulsar', nf);
              else {
                const antes2 = JSON.parse(JSON.stringify(marcas || {}));
                p.click();
                await espera(5);
                const nuevas2 = Object.keys(marcas).filter(x => !(x in antes2));
                const esperada = origen
                  ? (origen.f + '|' + pref + '|' + origen.kk + '.0')
                  : (fechaSel + '|' + pref + '|' + k + '.0');
                if (!nuevas2.includes(esperada) && !(esperada in antes2)) {   /* ya hecha: el clic la destica */
                  fallo(ctx, 'pulsar la primera parte no marca ' + esperada + '; salió ' + JSON.stringify(nuevas2), nf);
                } else if (nuevas2.includes(esperada)) {   /* si la parte ya estaba hecha, el clic la destica */
                  const nf2 = filaActual(ref);
                  const p2 = nf2 && nf2.querySelector('.parte');
                  if (p2 && !p2.classList.contains('hecha')) fallo(ctx, 'la parte no se ve como hecha', nf2);
                }
              }
            }
          }
        }
      } else {
        const esperada = origen
          ? (origen.f + '|' + pref + '|' + origen.kk)
          : (fechaSel + '|' + pref + '|' + k);
        if (!nuevas.includes(esperada) && !(esperada in antes))   /* ya hecha en datos reales: el clic la destica */
          fallo(ctx, 'la casilla no marca ' + esperada + '; salió ' + JSON.stringify(nuevas), fila);
        const nf = filaActual(ref);
        if (k.startsWith('arr')) {
          if (nf && nuevas.includes(esperada)) fallo(ctx, 'la tarea sigue en SIN HACER después de marcarla', nf);
        } else if (nf && nuevas.includes(esperada) && !nf.classList.contains('hecha')) {
          fallo(ctx, 'la tarea no se ve como hecha', nf);
        }
      }
      restaurarBase();
      pinta();
      await espera(5);
    };

    const auditar = async (ctx, tablaNombre, solo) => {
      const filas = [...document.querySelectorAll('#cuerpo .item')].filter(it => {
        const k = it.dataset.k || '';
        if (!k || k.startsWith('enc') || it.classList.contains('es-extra')) return false;
        if (solo === 'bloque') { if (/^(arr|pas)/.test(k)) return false; }
        else if (solo === 'arr') { if (!k.startsWith('arr')) return false; }
        else if (solo === 'pas') { if (!k.startsWith('pas')) return false; }
        else if (solo && !k.startsWith(solo)) return false;
        return true;
      });
      r.pantallas.push({ ctx: ctx, filas: filas.length });
      for (const f of filas) {
        const actual = document.querySelector('#cuerpo .item[data-k="' + CSS.escape(f.dataset.k) + '"]') || f;
        if (!actual.isConnected) continue;
        if (!actual.querySelector('.caja')) {
          if (r.sinCaja.length < 40) r.sinCaja.push({ ctx: ctx, k: actual.dataset.k || '', t: textoFila(actual) });
          continue;
        }
        await probarFila(ctx, tablaNombre, actual);
      }
    };

    const abrirPlegables = async () => {
      for (let i = 0; i < 30; i++) {
        const c = [...document.querySelectorAll('#cuerpo h2.plega')]
          .find(h => ((h.querySelector('.flecha') || {}).textContent || '') === '▸');
        if (!c) break;
        c.click();
        await espera(5);
      }
    };

    /* deja la tarea pendiente aunque estuviera marcada, para poder probar
       «SIN HACER» y «pasadas» también cuando el día está ya hecho */
    const limpiarMarcaTarea = (f, k, pref) => {
      const base = f + '|' + pref + '|' + k;
      delete marcas[base];
      delete marcas[f + '|' + pref + '|ab:' + k];
      for (let j = 0; j < 30; j++) delete marcas[base + '.' + j];
      delete traslados[base];
    };
    const prepararSinHacer = (tabla, pre, pref) => {
      marcas = JSON.parse(JSON.stringify(snapM)); estados = JSON.parse(JSON.stringify(snapE));
      traslados = JSON.parse(JSON.stringify(snapT));
      let simplePendiente = false, simpleCandidato = null;
      for (let i = 1; i <= 7; i++) {
        const f = sumarDias(fechaSel, -i);
        if (f < ARRANQUE) continue;
        const lista = tabla[semanaDe(f)] || [];
        lista.forEach((t, idx) => {
          if (!t || t.aviso) return;
          const partes = t.partes || [];
          const k = pre + idx;
          if (partes.length) { limpiarMarcaTarea(f, k, pref); return; }
          const base = f + '|' + pref + '|' + k;
          if (!marcas[base] && !traslados[base]) simplePendiente = true;
          else if (!simpleCandidato) simpleCandidato = { f: f, k: k };
        });
      }
      if (!simplePendiente && simpleCandidato) limpiarMarcaTarea(simpleCandidato.f, simpleCandidato.k, pref);
      baseM = JSON.parse(JSON.stringify(marcas)); baseE = JSON.parse(JSON.stringify(estados));
      pinta();
    };
    const prepararPasadas = (tabla, pre, pref, tabDestino) => {
      marcas = JSON.parse(JSON.stringify(snapM)); estados = JSON.parse(JSON.stringify(snapE));
      traslados = JSON.parse(JSON.stringify(snapT));
      let conPartes = null, simple = null;
      for (let i = 1; i <= 7 && (!conPartes || !simple); i++) {
        const f = sumarDias(fechaSel, -i);
        if (f < ARRANQUE) continue;
        const lista = tabla[semanaDe(f)] || [];
        lista.forEach((t, idx) => {
          if (!t || t.aviso) return;
          const k = pre + idx;
          if ((t.partes || []).length) { if (!conPartes) conPartes = { f: f, k: k }; }
          else { if (!simple) simple = { f: f, k: k }; }
        });
      }
      [conPartes, simple].forEach(c => {
        if (!c) return;
        limpiarMarcaTarea(c.f, c.k, pref);
        traslados[c.f + '|' + pref + '|' + c.k] = { f: fechaSel, t: tabDestino };
      });
      baseM = JSON.parse(JSON.stringify(marcas)); baseE = JSON.parse(JSON.stringify(estados));
      pinta();
    };
    const probarPasadaCompleta = async (ctx) => {
      const k = Object.keys(PAS).find(x => (PAS[x].partes || []).length);
      if (!k) return;
      let fila = [...document.querySelectorAll('#cuerpo .item')].find(it => it.dataset.k === k);
      if (!fila) { fallo(ctx, 'no sale en pantalla la tarea pasada con partes'); return; }
      /* se busca por título y procedencia, no por data-k: al desaparecer la
         tarea, el índice «pas0» lo hereda la siguiente fila de la lista */
      const ref = { k: 'pas', titulo: textoFila(fila),
        extra: ((fila.querySelector('.venia') || {}).textContent) || '' };
      fila.querySelector('.caja').click();
      await espera(5);
      for (let n = 0; n < 30; n++) {
        const nf = filaActual(ref);
        if (!nf) break;
        const p = nf.querySelector('.parte:not(.hecha)');
        if (!p) break;
        p.click();
        await espera(5);
      }
      const sigue = filaActual(ref);
      if (sigue) fallo(ctx, 'la tarea pasada con partes sigue en «Pasadas a este día» con todas las partes hechas', sigue);
      else r.pasadasPartes++;
      restaurarBase();
      pinta();
      await espera(5);
    };

    /* ---------------------------------------------------- coordinación */
    for (let i = 0; i < 7; i++) {
      const f = sumarDias(DIA, -i);
      quien = { puesto: 'coordinacion', numero: 1, id: 'co1' }; prestado = '';
      tab = 'dia'; fechaSel = f; bloquesAbierto = {}; pinta();
      for (let bi = 0; bi < 2; bi++) {
        if (bi === 0 && i > 0) continue;   /* la rutina es la misma todos los días */
        bloquesAbierto.dia = String(bi); pinta();
        await auditar('coord-dia ' + f + ' bloque ' + bi, 'coord-dia', 'bloque');
      }
    }
    quien = { puesto: 'coordinacion', numero: 1, id: 'co1' }; prestado = '';
    tab = 'dia'; fechaSel = DIA; bloquesAbierto = {}; pinta();
    prepararSinHacer(DATOS.coordinacion.dia.porDia || {}, 'dd', 'co');
    await auditar('coord-dia SIN HACER', 'coord-dia', 'arr');
    restaurarTodo(); pinta();

    for (const pat of ['A', 'B']) {
      quien = { puesto: 'coordinacion', numero: 1, id: 'co1' }; prestado = '';
      tab = 'apertura'; patron = pat; fechaSel = DIA; bloquesAbierto = {}; pinta();
      const bl = (DATOS.coordinacion.apertura[pat] || {}).bloques || [];
      for (let bi = 0; bi < bl.length; bi++) {
        bloquesAbierto.apertura = String(bi); pinta();
        await auditar('coord-apertura ' + pat + ' bloque ' + bi, 'coord-dia', 'bloque');
      }
    }
    quien = { puesto: 'coordinacion', numero: 1, id: 'co1' }; prestado = '';
    tab = 'cierre'; fechaSel = DIA; bloquesAbierto = {}; pinta();
    for (let bi = 0; bi < (DATOS.coordinacion.cierre || []).length; bi++) {
      bloquesAbierto.cierre = String(bi); pinta();
      await auditar('coord-cierre bloque ' + bi, 'coord-dia', 'bloque');
    }

    /* ---------------------------------------------------- tienda */
    for (const tb of ['manana', 'tarde']) {
      for (let i = 0; i < 7; i++) {
        const f = sumarDias(DIA, -i);
        quien = { puesto: 'tienda', numero: 1, id: 'op1' }; prestado = '';
        tab = tb; fechaSel = f; bloquesAbierto = {}; pinta();
        for (let bi = 0; bi < 3; bi++) {
          if (bi !== 1 && i > 0) continue;   /* rutina y «antes de irse» no cambian */
          bloquesAbierto['tienda-' + tb] = String(bi); pinta();
          await auditar('tienda-' + tb + ' ' + f + ' bloque ' + bi, 'tienda-' + tb, 'bloque');
        }
        if (i === 0) {
          bloquesAbierto['tienda-' + tb] = ''; pinta();
          prepararSinHacer(DATOS.tienda[tb].porDia || {}, tb[0] + 'd', 'op');
          await auditar('tienda-' + tb + ' SIN HACER', 'tienda-' + tb, 'arr');
          restaurarTodo(); pinta();
        }
      }
    }
    quien = { puesto: 'tienda', numero: 1, id: 'op1' }; prestado = '';
    tab = 'cierre'; fechaSel = DIA; bloquesAbierto = {}; PLEGADOS = {}; pinta();
    await abrirPlegables();
    await auditar('tienda-cierre', 'tienda-tarde', 'bloque');
    PLEGADOS = Object.assign({}, orig.PLEGADOS);

    /* ---------------------------------------------------- Jefa */
    for (const w of ['LUN', 'MAR', 'MIE', 'SAB']) {
      const f = fechaConDia(w);
      quien = { puesto: 'gerencia', numero: 1, id: 'ge1' }; prestado = '';
      tab = 'general'; fechaSel = f; bloquesAbierto = {}; PLEGADOS = {}; pinta();
      await abrirPlegables();
      await auditar('gerencia ' + w + ' ' + f, 'coord-dia', 'bloque');
      PLEGADOS = Object.assign({}, orig.PLEGADOS);
    }

    /* un bloque NUEVO dado de alta para la Jefa en Actividades (gx) tiene
       que salir y tickearse igual que los de siempre */
    const extraAntes = DATOS.gerencia.extra;
    const ocultosAntes = DATOS.gerencia.ocultos;
    DATOS.gerencia.extra = (extraAntes || []).concat([{ nombre: 'Bloque nuevo de prueba', momento: 'Día',
      tareas: [{ t: 'Tarea nueva de prueba', partes: ['uno', 'dos'] }, { t: 'Otra tarea nueva de prueba' }] }]);
    if (DATOS.gerencia.ocultos) delete DATOS.gerencia.ocultos;
    const preNuevo = 'gx' + ((extraAntes || []).length) + '_';
    quien = { puesto: 'gerencia', numero: 1, id: 'ge1' }; prestado = '';
    tab = 'general'; fechaSel = fechaConDia('LUN'); bloquesAbierto = {}; PLEGADOS = {}; pinta();
    await abrirPlegables();
    if (![...document.querySelectorAll('#cuerpo .item')].some(it => (it.dataset.k || '').startsWith(preNuevo)))
      fallo('gerencia bloque nuevo', 'no sale un bloque nuevo dado de alta en Actividades');
    else await auditar('gerencia bloque nuevo de Actividades', 'coord-dia', preNuevo);
    DATOS.gerencia.extra = extraAntes;
    if (extraAntes === undefined) delete DATOS.gerencia.extra;
    if (ocultosAntes !== undefined) DATOS.gerencia.ocultos = ocultosAntes;
    PLEGADOS = Object.assign({}, orig.PLEGADOS);

    /* lo que la Jefa quita en Actividades («ocultos») no sale; lo demás sí */
    DATOS.gerencia.ocultos = { hoy: true };
    quien = { puesto: 'gerencia', numero: 1, id: 'ge1' }; prestado = '';
    tab = 'general'; fechaSel = fechaConDia('LUN'); bloquesAbierto = {}; PLEGADOS = {}; pinta();
    await abrirPlegables();
    if (document.querySelectorAll('#cuerpo .item[data-k^="gh"]').length)
      fallo('gerencia ocultos', 'salen tareas de un bloque que está oculto en Actividades');
    if (!document.querySelectorAll('#cuerpo .item[data-k^="ge"]').length)
      fallo('gerencia ocultos', 'al ocultar «Lo de cada día» se va también «Lo primero»');
    if (ocultosAntes !== undefined) DATOS.gerencia.ocultos = ocultosAntes;
    else delete DATOS.gerencia.ocultos;
    PLEGADOS = Object.assign({}, orig.PLEGADOS);

    /* los miércoles y Frutas Tito salen en su día aunque no haya ventanas abiertas */
    const ventOriginal = ventanasMes;
    ventanasMes = function(){
      return ['horas', 'asesoria', 'hipoteca', 'extracto'].map(k => ({ k: k, abierta: false, plazo: DIA, dias: 0 }));
    };
    quien = { puesto: 'gerencia', numero: 1, id: 'ge1' }; prestado = '';
    tab = 'general'; fechaSel = fechaConDia('MIE'); bloquesAbierto = {}; PLEGADOS = {}; pinta();
    await abrirPlegables();
    if (!document.querySelectorAll('#cuerpo .item[data-k^="gmi"]').length)
      fallo('gerencia sin ventanas', 'no salen las tareas de «Los miércoles» aunque no haya ventanas abiertas');
    quien = { puesto: 'gerencia', numero: 1, id: 'ge1' }; prestado = '';
    tab = 'general'; fechaSel = fechaConDia('LUN'); bloquesAbierto = {}; PLEGADOS = {}; pinta();
    await abrirPlegables();
    if (!document.querySelectorAll('#cuerpo .item[data-k^="gf"]').length)
      fallo('gerencia sin ventanas', 'no salen las tareas de «Frutas Tito» aunque no haya ventanas abiertas');
    ventanasMes = ventOriginal;
    PLEGADOS = Object.assign({}, orig.PLEGADOS);

    /* ---------------------------------------------------- hacer de otro puesto */
    /* un día con tareas propias en «Lo de hoy» de la mañana de tienda (hoy
       puede ser domingo y solo traer el aviso) */
    let fHacerTienda = DIA;
    for (let i = 0; i < 7; i++) {
      const c = sumarDias(DIA, -i);
      const lista = (DATOS.tienda.manana.porDia || {})[semanaDe(c)] || [];
      if (lista.some(t => t && !t.aviso)) { fHacerTienda = c; break; }
    }
    for (const q of [{ puesto: 'coordinacion', numero: 1, id: 'co1' }, { puesto: 'gerencia', numero: 1, id: 'ge1' }]) {
      quien = q; prestado = 'tienda'; tab = 'manana'; fechaSel = fHacerTienda; bloquesAbierto = {}; pinta();
      bloquesAbierto['tienda-manana'] = '1'; pinta();
      await auditar('hacer-de-tienda (' + q.puesto + ') bloque 1', 'tienda-manana', 'bloque');
      bloquesAbierto['tienda-manana'] = ''; pinta();
      prepararSinHacer(DATOS.tienda.manana.porDia || {}, 'md', 'op');
      await auditar('hacer-de-tienda (' + q.puesto + ') SIN HACER', 'tienda-manana', 'arr');
      restaurarTodo(); pinta();
    }
    quien = { puesto: 'gerencia', numero: 1, id: 'ge1' }; prestado = 'coordinacion';
    tab = 'dia'; fechaSel = DIA; bloquesAbierto = {}; pinta();
    bloquesAbierto.dia = '1'; pinta();
    await auditar('hacer-de-coordinacion (gerencia) bloque 1', 'coord-dia', 'bloque');
    bloquesAbierto.dia = ''; pinta();
    prepararSinHacer(DATOS.coordinacion.dia.porDia || {}, 'dd', 'co');
    await auditar('hacer-de-coordinacion (gerencia) SIN HACER', 'coord-dia', 'arr');
    restaurarTodo(); pinta();

    /* ---------------------------------------------------- pasadas a este día */
    quien = { puesto: 'coordinacion', numero: 1, id: 'co1' }; prestado = '';
    tab = 'dia'; fechaSel = DIA; bloquesAbierto = {}; pinta();
    prepararPasadas(DATOS.coordinacion.dia.porDia || {}, 'dd', 'co', 'dia');
    await auditar('coord-dia pasadas', 'coord-dia', 'pas');
    await probarPasadaCompleta('coord-dia pasadas');
    restaurarTodo(); pinta();

    for (const tb of ['manana', 'tarde']) {
      quien = { puesto: 'tienda', numero: 1, id: 'op1' }; prestado = '';
      tab = tb; fechaSel = DIA; bloquesAbierto = {}; pinta();
      prepararPasadas(DATOS.tienda[tb].porDia || {}, tb[0] + 'd', 'op', tb);
      await auditar('tienda-' + tb + ' pasadas', 'tienda-' + tb, 'pas');
      await probarPasadaCompleta('tienda-' + tb + ' pasadas');
      restaurarTodo(); pinta();
    }
    quien = { puesto: 'gerencia', numero: 1, id: 'ge1' }; prestado = 'tienda';
    tab = 'manana'; fechaSel = DIA; bloquesAbierto = {}; pinta();
    prepararPasadas(DATOS.tienda.manana.porDia || {}, 'md', 'op', 'manana');
    await auditar('hacer-de-tienda (gerencia) pasadas', 'tienda-manana', 'pas');
    await probarPasadaCompleta('hacer-de-tienda (gerencia) pasadas');
    restaurarTodo(); pinta();

    /* ---------------------------------------------------- dejar todo como estaba */
    restaurarTodo();
    quien = orig.quien; prestado = orig.prestado; tab = orig.tab; fechaSel = orig.fechaSel;
    patron = orig.patron;
    bloquesAbierto = Object.assign({}, orig.bloquesAbierto);
    PLEGADOS = Object.assign({}, orig.PLEGADOS);
    cargar = orig.cargar; programarEnvio = orig.programarEnvio;
    lanzarCascada = orig.lanzarCascada; apuntarEnRegistro = orig.apuntarEnRegistro;
    mandarEncargo = orig.mandarEncargo; enviarEstadoTarea = orig.enviarEstadoTarea;
    try { pinta(); } catch (e) {}
    r.errores = window.__errores || [];
    r.ok = true;
    return r;
  })()`);
  salida.actividades = actividades;
  if (actividades && actividades.errores && actividades.errores.length) {
    salida.errores = (salida.errores || []).concat(actividades.errores);
  }

  /* 6 · ¿ha escrito algo sin querer? el estado no debe haber cambiado */
  const antes = await fetch(PAGINA + 'api/estado').then(r => r.json());
  salida.versionEstado = antes.version;
  salida.notasServidor = antes.notas.length;
  salida.encargosServidor = antes.encargosFecha.length;
} catch (e) {
  salida.excepcion = String(e && e.message || e);
} finally {
  chrome.kill();
  try { fs.rmSync(PERFIL, { recursive: true, force: true }); } catch (e) { /* da igual */ }
}

console.log(JSON.stringify(salida, null, 1));

const fallos = [];
const mismo = (a, b) => Array.isArray(a) && Array.isArray(b) &&
  a.length === b.length && a.every(x => b.includes(x));
if (salida.excepcion) fallos.push('excepción: ' + salida.excepcion);
if (salida.versionEstado !== versionAntes) fallos.push('la prueba ha escrito en el estado');
if (salida.puertaPuesta !== true) fallos.push('la puerta con contraseña no sale');
if (salida.dosOpciones !== true) fallos.push('Notas no ofrece Personal y General');
if (salida.tresBotones !== true) fallos.push('faltan los botones Crear / Ver / Historico');
if (salida.pendientes !== salida.esperadoPendGeneral) {
  fallos.push(`Ver notas no trae las generales pendientes (${salida.pendientes} de ${salida.esperadoPendGeneral})`);
}
if (salida.conFechaDelante !== true) fallos.push('las notas no llevan la fecha delante');
if (salida.historicas !== salida.esperadoHistGeneral) {
  fallos.push(`el historico no trae las generales hechas (${salida.historicas} de ${salida.esperadoHistGeneral})`);
}
if (salida.historicoConFechas !== true) fallos.push('el historico no ensena las dos fechas');
if (salida.historicas > 0 && salida.deshacer !== true) fallos.push('el historico no deja deshacer');
if (salida.personalPendientes !== salida.esperadoPendPersonal) {
  fallos.push(`Ver notas no trae las personales pendientes (${salida.personalPendientes} de ${salida.esperadoPendPersonal})`);
}
if (salida.todasPersonales !== true) fallos.push('en Personal sale alguna que no es personal');
if (!salida.encargos || salida.encargos.error) fallos.push('encargos: ' + (salida.encargos && salida.encargos.error || 'no se pudo abrir'));
if (salida.encargos && salida.encargos.lineas !== 1) fallos.push('el formulario no empieza con un producto');
if (salida.encargos && salida.encargos.lineasConDos !== 2) fallos.push('«+ otro producto» no añade la segunda línea');
if (salida.encargos && salida.encargos.selectsConDos !== 2) fallos.push('faltan los desplegables de producto');
if (salida.encargos && salida.encargos.notas !== 2) fallos.push('falta la nota de cada producto');
if (salida.encargos && salida.encargos.hayObservacion !== true) fallos.push('falta la observación del encargo');
if (!salida.lunes || salida.lunes.cabecera !== true) fallos.push('el lunes de coordinación no sale');
/* el lunes de coordinación sale con sus tareas. Las tareas de verdad son las que
   la Jefa tiene en Actividades (pueden cambiar), así que se comprueba que el
   bloque existe y trae tareas, no unos nombres fijos (D-414) */
const lunesTrae = salida.lunes && salida.lunes.cabecera === true &&
  (/de [1-9][0-9]*$/.test((salida.lunes.cuantas || '').trim()) ||
   salida.lunes.tarea === true || salida.lunes.completo === true);
if (!lunesTrae) fallos.push('el lunes de coordinación no trae sus tareas');
if (salida.pan && salida.pan.toca) {
  if (salida.pan.hayAviso !== true) fallos.push('no sale el aviso del pedido del pan');
  if (salida.pan.parpadea !== true) fallos.push('el aviso del pan no parpadea');
  if (salida.pan.abreResumen !== true) fallos.push('el aviso del pan no abre el resumen');
  if (salida.pan.seCierra !== true) fallos.push('el resumen del pan no se cierra con «mas tarde»');
}
if (salida.borrar && salida.borrar.hayBoton) {
  if (salida.borrar.pregunta !== true) fallos.push('al borrar un encargo no pregunta');
  if (salida.borrar.noBorraSolo !== true) fallos.push('el encargo se borra sin confirmar');
  if (salida.borrar.seCierra !== true) fallos.push('el bocadillo de borrar no se cierra');
  if (salida.borrar.sinBorrar !== true) fallos.push('decir que no borra igualmente');
}
if (!salida.laboral || salida.laboral.hayBoton !== true) fallos.push('no sale el boton de la agenda');
if (!salida.laboral || (salida.laboral.filaDia || []).length !== 3) fallos.push('la fila del dia no trae sus tres botones');
if (!salida.laboral || salida.laboral.agendaDer !== true) fallos.push('la agenda no esta abajo a la derecha');
if (!salida.laboral || salida.laboral.agendaUltima !== true) fallos.push('la agenda no es el ultimo grupo del menu');
if (!salida.laboral || !(salida.laboral.casillas >= 28)) fallos.push('el calendario laboral no trae las casillas del mes');
if (!salida.laboral || salida.laboral.semanasBuenas !== true) fallos.push('el calendario laboral no numera las semanas');
if (!salida.laboral || !(salida.laboral.conTramo > 0)) fallos.push('el calendario laboral no trae el horario en el dia');
if (!salida.laboral || !(salida.laboral.colores > 0)) fallos.push('el calendario laboral no usa colores');
if (!salida.laboral || !([3, 4].includes(salida.laboral.leyenda))) fallos.push('la leyenda no trae sus tres colores (o cuatro con vacaciones)');
if (!salida.laboral || (salida.laboral.leyendaNombres || []).some(x => /Libre/.test(x))) fallos.push('sigue saliendo Libre en la leyenda');
if (!salida.laboral || !/Domingo/.test((salida.laboral.leyendaNombres || [])[2] || '')) fallos.push('falta «Domingo y festivo» en la leyenda');
if (!salida.laboral || (salida.laboral.leyendaNombres || []).length === 4 && !/Vacaciones/.test((salida.laboral.leyendaNombres || [])[3] || '')) fallos.push('la cuarta leyenda no es Vacaciones');
if (!salida.laboral || !salida.laboral.dia25 || salida.laboral.dia25.txt !== '25') fallos.push('el 25 de diciembre no esta limpio');
if (!salida.laboral || !/tipo-finde/.test((salida.laboral.dia25 || {}).clase || '')) fallos.push('el 25 de diciembre no lleva el color del festivo');
if (!salida.laboral || /Inmaculada/.test((salida.laboral.dia8 || {}).txt || '')) fallos.push('el nombre del festivo sigue dentro de la casilla');
if (!salida.laboral || !/8 de diciembre: Inmaculada/.test((salida.laboral.festivosDic || []).join(' '))) fallos.push('no sale la lista de festivos de diciembre');
if (!salida.laboral || !/1 de noviembre: Todos los Santos/.test((salida.laboral.festivosNov || []).join(' '))) fallos.push('no sale la lista de festivos de noviembre');
if (!salida.laboral || salida.laboral.cerrado25 !== true) fallos.push('el 25 de diciembre no cierra la tienda');
if (!salida.laboral || salida.laboral.cerrado1 !== true) fallos.push('el 1 de enero no cierra la tienda');
if (!salida.laboral || salida.laboral.abierto29 !== true) fallos.push('el 29 de diciembre sale cerrado y es un dia normal');
if (!salida.laboral || (salida.laboral.enero2027 || []).length !== 2) fallos.push('enero no trae sus dos festivos');
if (!salida.laboral || salida.laboral.veranoTarde !== '17:30–21:30') fallos.push('en verano la tarde de tienda no empieza a las 17:30');
if (!salida.laboral || salida.laboral.veranoDomingo !== '17:00–21:30') fallos.push('en verano el domingo por la tarde no es 17:00–21:30');
if (!salida.laboral || salida.laboral.veranoFestivo !== '17:00–21:30') fallos.push('en verano un festivo por la tarde no es 17:00–21:30');
if (!salida.laboral || salida.laboral.veranoManana !== '11:00–14:30') fallos.push('en verano la manana de tienda ha cambiado');
if (!salida.laboral || salida.laboral.veranoCoord !== '8:00–14:30') fallos.push('en verano coordinacion no entra a las 8');
if (!salida.laboral || salida.laboral.veranoCoordSabado !== '7:00–14:30') fallos.push('en verano el sabado de coordinacion ha cambiado');
if (!salida.laboral || salida.laboral.veranoSeptiembre !== '8:00–14:30') fallos.push('el 15 de septiembre no sigue en verano');
if (!salida.laboral || salida.laboral.finVerano !== '7:00–14:30') fallos.push('la segunda quincena de septiembre no vuelve a las 7');
if (!salida.laboral || salida.laboral.fueraVerano !== '17:00–21:30') fallos.push('fuera del verano la tarde de tienda ha cambiado');
if (!salida.laboral || salida.laboral.domingoTienda !== '9–15 · 17–21:30') fallos.push('el domingo de tienda no es 9:00-15:00 y 17:00-21:30');
if (!salida.laboral || salida.laboral.domingoVerano !== '9–15 · 17–21:30') fallos.push('el domingo de tienda en verano no es 9:00-15:00 y 17:00-21:30');
if (!salida.laboral || salida.laboral.sinHoras !== true) fallos.push('el calendario laboral sigue ensenando horas');
if (!salida.laboral || salida.laboral.arreglarEnganchado !== true) fallos.push('el cuadro de Para arreglar no esta enganchado');
if (!salida.laboral || salida.laboral.panHora !== 14) fallos.push('el pedido del pan no es a las 14');
if (!salida.laboral || salida.laboral.causasMayores !== true) fallos.push('falta el aviso de causas mayores');
if (!salida.laboral || salida.laboral.vacaciones !== true) fallos.push('falta el aviso de vacaciones de verano');
if (!salida.cascadas || salida.cascadas.hayExtra !== true) fallos.push('no sale la opcion Extra al crear una tarea');
if (!salida.cascadas || salida.cascadas.puestoPorDefecto !== 'coordinacion') fallos.push('la tarea nueva no viene por defecto al puesto de quien la escribe');
if (!salida.cascadas || salida.cascadas.hayEnCascada !== true) fallos.push('no sale la opcion En cascada al crear una tarea');
if (!salida.cascadas || salida.cascadas.sinSelectorEnExtra !== true) fallos.push('en modo Extra sale el desplegable de cascadas');
if (!salida.cascadas || salida.cascadas.haySelector !== true) fallos.push('en modo cascada no sale el desplegable');
if (!salida.cascadas || salida.cascadas.opciones !== salida.cascadas.cadenas) fallos.push('el desplegable no trae las mismas cascadas que el boton Cascadas');
if (!salida.cascadas || !(salida.cascadas.cargados > 0)) fallos.push('la cascada elegida no carga sus pasos');
if (!salida.cascadas || salida.cascadas.limpiaAlVolver !== true) fallos.push('al volver a Extra no se limpia la cascada');
if (!salida.jefa || !(salida.jefa.dias >= 6.9 && salida.jefa.dias <= 7.1)) fallos.push('la clave de la Jefa no dura una semana');
if (!salida.jefa || salida.jefa.abierta !== true) fallos.push('la Jefa no queda recordada en el dispositivo');
if (!salida.jefa || salida.jefa.caducada !== false) fallos.push('la clave de la Jefa no caduca');
if (!salida.lunes || salida.lunes.recuentoTienda !== true) fallos.push('tienda no tiene el Recuento Asador el lunes');
if (!salida.lunes || salida.lunes.guardarRecuento !== true) fallos.push('el Recuento Asador no se puede guardar desde tienda');
if (!salida.lunes || salida.lunes.vistoBueno === true) fallos.push('el Recuento Asador sigue pidiendo visto bueno');
if (!salida.lunes || salida.lunes.recuentoCoordinacion === true) fallos.push('coordinación sigue teniendo el Recuento Asador');
if (!salida.hacerDe || salida.hacerDe.coordinacionVeTienda !== true) fallos.push('coordinación no tiene «Hacer de Tienda»');
if (!salida.hacerDe || salida.hacerDe.hayBotonTienda !== true) fallos.push('no sale el botón de la mañana de tienda');
if (!salida.hacerDe || salida.hacerDe.abreTienda !== true) fallos.push('no se abre la mañana de tienda desde coordinación');
if (!salida.hacerDe || salida.hacerDe.avisoTienda !== true) fallos.push('no avisa de que estás en las tareas de tienda');
if (!salida.hacerDe || salida.hacerDe.jefaVeCoordinacion !== true) fallos.push('la Jefa no tiene «Hacer de Coordinación»');
if (!salida.hacerDe || salida.hacerDe.abreCoordinacion !== true) fallos.push('la Jefa no abre el día de coordinación');
if (!salida.hacerDe || salida.hacerDe.tiendaVeCoordinacion !== true) fallos.push('tienda no tiene «Hacer de Coordinación»');
if (!salida.hacerDe || salida.hacerDe.banda !== true) fallos.push('no sale la banda de «estás en las tareas de…»');
if (!salida.hacerDe || salida.hacerDe.marco !== true) fallos.push('la pantalla no se marca con el marco naranja');
if (!salida.hacerDe || salida.hacerDe.cabeceraMarca !== true) fallos.push('la cabecera no dice «TAREAS DE TIENDA»');
if (!salida.hacerDe || salida.hacerDe.botonSalir !== true) fallos.push('el botón de arriba no dice de dónde se sale');
/* 5c · las tareas de Actividades se tickean de verdad (D-417) */
if (!salida.actividades) {
  fallos.push('no se pudo ejecutar la prueba de tickeo de Actividades');
} else {
  const A = salida.actividades;
  if (A.ok !== true) fallos.push('la prueba de tickeo de Actividades no terminó');
  if ((A.fallos || []).length) {
    fallos.push('tareas de Actividades que no se tickean: ' +
      A.fallos.slice(0, 4).map(f => f.ctx + ' · ' + (f.t || f.k) + ': ' + f.motivo).join(' | '));
  }
  if ((A.sinCaja || []).length) {
    fallos.push('filas de tarea sin casilla: ' +
      A.sinCaja.slice(0, 4).map(f => f.ctx + ' · ' + (f.t || f.k)).join(' | '));
  }
  if (!(A.probados > 0)) fallos.push('la prueba de Actividades no ha probado ninguna tarea');
  if (!(A.pantallas || []).length) fallos.push('la prueba de Actividades no ha recorrido ninguna pantalla');
  if (A.hayPartes && !(A.conPartesReales > 0)) fallos.push('la prueba de Actividades no ha probado ninguna tarea con partes');
  if (A.hayPartesPorDia && !(A.arrPartes > 0)) fallos.push('no se ha comprobado ninguna tarea con partes en «SIN HACER»');
  if (A.hayPartesPorDia && !(A.pasadasPartes > 0)) fallos.push('no se ha comprobado una tarea pasada con partes');
}
if (salida.errores && salida.errores.length) fallos.push('errores JS: ' + salida.errores.join(' | '));

/* 5d · la pestaña «Turno» de la Jefa es la tabla semanal (D-418) */
const TJ = salida.turnosJefa || {};
if (TJ.excepcion) fallos.push('turno Jefa: ' + TJ.excepcion);
if (TJ.hayIframe !== true) fallos.push('la pestaña Turno de la Jefa no abre la tabla semanal');
if (TJ.ancho !== true) fallos.push('la pestaña Turno de la Jefa no aprovecha el ancho');
if (TJ.sinInfoVieja !== true) fallos.push('la pestaña Turno de la Jefa sigue enseñando la información antigua');
if (TJ.tablaDentro !== true) fallos.push('la tabla semanal no se pinta dentro de la app');
if (TJ.filas !== 5 || TJ.celdas !== 35 || TJ.dias !== 7) fallos.push('la tabla semanal no trae 5 filas x 7 dias (filas ' + TJ.filas + ', celdas ' + TJ.celdas + ', dias ' + TJ.dias + ')');
if (!/Semana 1/.test(TJ.cabeceraSemana || '') || TJ.totalSemana !== '96,00 h') fallos.push('la tabla semanal no abre en la Semana 1 con 96,00 h (' + TJ.cabeceraSemana + ' · ' + TJ.totalSemana + ')');
if (TJ.rotacion !== 5) fallos.push('la tabla semanal no trae los turnos de la semana');
const cabecerasTJ = (TJ.cabeceras || []).join(' | ');
if (!/ M /.test(' ' + cabecerasTJ + ' ') || !/ T /.test(' ' + cabecerasTJ + ' ') || !/DyF/.test(cabecerasTJ)) fallos.push('la tabla semanal no trae las columnas M / T / DyF (' + cabecerasTJ + ')');
if (!/Mañana/.test(TJ.leyenda || '') || !/DyF/.test(TJ.leyenda || '')) fallos.push('la tabla semanal no trae la leyenda de colores');
if (TJ.cabeceraDemoOculta !== true || TJ.notasDemoOcultas !== true) fallos.push('la tabla incrustada ensena la cabecera o las notas de la demo');
if (TJ.mismoAncho !== true) fallos.push('la tabla incrustada no se adapta al ancho del iframe');
const EJ = TJ.edicion || {};
if (EJ.editorAbierto !== true) fallos.push('tocar una casilla de la tabla de la Jefa no abre el editor');
if (EJ.iniAntes !== '17:30' || EJ.iniDespues !== '19:30') fallos.push('el atajo +2 h de la entrada no funciona (' + EJ.iniAntes + ' -> ' + EJ.iniDespues + ')');
if (EJ.editada !== true || !/19:30–21:30/.test(EJ.despues || '') || !/2,00 h/.test(EJ.despues || '')) fallos.push('la casilla editada no queda en 19:30–21:30 · 2,00 h (' + EJ.despues + ')');
if (EJ.total !== '94,00 h') fallos.push('la semana no baja a 94,00 h tras el cambio (' + EJ.total + ')');
if (!/5,00 h/.test(EJ.martes || '') || EJ.porPersonaOP3 !== '14,00 h') fallos.push('el martes no baja a 5,00 h o OP 3 no queda en 14,00 h (' + EJ.martes + ' / ' + EJ.porPersonaOP3 + ')');
if (EJ.guardado !== true) fallos.push('el cambio de la tabla no se guarda en localStorage');
if (!/17:30–21:30/.test(EJ.restaurada || '') || EJ.totalFinal !== '96,00 h' || EJ.sinEdiciones !== true) fallos.push('«Volver a datos de partida» no deja la tabla como estaba (' + EJ.restaurada + ' · ' + EJ.totalFinal + ')');
if (TJ.mismoIframe !== true) fallos.push('al repintar la pestaña se recarga la tabla y se pierde el estado');
if (TJ.generalCoord !== true || TJ.sinIframeCoord !== true || TJ.anchoFuera !== true) fallos.push('«El día» de tienda/coordinacion se ha roto o le ha salido la tabla');
if (TJ.generalJefaSinIframe !== true || TJ.generalJefaTareas !== true) fallos.push('«El día» de la Jefa no es su pantalla de siempre');
if ((TJ.errores || []).length) fallos.push('errores JS en Turno Jefa: ' + TJ.errores.join(' | '));

/* D-419 · los botones de nóminas de la pestaña «Turno» de la Jefa (encima de la tabla) */
const NM = TJ.nominas || {};
if (!NM.barra) fallos.push('Turno Jefa: no salen los botones de nóminas encima de la tabla');
if (NM.encimaDeLaTabla !== true || NM.fueraDelIframe !== true) fallos.push('Turno Jefa: los botones de nóminas no están encima de la tabla o están dentro del iframe');
if (NM.iframes !== 1) fallos.push('Turno Jefa: la pestaña debe tener un solo iframe (la tabla) y tiene ' + NM.iframes);
if (NM.botonExcel !== 'Crear Excel') fallos.push('Turno Jefa: el botón de Excel se llama "' + NM.botonExcel + '" y no «Crear Excel»');
if (NM.botonPdf !== 'PDF del mes') fallos.push('Turno Jefa: el botón de PDF se llama "' + NM.botonPdf + '" y no «PDF del mes»');
if ((NM.meses || []).join(',') !== 'junio,julio,agosto,septiembre,octubre') fallos.push('Turno Jefa: el selector de mes no trae los 5 meses (' + (NM.meses || []).join(',') + ')');
if ((NM.mesesTexto || []).join(' | ') !== 'Junio 2026 | Julio 2026 | Agosto 2026 | Septiembre 2026 | Octubre 2026') fallos.push('Turno Jefa: los meses del selector no son Junio–Octubre 2026 (' + (NM.mesesTexto || []).join(' | ') + ')');
if (!NM.meses || NM.meses.indexOf(NM.mesPorDefecto) < 0 || NM.mesPorDefecto !== NM.nominaMesDeSemana) fallos.push('Turno Jefa: el mes por defecto del PDF no es el de la semana (' + NM.mesPorDefecto + ' / ' + NM.nominaMesDeSemana + ')');
if (!(NM.excelTam > 40000) || NM.excelFirma !== 'PK') fallos.push('Turno Jefa: el Excel incrustado no es un xlsx válido (tamaño ' + NM.excelTam + ', firma ' + NM.excelFirma + ')');
for (const slug of ['junio', 'julio', 'agosto', 'septiembre', 'octubre']) {
  const p = (NM.pdfs || {})[slug] || {};
  if (!(p.tam > 50000) || p.firma !== '%PDF' || p.tipo !== 'application/pdf') fallos.push('Turno Jefa: el PDF incrustado de ' + slug + ' no es válido (tamaño ' + p.tam + ', firma ' + p.firma + ')');
}
const DESC = NM.descargas || [];
const dX = DESC[0] || {}, dP = DESC[1] || {};
if (DESC.length !== 2) fallos.push('Turno Jefa: los botones de nóminas no ofrecen las 2 descargas (Excel y PDF) (' + DESC.length + ')');
if (dX.nombre !== 'resumen-mensual-horas.xlsx' || dX.tam !== NM.excelTam) fallos.push('Turno Jefa: «Crear Excel» no descarga resumen-mensual-horas.xlsx (' + JSON.stringify(dX) + ')');
if (dP.nombre !== 'resumen-nominas-julio-2026.pdf' || dP.tam !== ((NM.pdfs || {}).julio || {}).tam || dP.tipo !== 'application/pdf') fallos.push('Turno Jefa: «PDF del mes» no descarga el PDF del mes elegido (' + JSON.stringify(dP) + ')');
if (!/PDF de Julio 2026 descargado/.test(NM.aviso || '')) fallos.push('Turno Jefa: el aviso tras el PDF no dice qué se ha descargado (' + NM.aviso + ')');

console.log(fallos.length ? '\n   FALLOS: ' + fallos.join(' | ') : '\n   TODO BIEN');
process.exit(fallos.length ? 1 : 0);

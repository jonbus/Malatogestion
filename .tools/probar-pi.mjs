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
if (salida.errores && salida.errores.length) fallos.push('errores JS: ' + salida.errores.join(' | '));

console.log(fallos.length ? '\n   FALLOS: ' + fallos.join(' | ') : '\n   TODO BIEN');
process.exit(fallos.length ? 1 : 0);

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
    const fmt2 = n => (Math.round((Number(n) + Number.EPSILON) * 100) / 100).toFixed(2).replace('.', ',');
    const numero = t => { const m = String(t == null ? '' : t).replace(',', '.').match(/-?\\d+(?:\\.\\d+)?/); return m ? Number(m[0]) : NaN; };
    const minutos = h => { const p = String(h || '').split(':').map(Number); return p.length === 2 && isFinite(p[0]) && isFinite(p[1]) ? p[0] * 60 + p[1] : NaN; };
    try {
      /* La tabla abre en la semana de HOY (no en la Semana 1) y el PDF propone el
         mes de esa semana. El test vale cualquier día: el número y el total se
         sacan del cuadrante, no de valores fijos. */
      const semanas = (DATOS.turnos && DATOS.turnos.cuadrante && DATOS.turnos.cuadrante.semanas) || [];
      const hoy = new Date(); hoy.setHours(0, 0, 0, 0);
      let idxActual = semanas.findIndex(s => {
        const p = String(s.inicio || '').split('-').map(Number);
        const ini = new Date(p[0], p[1] - 1, p[2]);
        const fin = new Date(p[0], p[1] - 1, p[2] + 6);
        return ini <= hoy && hoy <= fin;
      });
      if (idxActual < 0) idxActual = 0;
      const totalVisible = w => {
        const s = semanas[w];
        return s ? Math.round(((s.filas || []).filter(f => f.persona !== 'YO')
          .reduce((a, f) => a + (Number(f.total) || 0), 0) + Number.EPSILON) * 100) / 100 : 0;
      };
      /* Número de semana POR AÑO (D-423): la 1 es la semana que contiene el 1 de
         enero de su año. 29/12/2025 -> 1 · 28/12/2026 -> 53 · 04/01/2027 -> 2. */
      const numeroDeSemana = inicio => {
        const p = String(inicio || '').split('-').map(Number);
        const lunes = new Date(p[0], p[1] - 1, p[2], 12);
        const jueves = new Date(lunes); jueves.setDate(jueves.getDate() + 3);
        const anio = jueves.getFullYear();
        const uno = new Date(anio, 0, 1, 12);
        const lunesUno = new Date(uno); lunesUno.setDate(uno.getDate() - ((uno.getDay() + 6) % 7));
        return Math.round((lunes - lunesUno) / (7 * 86400000)) + 1;
      };
      const MESES_SLUG = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
                          'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
      const mesDeSemana = inicio => {
        const p = String(inicio || '').split('-').map(Number);
        const cuenta = {};
        for (let i = 0; i < 7; i++) { const m = new Date(p[0], p[1] - 1, p[2] + i).getMonth(); cuenta[m] = (cuenta[m] || 0) + 1; }
        let mejor = 0, max = -1;
        Object.keys(cuenta).forEach(k => { if (cuenta[k] > max) { max = cuenta[k]; mejor = Number(k); } });
        return MESES_SLUG[mejor] || '';
      };
      const sem = semanas[idxActual] || { inicio: '', id: '' };
      r.esperado = {
        idx: idxActual, inicio: sem.inicio, id: sem.id,
        numero: numeroDeSemana(sem.inicio),
        total: totalVisible(idxActual),
        totalTxt: fmt2(totalVisible(idxActual)) + ' h',
        totalSemana1: totalVisible(0),
        mes: mesDeSemana(sem.inicio)
      };
      /* un perfil nuevo no trae semana guardada; si la hubiera, la tabla abriría
         en la guardada y no en la de hoy: se limpia para probar la apertura normal */
      try { localStorage.removeItem('malato.turnos.diasA.v1'); } catch (e) {}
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
      r.rangoSemana = doc ? limpio((doc.querySelector('.semana-panel .tabla-cab .rango') || {}).textContent) : '';
      r.rotacion = doc ? doc.querySelectorAll('.semana-panel .rotacion .rchip').length : 0;
      r.cabeceras = doc ? [...doc.querySelectorAll('.semana-panel thead th.col-res')].map(x => limpio(x.textContent)) : [];
      r.leyenda = doc ? limpio((doc.querySelector('.leyenda') || {}).textContent) : '';
      r.cabeceraDemoOculta = doc ? (!doc.querySelector('.cab') || doc.defaultView.getComputedStyle(doc.querySelector('.cab')).display === 'none') : false;
      r.notasDemoOcultas = doc ? (!doc.querySelector('.notas') || doc.defaultView.getComputedStyle(doc.querySelector('.notas')).display === 'none') : false;
      r.mismoAncho = !!(doc && (doc.defaultView.matchMedia('(min-width:1120px)').matches === (marco.getBoundingClientRect().width >= 1120)));
      /* D-419 · los papeles de nóminas de la Jefa: botones «Crear Excel» y «PDF del mes»
         encima de la tabla, con el Excel y los 12 PDF incrustados. Los botones se pulsan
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
      N.mesEsperado = r.esperado.mes;
      N.nominaMesDeSemana = (typeof nominaMesDeSemana === 'function') ? nominaMesDeSemana() : '';
      const primeros = async (blob, n) => {
        if (!blob) return '';
        const ab = await blob.slice(0, n).arrayBuffer();
        return [...new Uint8Array(ab)].map(b => String.fromCharCode(b)).join('');
      };
      const ultimos = async (blob, n) => {
        if (!blob) return '';
        const ab = await blob.slice(-n).arrayBuffer();
        return [...new Uint8Array(ab)].map(b => String.fromCharCode(b)).join('');
      };
      const bx = (typeof nominaBlob === 'function') ? nominaBlob('nominas-xlsx-b64', 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet') : null;
      N.excelTam = bx ? bx.size : 0;
      N.excelFirma = await primeros(bx, 2);
      N.excelTipo = bx ? bx.type : '';
      N.pdfs = {};
      for (const slug of ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio',
                          'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre']) {
        const b = (typeof nominaBlob === 'function') ? nominaBlob('nomina-pdf-' + slug + '-b64', 'application/pdf') : null;
        N.pdfs[slug] = { tam: b ? b.size : 0, firma: await primeros(b, 4), cola: await ultimos(b, 64), tipo: b ? b.type : '' };
      }
      const descargaOriginal = window.descargarArchivo;
      const capturas = [];
      const slugPrueba = (N.mesPorDefecto === 'julio') ? 'marzo' : 'julio';
      N.slugPrueba = slugPrueba;
      N.etiquetaPrueba = (() => {
        try { return (NOMINA_MESES.find(x => x[0] === slugPrueba) || [])[1] || ''; } catch (e) { return ''; }
      })();
      try {
        window.descargarArchivo = (blob, nombre) => { capturas.push({ nombre, tam: blob ? blob.size : 0, tipo: blob ? blob.type : '' }); };
        if (bExcel) bExcel.click();
        if (selMes) { selMes.value = slugPrueba; selMes.dispatchEvent(new Event('change', { bubbles: true })); }
        if (bPdf) bPdf.click();
        await espera(150);
      } finally { window.descargarArchivo = descargaOriginal; }
      N.descargas = capturas.slice();
      N.aviso = limpio((document.getElementById('nomina-aviso') || {}).textContent);
      r.nominas = N;

      /* D-423 · numeración de semanas POR AÑO en todo lo que usa el selector y la
         cabecera de la tabla anual: 2026 acaba en la 53 y 2027 sigue en la 2. */
      const opt = [...doc.querySelectorAll('#sel-semana option')].map(o => ({ i: Number(o.value), t: limpio(o.textContent) }));
      const malas = [];
      for (const o of opt) {
        const s = semanas[o.i];
        if (!s) continue;
        const esperado = 'Semana ' + numeroDeSemana(s.inicio) + ' · ' + s.id.replace('-', ' – ');
        if (o.t !== esperado) malas.push(o.t + ' (esperaba «' + esperado + '»)');
      }
      r.semanasTotal = opt.length;
      r.semanasMal = malas.slice(0, 10);
      r.semanasMalCuenta = malas.length;
      r.semana54 = opt.filter(o => /^Semana 54\\b/.test(o.t)).map(o => o.t);
      r.sem2026 = (opt.find(o => semanas[o.i] && semanas[o.i].inicio === '2026-12-28') || {}).t || '';
      r.sem2027 = (opt.find(o => semanas[o.i] && semanas[o.i].inicio === '2027-01-04') || {}).t || '';
      r.primeraOpcion = (opt[0] || {}).t || '';
      r.ultimaOpcion = (opt[opt.length - 1] || {}).t || '';
      /* ir a la semana del 4/1/2027 y comprobar cabecera y total en pantalla */
      const idx27 = semanas.findIndex(s => s.inicio === '2027-01-04');
      r.ene2027 = { idx: idx27, numero: numeroDeSemana('2027-01-04'), totalTxt: fmt2(totalVisible(idx27)) + ' h' };
      const selS = doc.querySelector('#sel-semana');
      if (selS && idx27 >= 0) {
        selS.value = String(idx27);
        selS.dispatchEvent(new Event('change', { bubbles: true }));
        await espera(450);
        r.ene2027Cabecera = limpio((doc.querySelector('.semana-panel .tabla-cab h2') || {}).textContent);
        r.ene2027Total = limpio((doc.querySelector('#total-semana') || {}).textContent);
        r.ene2027Rango = limpio((doc.querySelector('.semana-panel .tabla-cab .rango') || {}).textContent);
        /* volver a la semana de hoy para editar una casilla que se ve */
        const selV = doc.querySelector('#sel-semana');
        if (selV) { selV.value = String(idxActual); selV.dispatchEvent(new Event('change', { bubbles: true })); await espera(450); }
        r.cabeceraTrasVolver = limpio((doc.querySelector('.semana-panel .tabla-cab h2') || {}).textContent);
      }

      /* editar una casilla REAL de la semana visible: la primera con turno y más
         de 2 h (el atajo +2 h en la entrada le quita 2 h al día y a la semana) */
      const E = {};
      if (doc) {
        const win = marco.contentWindow;
        const horasDeCelda = c => {
          if (!c) return NaN;
          const h = c.querySelector('.horas');
          return h ? numero(h.textContent) : NaN;
        };
        const celdas = [...doc.querySelectorAll('.semana-panel .celda')];
        const elegida = celdas.find(c => {
          if (!c.querySelector('.horario') || c.querySelector('.et-fest')) return false;
          const h = horasDeCelda(c);
          return isFinite(h) && h > 2;
        });
        E.encontrada = !!elegida;
        if (elegida) {
          const leerTabla = () => {
            const pieDia = doc.querySelectorAll('.semana-panel tfoot td.dia-tot')[E.di];
            const fila = doc.querySelector('.semana-panel tbody tr[data-pi="' + E.pi + '"]');
            return {
              total: numero((doc.querySelector('#total-semana') || {}).textContent),
              dia: numero(pieDia ? (pieDia.querySelector('.dia-h') || pieDia).textContent : ''),
              persona: numero(fila ? (fila.querySelector('td.c-tot') || {}).textContent : '')
            };
          };
          const celdaDe = () => doc.querySelector('.semana-panel .celda[data-pi="' + E.pi + '"][data-di="' + E.di + '"]');
          E.pi = Number(elegida.dataset.pi);
          E.di = Number(elegida.dataset.di);
          E.persona = elegida.dataset.persona || '';
          E.antes = limpio(elegida.textContent);
          E.horasAntes = horasDeCelda(elegida);
          const t0 = leerTabla();
          E.totalSemanaAntes = t0.total;
          E.diaAntes = t0.dia;
          E.porPersonaAntes = t0.persona;
          elegida.click();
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
          await espera(700);
          const celda2 = celdaDe();
          E.despues = celda2 ? limpio(celda2.textContent) : '';
          E.horasDespues = horasDeCelda(celda2);
          E.editada = !!(celda2 && celda2.classList.contains('editada'));
          E.conLapiz = !!(celda2 && /✎/.test(celda2.textContent || ''));
          const t1 = leerTabla();
          E.total = t1.total;
          E.dia = t1.dia;
          E.porPersona = t1.persona;
          /* guardado en localStorage: la celda editada tiene que estar dentro de
             «ediciones» de la semana visible, con la nueva entrada y sus horas */
          E.guardado = false;
          E.semanaGuardada = null;
          try {
            const d = JSON.parse(win.localStorage.getItem('malato.turnos.diasA.v1') || '{}');
            E.semanaGuardada = d.semana;
            const cel = d.ediciones && d.ediciones[sem.id] && d.ediciones[sem.id][E.persona] && d.ediciones[sem.id][E.persona][E.di];
            E.guardado = !!(cel && cel.tramos && cel.tramos[0] && cel.tramos[0].ini === E.iniDespues &&
                            Math.abs((Number(cel.horas) || 0) - (E.horasAntes - 2)) < 0.01);
            E.guardia = cel || null;
          } catch (e) { E.guardado = false; }
          /* «Volver a datos de partida»: borra las ediciones y vuelve a la semana 1 */
          const reset = doc.querySelector('#btn-reset');
          if (reset) { reset.click(); await espera(350); }
          const si = doc.querySelector('#conf-si');
          if (si) { si.click(); await espera(700); }
          E.cabeceraReset = limpio((doc.querySelector('.semana-panel .tabla-cab h2') || {}).textContent);
          E.totalReset = numero((doc.querySelector('#total-semana') || {}).textContent);
          E.sinEdiciones = false;
          try {
            const d2 = JSON.parse(win.localStorage.getItem('malato.turnos.diasA.v1') || '{}');
            E.sinEdiciones = Object.keys(d2.ediciones || {}).length === 0;
            E.semanaReset = d2.semana;
          } catch (e) { E.sinEdiciones = false; }
          /* volver a la semana de hoy: la casilla está como al principio */
          const sel2 = doc.querySelector('#sel-semana');
          if (sel2) { sel2.value = String(idxActual); sel2.dispatchEvent(new Event('change', { bubbles: true })); await espera(450); }
          const celda3 = celdaDe();
          E.restaurada = celda3 ? limpio(celda3.textContent) : '';
          E.restauradaEditada = !!(celda3 && celda3.classList.contains('editada'));
          const t3 = leerTabla();
          E.totalFinal = t3.total;
          E.diaFinal = t3.dia;
          E.porPersonaFinal = t3.persona;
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
      if (ref.panel && (origen || ref.nPartes === 0)) {
        /* SIN HACER, «pasadas» y el Recuento Asador: la casilla despliega la lista
           (las partes se marcan una a una; el recuento abre su pantalla). Se
           comprueba que se abre y que la primera parte se marca (o se destica si
           ya estaba hecha en los datos reales). */
        const esperadaAb = origen
          ? (origen.f + '|' + pref + '|ab:' + origen.kk)
          : (fechaSel + '|' + pref + '|ab:' + k);
        if (!nuevas.includes(esperadaAb) && !(esperadaAb in antes)) {   /* ya abierta en datos reales: el clic la cierra, vale */
          fallo(ctx, 'la casilla de una tarea con partes no la abre; esperaba ' + esperadaAb + ' y salió ' + JSON.stringify(nuevas), fila);
        } else if (nuevas.includes(esperadaAb)) {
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
      } else if (ref.panel) {
        /* Tarea madre NORMAL (Actividades): su casilla marca o desmarca TODAS sus
           partes — es el comportamiento de la app desde el commit 6580219; antes
           abría la lista. Se adapta el test sin quitar cobertura: se comprueba
           que marca todas, que la madre queda hecha y que la lista de partes se
           despliega tocando la propia tarea y su primera parte se tickea. */
        const baseK = fechaSel + '|' + pref + '|' + k;
        const claves = [];
        for (let j = 0; j < ref.nPartes; j++) claves.push(baseK + '.' + j);
        const todasAntes = claves.length > 0 && claves.every(x => x in antes);
        fila.querySelector('.caja').click();
        await espera(5);
        if (todasAntes) {
          /* ya estaba entera hecha en los datos reales: el clic la destica entera */
          const quedan = claves.filter(x => x in marcas);
          if (quedan.length) fallo(ctx, 'la casilla de la tarea madre no desmarca todas sus partes; quedan ' + JSON.stringify(quedan), fila);
        } else {
          const faltan = claves.filter(x => !(x in marcas));
          if (faltan.length) fallo(ctx, 'la casilla de la tarea madre no marca todas sus partes; faltan ' + JSON.stringify(faltan) + ' y salió ' + JSON.stringify(nuevas), fila);
          else {
            const nf = filaActual(ref);
            if (!nf) fallo(ctx, 'la fila desaparece al marcar todas sus partes', fila);
            else if (!nf.classList.contains('hecha')) fallo(ctx, 'la tarea madre no queda hecha con todas sus partes marcadas', nf);
            else {
              const caja = nf.querySelector('.caja');
              if (caja && caja.classList.contains('parcial')) fallo(ctx, 'la casilla de la tarea madre queda a medias con todas las partes hechas', nf);
            }
          }
        }
        /* la lista de partes se abre tocando la tarea (no la casilla), y su primera parte se tickea */
        restaurarBase();
        pinta();
        await espera(5);
        let nf = filaActual(ref);
        if (nf && !nf.classList.contains('abierta')) {
          const txt = nf.querySelector('.txt b') || nf.querySelector('.txt');
          if (txt) { txt.click(); await espera(5); }
          nf = filaActual(ref);
        }
        if (!nf || !nf.classList.contains('abierta')) fallo(ctx, 'tocar la tarea con partes no despliega sus partes', nf || fila);
        else {
          const pn = nf.querySelector('.partes');
          if (pn && getComputedStyle(pn).display === 'none') fallo(ctx, 'las partes siguen ocultas', nf);
          if (ref.nPartes) {
            const p = nf.querySelector('.parte');
            if (!p) fallo(ctx, 'no hay ninguna parte que pulsar', nf);
            else {
              const antes2 = JSON.parse(JSON.stringify(marcas || {}));
              const parteK = baseK + '.0';
              p.click();
              await espera(5);
              const nuevas2 = Object.keys(marcas).filter(x => !(x in antes2));
              if (parteK in antes2) {   /* ya hecha en datos reales: el clic la destica */
                if (parteK in marcas) fallo(ctx, 'pulsar la primera parte ya hecha no la destica (' + parteK + ')', nf);
              } else if (!nuevas2.includes(parteK)) {
                fallo(ctx, 'pulsar la primera parte no marca ' + parteK + '; salió ' + JSON.stringify(nuevas2), nf);
              } else {
                const nf2 = filaActual(ref);
                const p2 = nf2 && nf2.querySelector('.parte');
                if (p2 && !p2.classList.contains('hecha')) fallo(ctx, 'la parte no se ve como hecha', nf2);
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

  /* 6b · Retirados/Caducados (D-424): dos pestañas, alta con foto comprimida,
     listado activo, permisos, filtros, editar y archivar (que borra la foto).
     TODO lo que se crea se borra al final (con /api/retirado-borrar) para
     dejar el estado como estaba. */
  const retAntes = await fetch(PAGINA + 'api/estado').then(r => r.json());
  salida.retiradosAntes = (retAntes.retirados || []).length;
  const retirados = await evaluar(`(async () => {
    const r = {};
    const espera = ms => new Promise(ok => setTimeout(ok, ms));
    const cuerpo = () => document.getElementById('cuerpo');
    const boton = (re, raiz) => [...(raiz || document.querySelectorAll('#cuerpo button'))]
        .find(b => re.test((b.textContent || '').replace(/\\s+/g, ' ').trim()));
    const esperarA = async (fn, ms) => {
      const tope = Date.now() + (ms || 6000);
      while(Date.now() < tope){
        try{ const v = fn(); if(v) return v; }catch(e){}
        await espera(120);
      }
      return null;
    };
    const creados = [];
    r.creados = creados;
    try{
      document.getElementById('login').hidden = true;
      document.getElementById('app').hidden = false;
      await cargar();
      r.dia = DIA;
      r.enApi = (retirados || []).length;

      /* el botón en el menú de las tres: en la fila de arriba, en 3 columnas
         (Agenda · Registro de panes + Retirados/Caducados · Tareas/Notas/Novedades) */
      r.menu = {};
      for(const q of [{puesto:'tienda',numero:1,id:'op1'},
                      {puesto:'coordinacion',numero:1,id:'co1'},
                      {puesto:'gerencia',numero:1,id:'ge1'}]){
        quien = q; prestado = ''; tab = 'menu'; fechaSel = DIA;
        retEmpezarAlta(); pintaTabs(); pinta(); await espera(250);
        const b = boton(/^Retirados\\/?Caducados$/);
        const fila = document.querySelector('#cuerpo .mn-fila');
        const cols = fila ? [...fila.children] : [];
        const texto = i => (cols[i] ? (cols[i].textContent || '') : '');
        r.menu[q.puesto] = {
          hayBoton: !!b,
          onclick: b ? (b.getAttribute('onclick') || '') : '',
          esBoton: !!(b && b.tagName === 'BUTTON'),
          tresColumnas: cols.length === 3,
          col1Agenda: /Agenda/.test(texto(0)),
          col2Panes: /Registro de panes/.test(texto(1)),
          col2Retirados: /Retirados\\/?Caducados/.test(texto(1)),
          col3Extra: /Tareas/.test(texto(2)),
          col3Notas: /Notas/.test(texto(2)),
          col3Novedades: /Novedades/.test(texto(2)),
          /* la Agenda, arriba a la izquierda y con su fecha (no el Calendario laboral de abajo) */
          agendaConFecha: !!(cols[0] && cols[0].querySelector('.mn-fecha')) &&
            /(^|\\s)mn-agenda(\\s|$)/.test((cols[0] && cols[0].className) || ''),
          laboralAbajo: (() => {
            const abajo = document.querySelector('#cuerpo .mn-abajo');
            return !!(abajo && /Calendario laboral/.test(abajo.textContent || ''));
          })(),
          restoJefa: q.puesto === 'gerencia'
            ? ['Actividades','Informes','Historial'].every(t => cuerpo().innerHTML.includes(t))
            : true,
          hacerDe: cuerpo().innerHTML.includes('Hacer de ')
        };
      }

      /* como tienda: se pulsa el botón y se abre la pantalla, con «Nueva alta» activa */
      quien = {puesto:'tienda',numero:1,id:'op1'}; prestado = ''; tab = 'menu'; fechaSel = DIA;
      retEmpezarAlta(); pintaTabs(); pinta(); await espera(250);
      const bRet = boton(/^Retirados\\/?Caducados$/);
      if(bRet) bRet.click();
      await espera(400);
      r.abre = tab === 'retirados';
      r.sub = (document.getElementById('sub').textContent || '');
      r.subBien = /Retirados\\/Caducados · /.test(r.sub);
      r.volverMenu = [...document.querySelectorAll('#tabs .tab')]
        .some(x => /◀ Menú/.test(x.textContent || ''));
      r.tabs = !!document.getElementById('ret-tab-alta') && !!document.getElementById('ret-tab-listado');
      r.tabAltaActiva = (() => {
        const a = document.getElementById('ret-tab-alta'), l = document.getElementById('ret-tab-listado');
        return !!(a && l && /activo/.test(a.className) && a.getAttribute('aria-selected') === 'true' &&
                  !/activo/.test(l.className) && l.getAttribute('aria-selected') === 'false');
      })();
      r.tabTextos = [document.getElementById('ret-tab-alta'), document.getElementById('ret-tab-listado')]
        .map(x => x ? (x.textContent || '').replace(/\\s+/g, ' ').trim() : '');
      r.formVisible = !!document.getElementById('ret-form') && !!document.getElementById('ret-producto') &&
        !!document.getElementById('ret-ci') && !!document.getElementById('ret-cantidad') &&
        !!document.getElementById('ret-motivo') && !!document.getElementById('ret-obs') &&
        !!document.getElementById('ret-proveedor') && !!document.getElementById('ret-coste') &&
        !!document.getElementById('ret-foto');
      /* D-427: Proveedor y Coste unitario, debajo de Observaciones y antes de la foto */
      r.camposNuevos = (() => {
        const obs = document.getElementById('ret-obs'), prov = document.getElementById('ret-proveedor'),
              coste = document.getElementById('ret-coste'), foto = document.getElementById('ret-foto');
        if(!obs || !prov || !coste || !foto) return null;
        const desp = (a, b) => !!(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING);
        return {
          proveedor: prov.tagName === 'INPUT' && prov.getAttribute('type') === 'text' &&
            prov.getAttribute('maxlength') === '60',
          coste: coste.tagName === 'INPUT' && (coste.getAttribute('inputmode') || '') === 'decimal',
          debajoDeObs: desp(obs, prov) && desp(obs, coste),
          encimaDeFoto: desp(prov, foto) && desp(coste, foto),
          etiquetas: /Proveedor/.test((prov.closest('.ret-campo') || {}).textContent || '') &&
            /Coste unitario/.test((coste.closest('.ret-campo') || {}).textContent || '')
        };
      })();
      r.fotoInput = (() => {
        const i = document.getElementById('ret-foto');
        return i ? { accept: i.getAttribute('accept') || '', capture: i.getAttribute('capture') || '',
                     type: i.getAttribute('type') || '' } : null;
      })();
      r.opcionesMotivo = [...document.querySelectorAll('#ret-motivo option')]
        .map(x => x.value + ':' + (x.textContent || '').trim());
      r.destinos = [...document.querySelectorAll('#ret-form .ret-dest')]
        .map(x => (x.getAttribute('data-dest') || '') + ':' + (x.textContent || '').trim());
      r.filtrosTienda = !document.getElementById('ret-filtros');
      r.listaEnAlta = !document.querySelector('#cuerpo .ret-reg');

      /* rellenar el formulario por DOM, como lo haría una persona */
      const poner = (id, v) => {
        const el = document.getElementById(id);
        if(!el) return false;
        el.value = v;
        el.dispatchEvent(new Event('input', {bubbles:true}));
        el.dispatchEvent(new Event('change', {bubbles:true}));
        return true;
      };
      const producto = 'PRUEBA retirado ' + Date.now() + '-' + Math.floor(Math.random() * 1000);
      r.productoPrueba = producto;
      r.relleno = poner('ret-producto', producto) && poner('ret-ci', 'PRUEBA-CI-01933') &&
        poner('ret-cantidad', '2,5') && poner('ret-obs', 'Prueba automática: se borra al terminar') &&
        poner('ret-proveedor', 'Zuaza') && poner('ret-coste', '1,50');
      const selMotivo = document.getElementById('ret-motivo');
      if(selMotivo){ selMotivo.value = 'roto'; selMotivo.dispatchEvent(new Event('change', {bubbles:true})); }
      const bDest = document.querySelector('#ret-form [data-dest="fregadera"]');
      if(bDest) bDest.click();
      await espera(300);
      r.destinoMarcado = !!document.querySelector('#ret-form .ret-dest.on[data-dest="fregadera"]');
      r.valoresTrasRepintar = {
        producto: (document.getElementById('ret-producto') || {}).value || '',
        ci: (document.getElementById('ret-ci') || {}).value || '',
        cantidad: (document.getElementById('ret-cantidad') || {}).value || '',
        motivo: (document.getElementById('ret-motivo') || {}).value || '',
        obs: (document.getElementById('ret-obs') || {}).value || '',
        proveedor: (document.getElementById('ret-proveedor') || {}).value || '',
        coste: (document.getElementById('ret-coste') || {}).value || ''
      };
      /* la foto: se inyecta una imagen pequeña en el input de fichero, como si
         se hubiera hecho con la cámara. La app la comprime con canvas a JPEG. */
      const fotoOk = await (async () => {
        /* una foto GRANDE (1600x1200): así se comprueba que la app la baja a
           ~1000 px de lado mayor y la convierte en JPEG antes de guardarla */
        const cv = document.createElement('canvas');
        cv.width = 1600; cv.height = 1200;
        const ctx = cv.getContext('2d');
        ctx.fillStyle = '#2E9E4B'; ctx.fillRect(0, 0, 1600, 1200);
        ctx.fillStyle = '#fff'; ctx.fillRect(200, 200, 1200, 800);
        ctx.fillStyle = '#C62828'; ctx.font = 'bold 160px sans-serif';
        ctx.fillText('PRUEBA', 470, 700);
        const blob = await new Promise(ok => cv.toBlob(ok, 'image/png'));
        if(!blob) return false;
        const file = new File([blob], 'prueba.png', {type: 'image/png'});
        const dt = new DataTransfer();
        dt.items.add(file);
        const inp = document.getElementById('ret-foto');
        if(!inp) return false;
        inp.files = dt.files;
        inp.dispatchEvent(new Event('change', {bubbles:true}));
        return await esperarA(() => {
          const img = document.getElementById('ret-foto-prev');
          return (typeof retFoto === 'string' && retFoto.indexOf('data:image/jpeg;base64,') === 0 &&
            img && img.complete && img.naturalWidth > 0) ? retFoto : null;
        }, 8000);
      })();
      r.fotoComprimida = typeof fotoOk === 'string' && fotoOk.indexOf('data:image/jpeg;base64,') === 0;
      r.fotoPequena = r.fotoComprimida && fotoOk.length < 400 * 1024;
      r.fotoPreview = !!document.getElementById('ret-foto-prev');
      r.fotoLado = (() => {
        const img = document.getElementById('ret-foto-prev');
        return img ? [img.naturalWidth || 0, img.naturalHeight || 0] : [0, 0];
      })();
      r.botonQuitarFoto = !!document.getElementById('ret-quitar-foto');
      const guardar = document.getElementById('ret-guardar');
      r.botonGuardar = guardar ? (guardar.textContent || '').trim() : '';
      if(guardar) guardar.click();
      /* esperar a que el alta llegue al servidor y la app se repinte con el listado */
      const nuevo = await esperarA(() => (retirados || []).find(x => x.producto === producto), 8000);
      if(nuevo){ creados.push(nuevo.id); r.idPrueba = nuevo.id; }
      r.creado = !!nuevo;
      r.servidor = nuevo ? { id: nuevo.id, producto: nuevo.producto, ci: nuevo.ci,
        cantidad: nuevo.cantidad, motivo: nuevo.motivo, destino: nuevo.destino, obs: nuevo.obs,
        proveedor: nuevo.proveedor, costeUnitario: nuevo.costeUnitario,
        quien: nuevo.quien, fecha: nuevo.fecha, hora: nuevo.hora, archivado: nuevo.archivado,
        fotoTipo: typeof nuevo.foto === 'string' ? nuevo.foto.slice(0, 23) : null,
        fotoLen: typeof nuevo.foto === 'string' ? nuevo.foto.length : 0 } : null;
      const idP = nuevo ? nuevo.id : '';
      await esperarA(() => document.querySelector('#cuerpo .ret-reg[data-id="' + idP + '"]'), 5000);
      await espera(300);
      const filaMia = () => document.querySelector('#cuerpo .ret-reg[data-id="' + idP + '"]');
      const textoFila = () => { const f = filaMia(); return f ? (f.textContent || '').replace(/\\s+/g, ' ').trim() : ''; };
      /* tras guardar: «Listado activo», con el nuevo arriba y su motivo/destino */
      r.trasGuardar = {
        pestanaListado: !!document.getElementById('ret-tab-listado') &&
          /activo/.test(document.getElementById('ret-tab-listado').className),
        pestanaAltaInactiva: !!document.getElementById('ret-tab-alta') &&
          !/activo/.test(document.getElementById('ret-tab-alta').className),
        formCerrado: !document.getElementById('ret-form'),
        fila: !!filaMia(),
        primeraFila: (() => { const f = document.querySelector('#cuerpo .ret-reg'); return f ? f.getAttribute('data-id') : ''; })(),
        textoFila: textoFila(),
        chipMotivo: (() => { const f = filaMia(); const c = f ? f.querySelector('.ret-chip.roto') : null; return c ? (c.textContent || '').trim() : ''; })(),
        chipDestino: (() => { const f = filaMia(); const c = f ? f.querySelector('.ret-chip.dest') : null; return c ? (c.textContent || '').trim() : ''; })(),
        meta: (() => { const f = filaMia(); const m = f ? f.querySelector('.ret-meta') : null; return m ? (m.textContent || '').trim() : ''; })(),
        cantidad: (() => { const f = filaMia(); const c = f ? f.querySelector('.ret-cant') : null; return c ? (c.textContent || '').trim() : ''; })(),
        proveedor: (() => { const f = filaMia(); const p = f ? f.querySelector('.ret-prov') : null; return p ? (p.textContent || '').replace(/\\s+/g, ' ').trim() : ''; })(),
        coste: (() => { const f = filaMia(); const c = f ? f.querySelector('.ret-coste') : null; return c ? (c.textContent || '').replace(/\\s+/g, ' ').trim() : ''; })(),
        fotoMini: !!document.querySelector('#cuerpo .ret-reg[data-id="' + idP + '"] .ret-foto-thumb'),
        fotoSrc: (() => { const im = document.querySelector('#cuerpo .ret-reg[data-id="' + idP + '"] .ret-foto-thumb'); return im ? String(im.getAttribute('src') || '').slice(0, 23) : ''; })(),
        botonTabs: !!document.getElementById('ret-tab-listado')
      };
      /* la foto se ve al pulsar la miniatura */
      const mini = document.querySelector('#cuerpo .ret-reg[data-id="' + idP + '"] .ret-foto-btn');
      if(mini){ mini.click(); await espera(350); }
      r.fotoSeVe = (() => {
        const v = document.querySelector('#cuerpo .ret-foto-ver img');
        return !!(v && String(v.getAttribute('src') || '').indexOf('data:image/jpeg;base64,') === 0);
      })();
      /* tienda: ni Editar ni Archivar ni Borrar, y sin filtros de gestión */
      r.op1SinBotones = !boton(/Editar/) && !boton(/Archivar/) && !boton(/Borrar/) &&
        !document.querySelector('#cuerpo .ret-acc');
      r.op1SinFiltros = !document.getElementById('ret-filtros');
      r.op1SinEditarEnFila = !/Editar|Archivar|Borrar/.test(textoFila());
      /* el formulario de alta vuelve vacío */
      const bAlta2 = document.getElementById('ret-tab-alta');
      if(bAlta2) bAlta2.click();
      await espera(350);
      r.formVacioTrasGuardar = !((document.getElementById('ret-producto') || {}).value || '') &&
        !((document.getElementById('ret-ci') || {}).value || '') &&
        !((document.getElementById('ret-cantidad') || {}).value || '') &&
        !((document.getElementById('ret-proveedor') || {}).value || '') &&
        !((document.getElementById('ret-coste') || {}).value || '');
      const bList2 = document.getElementById('ret-tab-listado');
      if(bList2) bList2.click();
      await espera(350);

      /* como Jefa y como coordinación: salen Editar y Archivar (no Borrar) */
      const botonesGestion = () => {
        const f = filaMia();
        const ed = f ? f.querySelector('.ret-editar') : null;
        const ar = f ? f.querySelector('.ret-archivar') : null;
        return {
          editar: !!(ed && /Editar/.test(ed.textContent || '')),
          archivar: !!(ar && /Archivar/.test(ar.textContent || '')),
          sinBorrar: !(f && [...f.querySelectorAll('button')].some(x => /Borrar/.test(x.textContent || '')))
        };
      };
      quien = {puesto:'gerencia',numero:1,id:'ge1'}; pinta(); await espera(350);
      r.jefaBotones = botonesGestion();
      r.jefaFiltros = !!document.getElementById('ret-filtros');
      quien = {puesto:'coordinacion',numero:1,id:'co1'}; pinta(); await espera(350);
      r.co1Botones = botonesGestion();
      r.co1Filtros = {
        hay: !!document.getElementById('ret-filtros'),
        dia: !!document.getElementById('ret-filtro-dia'),
        motivo: !!document.getElementById('ret-filtro-motivo'),
        destino: !!document.getElementById('ret-filtro-destino')
      };
      /* totales = lo que se ve, sacado del estado */
      const esperados = () => {
        const rs = (retirados || []).filter(x => !x.archivado && x.fecha === DIA &&
          (!retFiltroMotivo || x.motivo === retFiltroMotivo) &&
          (!retFiltroDestino || x.destino === retFiltroDestino));
        const uds = Math.round(rs.reduce((s, x) => s + (Number(x.cantidad) || 0), 0) * 100) / 100;
        const coste = Math.round(rs.reduce((s, x) => s + (x.costeUnitario === undefined ? 0 :
          Math.round((Number(x.cantidad) || 0) * (Number(x.costeUnitario) || 0) * 100) / 100), 0) * 100) / 100;
        return { n: rs.length, uds: uds, coste: coste };
      };
      const fmt = n => String(Math.round(Number(n) * 100) / 100).replace('.', ',');
      const fmt2 = n => (Math.round(Number(n) * 100) / 100).toFixed(2).replace('.', ',') + ' €';
      const textoTotal = () => {
        const t = (document.getElementById('ret-totales') || {}).textContent || '';
        return t.replace(/\\s+/g, ' ').trim();
      };
      const totalesOk = () => {
        const e = esperados();
        return textoTotal() === ('Total: ' + e.n + (e.n === 1 ? ' apunte' : ' apuntes') + ' · ' +
          fmt(e.uds) + (e.uds === 1 ? ' unidad' : ' unidades') + ' · ' + fmt2(e.coste));
      };
      r.totales = { texto: textoTotal(), ok: totalesOk(), esperado: esperados() };

      /* filtro de motivo: solo los «roto» (el de prueba lo es) */
      const selM = document.getElementById('ret-filtro-motivo');
      r.filtroMotivoOk = false;
      if(selM){
        selM.value = 'roto'; selM.dispatchEvent(new Event('change', {bubbles:true})); await espera(350);
        const filas = [...document.querySelectorAll('#cuerpo .ret-reg')];
        r.filtroMotivoOk = filas.length > 0 &&
          filas.every(f => (f.textContent || '').includes('Roto')) && !!filaMia() && totalesOk();
      }
      /* filtro de dónde se deja: basura (el de prueba se dejó en Fregadera) */
      const selD = document.getElementById('ret-filtro-destino');
      r.filtroDestinoOk = false;
      if(selD){
        selD.value = 'basura'; selD.dispatchEvent(new Event('change', {bubbles:true})); await espera(350);
        const filas = [...document.querySelectorAll('#cuerpo .ret-reg')];
        r.filtroDestinoOk = !filaMia() &&
          filas.every(f => (f.textContent || '').includes('Basura')) && totalesOk();
        selD.value = ''; selD.dispatchEvent(new Event('change', {bubbles:true})); await espera(300);
        const sm = document.getElementById('ret-filtro-motivo');
        if(sm){ sm.value = ''; sm.dispatchEvent(new Event('change', {bubbles:true})); await espera(300); }
        r.sinFiltrosVuelve = !!filaMia() && totalesOk();
      }
      /* filtro de día: ayer -> el de hoy no sale; hoy -> vuelve */
      const bAyer = document.getElementById('ret-dia-ayer');
      r.filtroDiaOk = false;
      if(bAyer){
        bAyer.click(); await espera(350);
        const ayerSin = !filaMia();
        const bHoy = document.getElementById('ret-dia-hoy');
        if(bHoy){ bHoy.click(); await espera(350); }
        r.filtroDiaOk = ayerSin && !!filaMia() && totalesOk();
      }

      /* editar: se carga en el formulario, se cambia la cantidad y se guarda */
      r.edicion = {};
      {
        const f = filaMia();
        const bEditar = f ? f.querySelector('.ret-editar') : null;
        if(bEditar) bEditar.click();
        await espera(450);
        const ed = {
          enFormulario: !!document.getElementById('ret-form') &&
            (document.getElementById('ret-producto') || {}).value === producto,
          cantidadCargada: (document.getElementById('ret-cantidad') || {}).value || '',
          proveedorCargado: (document.getElementById('ret-proveedor') || {}).value || '',
          costeCargado: (document.getElementById('ret-coste') || {}).value || '',
          motivoCargado: (document.getElementById('ret-motivo') || {}).value || '',
          destinoCargado: (() => { const d = document.querySelector('#ret-form .ret-dest.on'); return d ? (d.getAttribute('data-dest') || '') : ''; })(),
          fotoCargada: !!document.getElementById('ret-foto-prev'),
          botonGuardar: (() => { const b = document.getElementById('ret-guardar'); return b ? (b.textContent || '').trim() : ''; })(),
          avisoEdicion: !!document.querySelector('.ret-editando-aviso'),
          pestanaAlta: !!document.getElementById('ret-tab-alta') && /activo/.test(document.getElementById('ret-tab-alta').className)
        };
        const inpCant = document.getElementById('ret-cantidad');
        if(inpCant){ inpCant.value = '3'; inpCant.dispatchEvent(new Event('input', {bubbles:true})); }
        const inpObs = document.getElementById('ret-obs');
        if(inpObs){ inpObs.value = 'Prueba automática: editado'; inpObs.dispatchEvent(new Event('input', {bubbles:true})); }
        const inpProv = document.getElementById('ret-proveedor');
        if(inpProv){ inpProv.value = 'Digasa'; inpProv.dispatchEvent(new Event('input', {bubbles:true})); }
        const inpCoste = document.getElementById('ret-coste');
        if(inpCoste){ inpCoste.value = '2,25'; inpCoste.dispatchEvent(new Event('input', {bubbles:true})); }
        const bGuardar = document.getElementById('ret-guardar');
        if(bGuardar) bGuardar.click();
        const editado = await esperarA(() => (retirados || []).find(x => x.id === idP && Number(x.cantidad) === 3), 8000);
        await espera(350);
        ed.guardado = !!editado;
        ed.cantidad = editado ? editado.cantidad : null;
        ed.obs = editado ? editado.obs : '';
        ed.proveedor = editado ? editado.proveedor : '';
        ed.costeUnitario = editado ? editado.costeUnitario : null;
        ed.quienSigueSiendo = editado ? editado.quien : '';
        ed.qEdit = editado ? editado.qEdit : '';
        ed.fotoSigue = !!(editado && editado.foto);
        ed.volvioAlListado = !document.getElementById('ret-form') &&
          !!document.getElementById('ret-tab-listado') && /activo/.test(document.getElementById('ret-tab-listado').className);
        ed.filaCantidad = (() => { const ff = filaMia(); const c = ff ? ff.querySelector('.ret-cant') : null; return c ? (c.textContent || '').trim() : ''; })();
        ed.proveedorFila = (() => { const ff = filaMia(); const p = ff ? ff.querySelector('.ret-prov') : null; return p ? (p.textContent || '').replace(/\\s+/g, ' ').trim() : ''; })();
        ed.costeFila = (() => { const ff = filaMia(); const c = ff ? ff.querySelector('.ret-coste') : null; return c ? (c.textContent || '').replace(/\\s+/g, ' ').trim() : ''; })();
        ed.metaEditado = (() => { const ff = filaMia(); const m = ff ? ff.querySelector('.ret-meta') : null; return m ? (m.textContent || '').trim() : ''; })();
        ed.totales = textoTotal();
        ed.totalesOk = totalesOk();
        r.edicion = ed;
      }

      /* archivar: pregunta, decir que no no archiva; decir que sí lo saca del
         listado activo, lo marca archivado y el servidor le borra la foto */
      r.archivo = {};
      {
        const f = filaMia();
        const bArch = f ? f.querySelector('.ret-archivar') : null;
        if(bArch) bArch.click();
        await espera(400);
        const modal = document.getElementById('ret-confirmar');
        r.archivo.pregunta = !!modal && /¿Archivar este retirado\\?/.test(modal.textContent || '');
        r.archivo.diceFoto = !!modal && /se borrará su foto/.test(modal.textContent || '');
        r.archivo.sigueTrasPreguntar = (() => {
          const x = (retirados || []).find(y => y.id === idP);
          return !!(x && x.archivado !== true) && !!filaMia();
        })();
        const no = modal ? [...modal.querySelectorAll('button')].find(b => /No, dejarlo/.test(b.textContent || '')) : null;
        if(no){ no.click(); await espera(400); }
        r.archivo.seCierra = !document.getElementById('ret-confirmar');
        r.archivo.sigueTrasNo = (() => {
          const x = (retirados || []).find(y => y.id === idP);
          return !!(x && x.archivado !== true) && !!filaMia();
        })();
        /* ahora sí: Archivar -> Sí, archivarlo */
        const f2 = filaMia();
        const b2 = f2 ? f2.querySelector('.ret-archivar') : null;
        if(b2) b2.click();
        await espera(400);
        const modal2 = document.getElementById('ret-confirmar');
        const si = modal2 ? [...modal2.querySelectorAll('button')].find(b => /Sí, archivarlo/.test(b.textContent || '')) : null;
        if(si) si.click();
        const arch = await esperarA(() => (retirados || []).find(x => x.id === idP && x.archivado === true), 8000);
        await espera(450);
        r.archivo.ok = !!arch;
        r.archivo.archivado = !!(arch && arch.archivado === true);
        r.archivo.qArchivo = arch ? (arch.qArchivo || '') : '';
        r.archivo.hArchivo = arch ? (arch.hArchivo || '') : '';
        r.archivo.fArchivo = arch ? (arch.fArchivo || '') : '';
        r.archivo.archivadoEl = arch ? (arch.archivadoEl || '') : '';
        r.archivo.sinFotoEnApp = !!(arch && !('foto' in arch));
        r.archivo.fotoEnApp = arch && arch.foto ? String(arch.foto).slice(0, 30) : null;
        r.archivo.noSaleEnListado = !filaMia();
        r.archivo.modalCerrado = !document.getElementById('ret-confirmar');
        r.archivo.aviso = (document.getElementById('txt-sync') || {}).textContent || '';
        /* comprobado en el ESTADO del servidor, con el registro todavía guardado */
        try{
          const est = await fetch('/api/estado', {cache: 'no-store'}).then(x => x.json());
          const enEstado = (est.retirados || []).find(x => x.id === idP) || null;
          r.archivo.enEstado = enEstado ? {
            archivado: enEstado.archivado === true,
            sinFoto: !('foto' in enEstado),
            qArchivo: enEstado.qArchivo || '',
            hArchivo: enEstado.hArchivo || '',
            fArchivo: enEstado.fArchivo || '',
            archivadoEl: enEstado.archivadoEl || '',
            quien: enEstado.quien || ''
          } : null;
        }catch(e){ r.archivo.enEstado = { error: String(e && e.message || e) }; }
      }
    }catch(e){
      r.excepcion = String(e && e.message || e);
    }finally{
      /* limpiar SIEMPRE: el registro de prueba se borra de verdad con
         /api/retirado-borrar (la UI ya no borra: archiva). */
      r.limpiados = [];
      const ids = [];
      if(r.idPrueba) ids.push(r.idPrueba);
      for(const id of creados) if(ids.indexOf(id) < 0) ids.push(id);
      for(const id of ids){
        try{
          const rr = await fetch('/api/retirado-borrar', { method:'POST',
            headers: {'Content-Type':'application/json'},
            body: JSON.stringify({id: id, quien: 'co1'}) });
          const dd = await rr.json().catch(() => ({}));
          if(rr.ok && dd.ok){
            retirados = Array.isArray(dd.retirados) ? dd.retirados : retirados;
            r.limpiados.push(id);
          }
        }catch(e){}
      }
      try{ retEmpezarAlta(); }catch(e){}
    }
    r.errores = window.__errores || [];
    return r;
  })()`);
  salida.retirados = retirados;

  /* por si la página se cayó antes de su limpieza: borrar desde aquí los
     retirados de prueba y comprobar que el estado queda como estaba */
  try{
    const idsRet = (salida.retirados && salida.retirados.creados) || [];
    for(const id of idsRet){
      const est = await fetch(PAGINA + 'api/estado').then(r => r.json());
      if((est.retirados || []).some(x => x.id === id)){
        await fetch(PAGINA + 'api/retirado-borrar', { method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ id: id, quien: 'co1' }) });
      }
    }
    const despues = await fetch(PAGINA + 'api/estado').then(r => r.json());
    salida.retiradosDespues = {
      total: (despues.retirados || []).length,
      iguales: JSON.stringify(despues.retirados || []) === JSON.stringify(retAntes.retirados || []),
      marcasIguales: JSON.stringify(despues.marcas || {}) === JSON.stringify(retAntes.marcas || {}),
      notasIguales: JSON.stringify(despues.notas || []) === JSON.stringify(retAntes.notas || []),
      encargosIguales: JSON.stringify(despues.encargosFecha || []) === JSON.stringify(retAntes.encargosFecha || []),
      versionSubio: despues.version !== retAntes.version
    };
  }catch(e){ salida.retiradosDespues = { error: String(e && e.message || e) }; }

  /* 6c · El resumen del mes de Zuaza con COSTE (D-426). Semana real del
     21 al 27 de diciembre de 2026 (la que validó la dueña). Los datos se
     inyectan en memoria: NO se guarda nada en el servidor. */
  try{
    salida.resumenCoste = await evaluar(`(async () => {
      const r = {};
      const espera = ms => new Promise(ok => setTimeout(ok, ms));
      try{
        document.getElementById('login').hidden = true;
        document.getElementById('app').hidden = false;
        await cargar();
        quien = {puesto:'coordinacion', numero:1, id:'co1'}; prestado = '';
        const zuazaAntes = zuaza;
        const diaAntes = DIA;
        zuaza = {
          '2026-12-21': {
            entrada: { casero: 80, barra_casera: 18, molde: 4, integral: 2,
                       cereales: 3, maiz: 6, pasas_nueces: 23, txoripan: 25 },
            devolucion: { casero: 9 }
          }
        };
        DIA = '2026-12-28';
        tab = 'panes'; panVista = 'zuaza'; zuaCotejo = false;
        zuazaResumenMes = true; zuazaMes = '2026-12'; zuazaCosteUltima = false;
        pinta(); await espera(200);
        const txt = () => ((document.getElementById('cuerpo') || {}).textContent || '').replace(/\\s+/g, ' ');
        const btn = () => {
          const b = document.getElementById('zua-coste-ultima');
          return b ? { texto: (b.textContent || '').trim(), activo: /activo/.test(b.className || ''),
                       aria: b.getAttribute('aria-pressed') || '' } : null;
        };
        r.mes2026 = { texto: txt(), boton: btn() };
        const b1 = document.getElementById('zua-coste-ultima');
        if(b1) b1.click();
        await espera(250);
        r.ultima = { texto: txt(), boton: btn() };
        const b2 = document.getElementById('zua-coste-ultima');
        if(b2) b2.click();
        await espera(250);
        r.vuelta = { texto: txt(), boton: btn() };
        r.errores = window.__errores || [];
        zuaza = zuazaAntes; DIA = diaAntes; zuazaResumenMes = false; zuazaMes = '';
        zuazaCosteUltima = false;
        tab = 'menu'; panVista = '';
        actualizarPreciosPanZuaza(); actualizarPreciosPanTahona(); pinta();
      }catch(e){ r.excepcion = String(e && e.message || e); }
      return r;
    })()`);
  }catch(e){ salida.resumenCoste = { excepcion: String(e && e.message || e) }; }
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

/* 6b · Retirados/Caducados (D-424) */
const RT = salida.retirados || {};
if (!salida.retirados) {
  fallos.push('no se pudo ejecutar la prueba de Retirados/Caducados');
} else {
  if (RT.excepcion) fallos.push('retirados: ' + RT.excepcion);
  /* el botón en el menú de las tres y la fila de arriba en 3 columnas */
  for (const p of ['tienda', 'coordinacion', 'gerencia']) {
    const m = (RT.menu || {})[p] || {};
    if (m.hayBoton !== true) fallos.push('el botón Retirados/Caducados no está en el menú de ' + p);
    if (m.tresColumnas !== true) fallos.push('la fila de arriba del menú de ' + p + ' no tiene 3 columnas');
    if (m.col1Agenda !== true || m.agendaConFecha !== true) fallos.push('el menú de ' + p + ' no lleva la Agenda con su fecha en la primera columna');
    if (m.col2Panes !== true || m.col2Retirados !== true) fallos.push('el menú de ' + p + ' no lleva Registro de panes y Retirados/Caducados en la segunda columna');
    if (m.col3Extra !== true || m.col3Notas !== true || m.col3Novedades !== true) fallos.push('el menú de ' + p + ' no lleva Tareas extra, Notas y Novedades en la tercera columna');
    if (m.restoJefa !== true) fallos.push('el menú de la Jefa ha perdido Actividades, Informes o Historial');
    if (m.hacerDe !== true) fallos.push('el menú de ' + p + ' ha perdido «Hacer de…»');
    if (m.laboralAbajo !== true) fallos.push('el menú de ' + p + ' ha perdido el Calendario laboral de abajo');
    if (m.onclick !== "abrirSeccion('retirados')") fallos.push('el botón de ' + p + ' no llama a abrirSeccion(retirados)');
  }
  if (RT.abre !== true) fallos.push('pulsar Retirados/Caducados no abre la pantalla');
  if (RT.subBien !== true) fallos.push('la cabecera no dice «Retirados/Caducados · fecha» (' + RT.sub + ')');
  if (RT.volverMenu !== true) fallos.push('la pantalla de Retirados no tiene el botón «◀ Menú»');
  if (RT.tabs !== true) fallos.push('no salen las dos pestañas (Nueva alta / Listado activo)');
  if ((RT.tabTextos || [])[0] !== 'Nueva alta' || !/^Listado activo/.test((RT.tabTextos || [])[1] || '')) {
    fallos.push('las pestañas no se llaman «Nueva alta» y «Listado activo» (' + JSON.stringify(RT.tabTextos) + ')');
  }
  if (RT.tabAltaActiva !== true) fallos.push('«Nueva alta» no es la pestaña activa al entrar');
  if (RT.formVisible !== true) fallos.push('al entrar no sale el formulario de alta completo');
  /* D-427: Proveedor y Coste unitario (debajo de Observaciones, antes de la foto) */
  const CN = RT.camposNuevos || {};
  if (CN.proveedor !== true || CN.coste !== true) fallos.push('el formulario no trae los campos Proveedor (texto, 60) y Coste unitario (decimal)');
  if (CN.debajoDeObs !== true || CN.encimaDeFoto !== true) fallos.push('Proveedor / Coste unitario no están debajo de Observaciones y antes de la foto');
  if (CN.etiquetas !== true) fallos.push('los campos nuevos no se llaman «Proveedor» y «Coste unitario»');
  if (!RT.fotoInput || RT.fotoInput.type !== 'file' || RT.fotoInput.accept !== 'image/*' || RT.fotoInput.capture !== 'environment') {
    fallos.push('el campo de la foto no es un input de imagen con capture="environment" (' + JSON.stringify(RT.fotoInput) + ')');
  }
  if ((RT.opcionesMotivo || []).join('|') !== 'caducado:Caducado|roto:Roto|proveedor:Retirado por proveedor|otro:Otro') {
    fallos.push('el desplegable de motivo no trae Caducado / Roto / Retirado por proveedor / Otro (' + (RT.opcionesMotivo || []).join(' | ') + ')');
  }
  if ((RT.destinos || []).join('|') !== 'camara:Cámara|fregadera:Fregadera|basura:Basura') {
    fallos.push('los botones de «¿dónde se deja?» no son Cámara / Fregadera / Basura (' + (RT.destinos || []).join(' | ') + ')');
  }
  if (RT.filtrosTienda !== true) fallos.push('tienda ve los filtros de gestión');
  if (RT.listaEnAlta !== true) fallos.push('en «Nueva alta» sale también el listado');
  if (RT.relleno !== true) fallos.push('no se pudo rellenar el formulario de alta por DOM');
  if (RT.destinoMarcado !== true) fallos.push('el botón del destino no se queda marcado');
  const VR = RT.valoresTrasRepintar || {};
  if (VR.producto !== RT.productoPrueba || VR.ci !== 'PRUEBA-CI-01933' || VR.cantidad !== '2,5' ||
      VR.motivo !== 'roto' || VR.obs !== 'Prueba automática: se borra al terminar' ||
      VR.proveedor !== 'Zuaza' || VR.coste !== '1,50') {
    fallos.push('al repintar el formulario se pierde lo escrito (' + JSON.stringify(VR) + ')');
  }
  if (RT.fotoComprimida !== true) fallos.push('la foto elegida no se comprime a JPEG en el cliente');
  if (RT.fotoPequena !== true) fallos.push('la foto comprimida es demasiado grande');
  if (Math.max((RT.fotoLado || [0, 0])[0], (RT.fotoLado || [0, 0])[1]) !== 1000 ||
      (RT.fotoLado || [0, 0])[1] !== 750) {
    fallos.push('la foto grande (1600x1200) no se baja a 1000x750 (' + JSON.stringify(RT.fotoLado) + ')');
  }
  if (RT.fotoPreview !== true || RT.botonQuitarFoto !== true) fallos.push('la foto elegida no enseña miniatura y botón para quitarla');
  if (RT.botonGuardar !== 'Guardar el retirado') fallos.push('el botón de guardar no dice «Guardar el retirado» (' + RT.botonGuardar + ')');
  if (RT.creado !== true) fallos.push('el alta de prueba no llegó a guardarse');
  const SRV = RT.servidor || {};
  if (SRV.producto !== RT.productoPrueba || SRV.ci !== 'PRUEBA-CI-01933') fallos.push('el retirado guardado no lleva el producto / C.I. de la prueba');
  if (SRV.cantidad !== 2.5) fallos.push('la cantidad «2,5» no se guarda como 2.5 (' + SRV.cantidad + ')');
  /* D-427: el alta guarda proveedor y coste unitario */
  if (SRV.proveedor !== 'Zuaza') fallos.push('el alta no guarda el proveedor (Zuaza): ' + SRV.proveedor);
  if (SRV.costeUnitario !== 1.5) fallos.push('el alta no guarda el coste unitario 1,50 como 1.5: ' + SRV.costeUnitario);
  if (SRV.motivo !== 'roto' || SRV.destino !== 'fregadera') fallos.push('el motivo/destino guardados no son roto/fregadera (' + SRV.motivo + '/' + SRV.destino + ')');
  if (SRV.quien !== 'op1' || SRV.archivado !== false) fallos.push('el alta no queda a nombre de op1 y activa (' + SRV.quien + ' / ' + SRV.archivado + ')');
  if (SRV.fecha !== RT.dia) fallos.push('el alta no queda con la fecha de hoy (' + SRV.fecha + ' / ' + RT.dia + ')');
  if (!/^\d{2}:\d{2}$/.test(SRV.hora || '')) fallos.push('el alta no queda con su hora (' + SRV.hora + ')');
  if (SRV.fotoTipo !== 'data:image/jpeg;base64,') fallos.push('la foto guardada no es un JPEG en dataURL (' + SRV.fotoTipo + ')');
  const TG = RT.trasGuardar || {};
  if (TG.pestanaListado !== true || TG.pestanaAltaInactiva !== true) fallos.push('tras guardar el alta no queda activa «Listado activo»');
  if (TG.formCerrado !== true) fallos.push('tras guardar el alta el formulario sigue abierto');
  if (TG.fila !== true) fallos.push('el retirado de prueba no aparece en el Listado activo');
  if (TG.primeraFila !== RT.idPrueba) fallos.push('el retirado recién apuntado no sale el primero (lo más nuevo arriba)');
  if ((TG.textoFila || '').indexOf(RT.productoPrueba || '@@') < 0) fallos.push('la fila del Listado activo no enseña el producto');
  if (!/C\.I\. PRUEBA-CI-01933/.test(TG.textoFila || '')) fallos.push('la fila no enseña la C.I.');
  if (TG.chipMotivo !== 'Roto') fallos.push('la fila no enseña el chip del motivo «Roto» (' + TG.chipMotivo + ')');
  if (TG.chipDestino !== '→ Fregadera') fallos.push('la fila no enseña el chip del destino «→ Fregadera» (' + TG.chipDestino + ')');
  if (TG.cantidad !== '2,5') fallos.push('la fila no enseña la cantidad con coma (2,5): ' + TG.cantidad);
  if (TG.proveedor !== 'Proveedor: Zuaza') fallos.push('la fila no enseña el proveedor: ' + TG.proveedor);
  if (TG.coste !== 'Coste unitario: 1,50 € Total Coste: 3,75 €') fallos.push('la fila no enseña «Total Coste» = cantidad 2,5 × 1,50 = 3,75 €: ' + TG.coste);
  if (!/^\d{2}:\d{2} · Tienda 1$/.test(TG.meta || '')) fallos.push('la fila no enseña hora y quién lo apuntó (Tienda 1): ' + TG.meta);
  if (TG.fotoMini !== true || TG.fotoSrc !== 'data:image/jpeg;base64,') fallos.push('la fila no enseña la miniatura de la foto guardada');
  if (RT.fotoSeVe !== true) fallos.push('al pulsar la miniatura no se ve la foto');
  if (RT.op1SinBotones !== true || RT.op1SinEditarEnFila !== true) fallos.push('tienda ve botones de Editar / Archivar / Borrar');
  if (RT.op1SinFiltros !== true) fallos.push('tienda ve filtros de gestión en el listado');
  if (RT.formVacioTrasGuardar !== true) fallos.push('el formulario de alta no queda vacío tras guardar');
  /* permisos de gestión */
  const JB = RT.jefaBotones || {}, CB = RT.co1Botones || {};
  if (JB.editar !== true || JB.archivar !== true || JB.sinBorrar !== true) fallos.push('la Jefa no ve Editar y Archivar (y sí Borrar) en la fila: ' + JSON.stringify(JB));
  if (RT.jefaFiltros !== true) fallos.push('la Jefa no ve los filtros del listado');
  if (CB.editar !== true || CB.archivar !== true || CB.sinBorrar !== true) fallos.push('coordinación no ve Editar y Archivar (y sí Borrar) en la fila: ' + JSON.stringify(CB));
  const CF = RT.co1Filtros || {};
  if (CF.hay !== true || CF.dia !== true || CF.motivo !== true || CF.destino !== true) fallos.push('coordinación no ve los filtros de día / motivo / destino');
  if (!RT.totales || RT.totales.ok !== true) fallos.push('el total de apuntes y unidades no cuadra con lo que se ve (' + ((RT.totales || {}).texto || '') + '; esperaba ' + JSON.stringify((RT.totales || {}).esperado) + ')');
  if (RT.filtroMotivoOk !== true) fallos.push('el filtro de motivo no deja solo los del motivo elegido');
  if (RT.filtroDestinoOk !== true) fallos.push('el filtro de dónde se deja no deja solo los del destino elegido');
  if (RT.sinFiltrosVuelve !== true) fallos.push('al quitar los filtros no vuelve el retirado de prueba');
  if (RT.filtroDiaOk !== true) fallos.push('el filtro de día (ayer / hoy) no filtra por fecha');
  /* editar */
  const ED = RT.edicion || {};
  if (ED.enFormulario !== true) fallos.push('Editar no carga el registro en el formulario');
  if (ED.cantidadCargada !== '2,5' || ED.motivoCargado !== 'roto' || ED.destinoCargado !== 'fregadera') fallos.push('Editar no carga cantidad / motivo / destino (' + ED.cantidadCargada + ' · ' + ED.motivoCargado + ' · ' + ED.destinoCargado + ')');
  if (ED.proveedorCargado !== 'Zuaza' || ED.costeCargado !== '1,5') fallos.push('Editar no carga proveedor / coste unitario (' + ED.proveedorCargado + ' · ' + ED.costeCargado + ')');
  if (ED.fotoCargada !== true) fallos.push('Editar no carga la foto que tenía');
  if (ED.botonGuardar !== 'Guardar cambios') fallos.push('al editar, el botón no dice «Guardar cambios» (' + ED.botonGuardar + ')');
  if (ED.avisoEdicion !== true) fallos.push('al editar no avisa de que se está editando');
  if (ED.pestanaAlta !== true) fallos.push('al editar no se abre el formulario en «Nueva alta»');
  if (ED.guardado !== true || ED.cantidad !== 3) fallos.push('los cambios de la edición no se guardan (cantidad ' + ED.cantidad + ')');
  if (ED.obs !== 'Prueba automática: editado') fallos.push('la edición no guarda las observaciones (' + ED.obs + ')');
  /* D-427: la Jefa/coordinación rellena y corrige proveedor y coste unitario */
  if (ED.proveedor !== 'Digasa') fallos.push('la edición no guarda el proveedor corregido (Digasa): ' + ED.proveedor);
  if (ED.costeUnitario !== 2.25) fallos.push('la edición no guarda el coste unitario corregido (2,25): ' + ED.costeUnitario);
  if (ED.proveedorFila !== 'Proveedor: Digasa') fallos.push('la fila no enseña el proveedor editado: ' + ED.proveedorFila);
  if (ED.costeFila !== 'Coste unitario: 2,25 € Total Coste: 6,75 €') fallos.push('la fila no recalcula «Total Coste» tras editar (3 × 2,25 = 6,75 €): ' + ED.costeFila);
  if (ED.totalesOk !== true) fallos.push('los totales de gestión no suman el coste tras editar: ' + ED.totales);
  if (ED.quienSigueSiendo !== 'op1' || ED.qEdit !== 'co1') fallos.push('editar cambia quién lo apuntó o no anota quién editó (' + ED.quienSigueSiendo + ' / ' + ED.qEdit + ')');
  if (ED.fotoSigue !== true) fallos.push('una edición que no toca la foto la pierde');
  if (ED.volvioAlListado !== true) fallos.push('tras guardar la edición no se vuelve al Listado activo');
  if (ED.filaCantidad !== '3') fallos.push('la fila no enseña la cantidad editada (3): ' + ED.filaCantidad);
  if (!/editado por Coordinadora 1/.test(ED.metaEditado || '')) fallos.push('la fila no anota quién lo editó: ' + ED.metaEditado);
  /* archivar: confirmación, borrado de la foto y desaparición del listado activo */
  const AR = RT.archivo || {};
  if (AR.pregunta !== true) fallos.push('al archivar no pregunta antes');
  if (AR.diceFoto !== true) fallos.push('el aviso de archivar no dice que se borrará la foto');
  if (AR.sigueTrasPreguntar !== true || AR.sigueTrasNo !== true || AR.seCierra !== true) fallos.push('decir que no al archivar lo archiva igualmente o no cierra el bocadillo');
  if (AR.ok !== true || AR.archivado !== true) fallos.push('Archivar no deja el registro con archivado:true');
  if (AR.qArchivo !== 'co1' || !/^\d{2}:\d{2}$/.test(AR.hArchivo || '') || AR.fArchivo !== RT.dia ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(AR.archivadoEl || '')) {
    fallos.push('Archivar no apunta quién / hora / día / momento (' + [AR.qArchivo, AR.hArchivo, AR.fArchivo, AR.archivadoEl].join(' · ') + ')');
  }
  if (AR.sinFotoEnApp !== true || AR.fotoEnApp !== null) fallos.push('al archivar no se borra la foto del registro en la app (' + AR.fotoEnApp + ')');
  if (AR.noSaleEnListado !== true) fallos.push('el archivado sigue saliendo en el Listado activo');
  if (AR.modalCerrado !== true) fallos.push('el bocadillo de archivar no se cierra');
  const EA = AR.enEstado || {};
  if (EA.archivado !== true || EA.sinFoto !== true || EA.qArchivo !== 'co1' ||
      !/^\d{2}:\d{2}$/.test(EA.hArchivo || '') || EA.fArchivo !== RT.dia || EA.quien !== 'op1') {
    fallos.push('en /api/estado el archivado no queda con archivado:true, sin foto y con quién/cuándo (' + JSON.stringify(EA) + ')');
  }
  /* limpieza: el estado local queda como estaba */
  if (!(RT.limpiados || []).includes(RT.idPrueba)) fallos.push('no se pudo limpiar el retirado de prueba');
  const RD = salida.retiradosDespues || {};
  if (RD.error) fallos.push('retirados: comprobación final: ' + RD.error);
  if (RD.iguales !== true) fallos.push('la prueba de Retirados deja basura: la lista de retirados no queda como estaba (' + salida.retiradosAntes + ' -> ' + RD.total + ')');
  if (RD.marcasIguales !== true || RD.notasIguales !== true || RD.encargosIguales !== true) fallos.push('la prueba de Retirados toca marcas, notas o encargos');
  if ((RT.errores || []).length) fallos.push('errores JS en Retirados: ' + RT.errores.join(' | '));
}

/* 6c · el resumen del mes de Zuaza con COSTE (D-426): semana 21–27 dic 2026.
   Con la tarifa del mes (2026) da 377,76 €; con la última (2027), 412,77 €. */
const RC = salida.resumenCoste || {};
if (RC.excepcion) fallos.push('resumen con coste: ' + RC.excepcion);
const rcT26 = ((RC.mes2026 || {}).texto || '');
const rcT27 = ((RC.ultima || {}).texto || '');
const rcTV = ((RC.vuelta || {}).texto || '');
if (!/con costes 2026 \(tarifa del mes, a 31\/12\/2026\)/.test(rcT26)) fallos.push('resumen con coste: diciembre de 2026 no dice que usa los costes de 2026');
if (!rcT26.includes('Total Coste') || !rcT26.includes('Total coste semana 4: 377,76 €')) fallos.push('resumen con coste: la semana 21–27 dic 2026 no da 377,76 € con los costes de 2026');
for (const v of ['198,80 €', '28,08 €', '11,20 €', '4,80 €', '8,40 €', '16,80 €', '78,43 €', '31,25 €']) {
  if (!rcT26.includes(v)) fallos.push('resumen con coste 2026: no sale el importe de un pan (' + v + ')');
}
if (!rcT27.includes('con costes 2027 (última tarifa, desde 01/01/2027)') ||
    !rcT27.includes('Total coste semana 4: 412,77 €')) {
  fallos.push('resumen con coste: la semana 21–27 dic 2026 no da 412,77 € con la última tarifa (2027)');
}
for (const v of ['217,26 €', '29,34 €', '12,24 €', '5,36 €', '9,27 €', '18,54 €', '83,26 €', '37,50 €']) {
  if (!rcT27.includes(v)) fallos.push('resumen con coste 2027: no sale el importe de un pan (' + v + ')');
}
const rb26 = (RC.mes2026 || {}).boton || {}, rb27 = (RC.ultima || {}).boton || {};
if (rb26.texto !== 'Ver con costes 2027' || rb26.activo !== false || rb26.aria !== 'false') {
  fallos.push('resumen con coste: el botón «Ver con costes 2027» no sale apagado (' + JSON.stringify(rb26) + ')');
}
if (rb27.texto !== '◀ Ver con costes del mes' || rb27.activo !== true || rb27.aria !== 'true') {
  fallos.push('resumen con coste: el botón no queda activado como «◀ Ver con costes del mes» (' + JSON.stringify(rb27) + ')');
}
if (!rcTV.includes('377,76 €') || rcTV.includes('412,77 €')) {
  fallos.push('resumen con coste: al pulsar otra vez no se vuelve a la tarifa del mes (2026)');
}
if ((RC.errores || []).length) fallos.push('errores JS en el resumen con coste: ' + RC.errores.join(' | '));

/* 5d · la pestaña «Turno» de la Jefa es la tabla semanal (D-418).
   Abre en la semana de HOY: el número y el total esperados se sacan del
   cuadrante en el propio test, así vale cualquier día del año. */
const TJ = salida.turnosJefa || {};
const ESP = TJ.esperado || {};
const fmt2n = n => (Math.round((Number(n) + Number.EPSILON) * 100) / 100).toFixed(2).replace('.', ',');
const minDe = s => { const p = String(s || '').split(':').map(Number); return p.length === 2 && isFinite(p[0]) && isFinite(p[1]) ? p[0] * 60 + p[1] : NaN; };
const cerca = (a, b) => isFinite(a) && isFinite(b) && Math.abs(a - b) < 0.011;
if (TJ.excepcion) fallos.push('turno Jefa: ' + TJ.excepcion);
if (TJ.hayIframe !== true) fallos.push('la pestaña Turno de la Jefa no abre la tabla semanal');
if (TJ.ancho !== true) fallos.push('la pestaña Turno de la Jefa no aprovecha el ancho');
if (TJ.sinInfoVieja !== true) fallos.push('la pestaña Turno de la Jefa sigue enseñando la información antigua');
if (TJ.tablaDentro !== true) fallos.push('la tabla semanal no se pinta dentro de la app');
if (TJ.filas !== 5 || TJ.celdas !== 35 || TJ.dias !== 7) fallos.push('la tabla semanal no trae 5 filas x 7 dias (filas ' + TJ.filas + ', celdas ' + TJ.celdas + ', dias ' + TJ.dias + ')');
/* D-422 · la tabla abre en la semana actual (no en la Semana 1 de verano) */
if (TJ.cabeceraSemana !== 'Semana ' + ESP.numero || TJ.totalSemana !== ESP.totalTxt || TJ.rangoSemana !== String(ESP.id || '').replace('-', ' – ')) {
  fallos.push('la tabla semanal no abre en la semana actual: esperaba Semana ' + ESP.numero + ' (' + ESP.id + ') con ' + ESP.totalTxt +
              ' y salió ' + TJ.cabeceraSemana + ' (' + TJ.rangoSemana + ' · ' + TJ.totalSemana + ')');
}
if (TJ.rotacion !== 5) fallos.push('la tabla semanal no trae los turnos de la semana');
const cabecerasTJ = (TJ.cabeceras || []).join(' | ');
if (!/ M /.test(' ' + cabecerasTJ + ' ') || !/ T /.test(' ' + cabecerasTJ + ' ') || !/DyF/.test(cabecerasTJ)) fallos.push('la tabla semanal no trae las columnas M / T / DyF (' + cabecerasTJ + ')');
if (!/Mañana/.test(TJ.leyenda || '') || !/DyF/.test(TJ.leyenda || '')) fallos.push('la tabla semanal no trae la leyenda de colores');
if (TJ.cabeceraDemoOculta !== true || TJ.notasDemoOcultas !== true) fallos.push('la tabla incrustada ensena la cabecera o las notas de la demo');
if (TJ.mismoAncho !== true) fallos.push('la tabla incrustada no se adapta al ancho del iframe');
/* D-423 · numeración de semanas por año: 2026 acaba en la 53; la del 4/1/2027 es la 2 */
if (TJ.semanasTotal !== 105) fallos.push('la tabla anual no trae las 105 semanas del cuadrante (' + TJ.semanasTotal + ')');
if ((TJ.semanasMal || []).length) fallos.push('la numeración de semanas no es la de cada año: ' + (TJ.semanasMal || []).join(' | ') + (TJ.semanasMalCuenta > 10 ? ' … (' + TJ.semanasMalCuenta + ' en total)' : ''));
if ((TJ.semana54 || []).length) fallos.push('la semana del 4/1/2027 sigue saliendo como Semana 54: ' + (TJ.semana54 || []).join(' | '));
if (TJ.sem2026 !== 'Semana 53 · 28/12 – 03/01') fallos.push('la semana del 28/12/2026 no es la Semana 53 del selector (' + TJ.sem2026 + ')');
if (TJ.sem2027 !== 'Semana 2 · 04/01 – 10/01') fallos.push('la semana del 4/1/2027 no es la Semana 2 del selector (' + TJ.sem2027 + ')');
if (TJ.primeraOpcion !== 'Semana 1 · 29/12 – 04/01') fallos.push('la primera semana del selector no es la Semana 1 de 2026 (' + TJ.primeraOpcion + ')');
if (TJ.ultimaOpcion !== 'Semana 53 · 27/12 – 02/01') fallos.push('la última semana del selector no es la Semana 53 de 2027 (' + TJ.ultimaOpcion + ')');
if (TJ.ene2027Cabecera !== 'Semana 2' || TJ.ene2027Total !== (TJ.ene2027 || {}).totalTxt) fallos.push('al abrir la semana del 4/1/2027 la cabecera o el total no son los suyos (' + TJ.ene2027Cabecera + ' · ' + TJ.ene2027Total + '; esperaba Semana 2 · ' + (TJ.ene2027 || {}).totalTxt + ')');
if (TJ.cabeceraTrasVolver !== 'Semana ' + ESP.numero) fallos.push('al volver de la semana del 4/1/2027 no se vuelve a la semana de hoy (' + TJ.cabeceraTrasVolver + ')');

/* D-422 · la edición se hace sobre una casilla REAL de la semana que se ve */
const EJ = TJ.edicion || {};
if (EJ.encontrada !== true) fallos.push('no hay en la tabla una casilla con turno de la semana visible para probar la edición');
if (EJ.editorAbierto !== true) fallos.push('tocar la casilla de la tabla de la Jefa no abre el editor');
if (!(minDe(EJ.iniDespues) - minDe(EJ.iniAntes) === 120)) fallos.push('el atajo +2 h de la entrada no suma 2 h (' + EJ.iniAntes + ' -> ' + EJ.iniDespues + ')');
if (EJ.editada !== true || EJ.conLapiz !== true) fallos.push('la casilla editada no queda marcada con ✎ (' + EJ.despues + ')');
if (!cerca(EJ.horasDespues, EJ.horasAntes - 2) || (EJ.despues || '').indexOf(EJ.iniDespues + '–') < 0 ||
    (EJ.despues || '').indexOf(fmt2n(EJ.horasAntes - 2) + ' h') < 0) {
  fallos.push('la casilla editada no muestra la nueva entrada y 2,00 h menos (' + EJ.antes + ' -> ' + EJ.despues + ')');
}
if (!cerca(EJ.dia, EJ.diaAntes - 2)) fallos.push('las horas del día no bajan 2,00 h tras el cambio (' + EJ.diaAntes + ' -> ' + EJ.dia + ')');
if (!cerca(EJ.total, EJ.totalSemanaAntes - 2)) fallos.push('la semana no baja 2,00 h tras el cambio (' + EJ.totalSemanaAntes + ' -> ' + EJ.total + ')');
if (!cerca(EJ.porPersona, EJ.porPersonaAntes - 2)) fallos.push('la fila de ' + EJ.persona + ' no baja 2,00 h tras el cambio (' + EJ.porPersonaAntes + ' -> ' + EJ.porPersona + ')');
if (EJ.guardado !== true || EJ.semanaGuardada !== ESP.idx) fallos.push('el cambio de la tabla no se guarda en localStorage en la semana visible (' + EJ.guardado + ' · semana ' + EJ.semanaGuardada + ')');
if (EJ.cabeceraReset !== 'Semana 1' || !cerca(EJ.totalReset, ESP.totalSemana1) || EJ.sinEdiciones !== true || EJ.semanaReset !== 0) {
  fallos.push('«Volver a datos de partida» no borra las ediciones y vuelve a la Semana 1 (' + EJ.cabeceraReset + ' · ' + fmt2n(EJ.totalReset) + ' h, esperaba ' + fmt2n(ESP.totalSemana1) + ' h · ediciones ' + EJ.sinEdiciones + ' · semana ' + EJ.semanaReset + ')');
}
if (EJ.restaurada !== EJ.antes || EJ.restauradaEditada !== false || !cerca(EJ.totalFinal, EJ.totalSemanaAntes) ||
    !cerca(EJ.diaFinal, EJ.diaAntes) || !cerca(EJ.porPersonaFinal, EJ.porPersonaAntes)) {
  fallos.push('«Volver a datos de partida» no deja la casilla como estaba (' + EJ.antes + ' -> ' + EJ.restaurada + '; semana ' + EJ.totalSemanaAntes + ' -> ' + EJ.totalFinal + ')');
}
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
/* D-422 · el selector trae los 12 meses de 2026 y propone el de la semana visible */
const MESES12 = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const MESES12_TXT = ['Enero 2026', 'Febrero 2026', 'Marzo 2026', 'Abril 2026', 'Mayo 2026', 'Junio 2026',
                     'Julio 2026', 'Agosto 2026', 'Septiembre 2026', 'Octubre 2026', 'Noviembre 2026', 'Diciembre 2026'];
if ((NM.meses || []).join(',') !== MESES12.join(',')) fallos.push('Turno Jefa: el selector de mes no trae los 12 meses de 2026 (' + (NM.meses || []).join(',') + ')');
if ((NM.mesesTexto || []).join(' | ') !== MESES12_TXT.join(' | ')) fallos.push('Turno Jefa: los meses del selector no son Enero–Diciembre 2026 (' + (NM.mesesTexto || []).join(' | ') + ')');
if (!NM.meses || NM.meses.indexOf(NM.mesPorDefecto) < 0 || NM.mesPorDefecto !== NM.nominaMesDeSemana || NM.mesPorDefecto !== NM.mesEsperado) {
  fallos.push('Turno Jefa: el mes por defecto del PDF no es el de la semana que se ve (' + NM.mesPorDefecto + ' / semana ' + NM.mesEsperado + ' / ' + NM.nominaMesDeSemana + ')');
}
/* los incrustados son válidos de verdad: firma, final y tamaño razonable (sin cifras fijas) */
if (!(NM.excelTam > 20000) || NM.excelFirma !== 'PK' || NM.excelTipo !== 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet') {
  fallos.push('Turno Jefa: el Excel incrustado no es un xlsx válido (tamaño ' + NM.excelTam + ', firma ' + NM.excelFirma + ', tipo ' + NM.excelTipo + ')');
}
for (const slug of MESES12) {
  const p = (NM.pdfs || {})[slug] || {};
  if (!(p.tam > 10000) || p.firma !== '%PDF' || !/%%EOF/.test(p.cola || '') || p.tipo !== 'application/pdf') {
    fallos.push('Turno Jefa: el PDF incrustado de ' + slug + ' no es válido (tamaño ' + p.tam + ', firma ' + p.firma + ', final ' + JSON.stringify((p.cola || '').slice(-8)) + ')');
  }
}
const DESC = NM.descargas || [];
const dX = DESC[0] || {}, dP = DESC[1] || {};
if (DESC.length !== 2) fallos.push('Turno Jefa: los botones de nóminas no ofrecen las 2 descargas (Excel y PDF) (' + DESC.length + ')');
if (dX.nombre !== 'resumen-mensual-horas.xlsx' || dX.tam !== NM.excelTam || dX.tipo !== NM.excelTipo) fallos.push('Turno Jefa: «Crear Excel» no descarga resumen-mensual-horas.xlsx (' + JSON.stringify(dX) + ')');
const SLUGP = NM.slugPrueba || 'julio';
if (dP.nombre !== 'resumen-nominas-' + SLUGP + '-2026.pdf' || dP.tam !== ((NM.pdfs || {})[SLUGP] || {}).tam || dP.tipo !== 'application/pdf') {
  fallos.push('Turno Jefa: «PDF del mes» no descarga el PDF del mes elegido (' + JSON.stringify(dP) + '; esperaba ' + SLUGP + ')');
}
if (!NM.etiquetaPrueba || (NM.aviso || '').indexOf('PDF de ' + NM.etiquetaPrueba + ' descargado') < 0) fallos.push('Turno Jefa: el aviso tras el PDF no dice qué se ha descargado (' + NM.aviso + ')');

console.log(fallos.length ? '\n   FALLOS: ' + fallos.join(' | ') : '\n   TODO BIEN');
process.exit(fallos.length ? 1 : 0);

# MalatoGestión · instrucciones para el Harness de la Jefa

> **Para la Jefa:** guarda este fichero en la raíz del proyecto. Los agentes que leen `AGENTS.md` (DeepSeek Harness y similares) lo cargan solos. Si quieres que el estilo de trabajo se aplique también a tus otros proyectos, copia la sección «Estilo de trabajo» a `~/.dsh/AGENTS.md`.
>
> **Para el agente:** aplica estas instrucciones en todo el proyecto. Lo que diga el usuario en la conversación manda sobre este fichero. Si algo no está aquí, búscalo en el repo; no lo inventes. Comprueba siempre el estado real antes de actuar.

## Estilo de trabajo

- Responde en español, directo y breve: ve al grano y no repitas lo ya dicho.
- Reutiliza la conversación y los resultados de herramientas. No releas ficheros largos completos si basta un rango o una búsqueda acotada; no repitas búsquedas ni pruebas ya hechas.
- Haz las pruebas necesarias para verificar cada cambio, pero no repitas las que ya hayan pasado sin motivo.
- Prioriza cambios concretos y verificables. Al terminar, resume en pocas líneas qué se ha hecho y cómo se comprobó.
- Pide solo lo imprescindible; si una duda bloquea, haz una pregunta corta.
- No toques datos de producción ni ficheros ajenos al encargo sin necesidad.
- El usuario valora ver una **muestra en móvil** antes de tocar producción. Si pide una muestra o un prototipo, no despliegues en producción.
- No despliegues a producción sin que el usuario lo pida o lo confirme.

## Contexto del proyecto

- **MalatoGestión** es la app de gestión de **Tienda Malato** (tienda y asador): tareas del día, panes, turnos, retirados/reclamaciones, notas, encargos, informes, personal…
- Roles: **Tienda 1–3**, **Coordinación 1–2**, **Jefa** (gerencia) y **Asador** (as1, as2…). La Jefa lo administra todo; Tienda y Coordinación usan la app.
- **Producción es real**: datos de la tienda, fotos, marcas, turnos y registros. No es un entorno de pruebas.
- La app es una sola página generada; el servidor y el núcleo se despliegan en la OrangePi. El Asador es una app aparte en el puerto 8080.
- La Jefa no es desarrolladora: explícale los cambios en lenguaje claro y, si afectan a la pantalla, enséñale una captura o muestra.

## Seguridad y datos (importante)

- **Nunca** muestres ni incluyas en respuestas, capturas, commits o ficheros: PINs, contraseñas, tokens ni datos personales. Tampoco leas ni imprimas `.datos/claves.json`, `.pin`, `.pin-prueba`, `.workers-pin` ni `.workers-secret`.
- No toques producción (`.datos/estado.json`, `claves.json`) sin necesidad. Para borrar o cambiar datos reales: confirma con el usuario, haz copia y usa los endpoints de la app.
- No metas datos de prueba en producción. Para probar, usa un entorno aislado (ver «Cómo probar»).
- No uses el Asador de producción para pruebas de escritura; si necesitas sus datos, solo lectura o un simulador local.
- No edites `docs/nube/public/index.html` a mano: es generado. No edites el base64 de Turno: se regenera desde su fuente.
- No hagas deploy sin copia de seguridad y sin verificar después versión, `/api/estado` y servicios.
- No expongas nombres reales de trabajadoras, clientes ni direcciones en capturas ni manuales.
- No borres ficheros sin comprobar la ruta; no uses `rm -rf` sobre rutas dudosas.
- No subas a Git capturas o prototipos no pedidos de `docs/informes/`; no borres los que ya hay sin necesidad.
- No tomes decisiones de negocio por tu cuenta (horas de contrato, precios, festivos, altas/bajas…). Si falta un dato, pregunta o déjalo pendiente.

## Mapa del proyecto

- `.tools/generar-nube.py`: generador de la app (HTML, CSS y JS) y `VERSION`. Aquí se cambia la app principal.
- `docs/nube/public/index.html`: app generada. **No editar a mano.**
- `docs/nube/servidor-local.mjs`: servidor local; rutas propias (trabajadores, festivos/cocina del Asador, catálogo, actividades…), claves y proxy al Asador.
- `docs/nube/netlify/functions/nucleo.js`: núcleo compartido (marcas, retirados, reclamaciones, turnos, notas, copias…).
- `docs/nube/extras/*.js`: extras que se inyectan en la app (Actividades, catálogo de panes, panel del Asador). Si añades uno nuevo, regístralo en `servidor-local.mjs` y en `workers-gateway.mjs`.
- `docs/turnos/propuesta-dias-A.html`: tabla semanal de Turno de la Jefa. Va embebida en la app; si la cambias, **regenera** la app.
- `docs/turnos/datos-cuadrante-*.json`: cuadrante base de 2026–2027.
- `docs/informes/`: manuales, muestras y capturas. El manual de Retirados/Reclamados es `manual-retirados-reclamados.pdf` / `.html`; si cambias ese flujo, actualízalo.
- `docs/nube/public/` y `docs/nube/extras/`: lo que se sirve en producción.
- Documentación de negocio: `docs/EMPIEZA-AQUI.md`, `docs/MANUAL.md`, `docs/DECISIONES.md`, `docs/DEBUG.md`, `docs/RRHH-TURNOS.md`, `docs/HORAS-ANUALES.md`, `docs/turnos/LEEME.md`, `docs/INSTALACION-ORANGE-PI.md`.

## Reglas de negocio que conviene conocer

- **Retirados/Caducados**: cualquier trabajador puede apuntar un retirado. **Reclamar es solo de Jefa y coordinación**; Tienda no ve la casilla «Reclamado». Las listas «Listado activo» y «Reclamados» muestran todos los días (no hay buscador por fechas), ordenadas por **fecha de entrada, lo más nuevo arriba**. Se mantienen filtros de motivo y destino. La ficha de reclamación guarda fecha, quién la realizó, motivo, respuesta del proveedor y fecha prevista. Endpoints: `/api/retirado-reclamar` y `/api/retirado-desreclamar` (solo Jefa/coordinación).
- **Turno**: las horas de contrato son **anuales, por persona, incluida la Jefa (YO)**. La Jefa las edita en **Jefa → Turno → «Horas de contrato»** (2026/2027) y se guardan en `turnos.contratos`; solo Jefa puede cambiarlas (`POST /api/turnos/contratos`, con su cookie). 2026 viene con las horas conocidas; 2027 empieza pendiente hasta que lleguen de la gestoría. La columna CONTRATO compara el total estimado del año con las horas de contrato. **Numeración de semanas (D-423): es por año.** La semana 1 de 2027 es la del 28/12/2026 (que ya sale como Semana 53 de 2026) y la del 4/1/2027 es la **Semana 2**. Las etiquetas de rango de «Varias semanas» usan `SEMANAS[w].numero` y el año (`etiquetaRango`): «Semana 2 a Semana 9 de 2027»; al cruzar el año, «Semana 52 de 2026 a Semana 4 de 2027». No volver a usar `índice + 1`.
- **TrabajadorAs**: la Jefa ve a todas las trabajadoras por puesto (Tienda, Coordinación, Jefa y Asadores) en **Jefa → TrabajadorAs**, con alta, edición (nombre y contraseña; a la Jefa solo se le cambia el nombre) y baja. Solo la Jefa puede cambiar la lista (`POST /api/trabajadores` y `DELETE /api/trabajadores/<id>` con su cookie); el alta de Asador sin `puesto` se mantiene por compatibilidad. El login muestra las trabajadoras reales de `claves.json`, no plazas fijas. A la Jefa no se le puede dar de baja y su clave del logo no se cambia aquí. Si se da de baja una Tienda/Coordinación, la siguiente alta de ese puesto ocupa la plaza libre (para conservar su fila y su contrato de Turno); los Asadores van al siguiente número. Cada ficha muestra **horas de contrato y balance anual** (estimado con la base y las ediciones de Turno; 2027 sale pendiente hasta cargar contrato). Asadores y plazas fuera del cuadrante salen como «sin contrato en Turno». El cálculo está en `horasAnualesTurno` y los contratos por defecto en `TRAB_CONTRATO_DEF`; si cambia el cálculo o los valores por defecto de Turno, actualízalos también ahí.
- **Asador**: el botón del login aparece solo si hay al menos un Asador dado de alta en **Jefa → TrabajadorAs**; no depende del día. Los días de Asador son sábados, domingos y los festivos de la app del Asador (Cocina). Si hoy no es día activo, al entrar ofrece el último y el próximo día de Asador y la Agenda. El resumen total de ventas lee los entregados de Cocina (`/api/asador/cocina?fecha=`), con OK/No OK por producto, número contabilizado en los No OK, confirmación por día y opción de deshacer.
- **Malato 2027**: es el espacio aislado de pruebas (antes «Modo prueba»). No toca los datos reales.
- **Estado actual**: a 29/12/2026, producción en **v185**. Comprueba siempre la versión real antes de asumirla.

## Cómo cambiar y publicar

1. Mira el estado real: `git status`, versión actual y últimos commits. No asumas que lo que decía una conversación anterior sigue vigente.
2. Edita la fuente: `.tools/generar-nube.py` para la app; `servidor-local.mjs` para el servidor; `nucleo.js` para el núcleo; `docs/turnos/propuesta-dias-A.html` para Turno; `docs/nube/extras/` para extras.
3. Si el cambio es visible, sube `VERSION` en `.tools/generar-nube.py` (`v-AAAA-MM-DD-NNN`).
4. Regenera: `python3 .tools/generar-nube.py`. Comprueba la sintaxis del JS generado.
5. Prueba en un entorno aislado (ver abajo). Si es UI, en móvil y con captura.
6. Commit y push a `main`.
7. Deploy en la OrangePi:
   - Copia de seguridad en `/opt/malato-gestion/.copias/deploy-AAAA...` (index, servidor, núcleo, extras y, si se toca, `estado.json`; si se tocan trabajadoras, incluye también `claves.json`, sin leer ni mostrar su contenido).
   - Instala `public/index.html`, `servidor-local.mjs` y/o `netlify/functions/nucleo.js` según lo que haya cambiado. El servidor local importa `nucleo.js`: si cambia el núcleo, hay que desplegar **los dos**.
   - `systemctl restart malato-gestion` y `systemctl restart malato-workers-gateway`.
   - Verifica: servicio activo, versión `v-...` en 3001, `/api/estado` con datos intactos, gateway sirviendo la versión nueva y Asador en 8080 vivo.
   - Si algo no se ve, recuerda: el gateway cachea el HTML por fecha de modificación; si es necesario, reinícialo. La app no tiene service worker; el iframe de Turno puede quedarse en memoria hasta recargar.
   - Si tu Harness no tiene acceso SSH a la OrangePi, no simules el despliegue: deja el cambio probado y avisa. Los datos de acceso están en `docs/INSTALACION-ORANGE-PI.md`; no los compartas ni los incluyas en capturas.
8. Al terminar, resume qué se ha cambiado, cómo se ha probado, versión, copia de seguridad y commit.

## Cómo probar

- **Entorno aislado**: copia `docs/nube/{public,extras,netlify,servidor-local.mjs}` a una carpeta temporal, crea un `.datos` sintético (claves de prueba y `estado.json`) y un `.pin` de prueba; arranca `node servidor-local.mjs <puerto>` en un puerto distinto de 3001. No uses el `claves.json` real.
- **UI**: Playwright en viewport móvil (por ejemplo 412×915), con claves de prueba. Revisa las capturas antes de enseñarlas: sin PINs, sin nombres reales, sin datos personales.
- **Asador**: si necesitas sus endpoints, simula en 8080 un `/api/holidays` y `/api/kitchen` con datos de ejemplo. No lo hagas contra el Asador real en escritura.
- **APIs**: prueba con cookie de Jefa de prueba o con `quien` de prueba; comprueba `/api/estado`/`/api/turnos` después. No repitas pruebas que ya hayan pasado.
- **Permisos**: si una acción es solo de Jefa, compruébala también sin su cookie o con un usuario de Tienda (debe rechazarla).
- **Migraciones/estado**: si tocas el formato, comprueba que los datos reales existentes se siguen leyendo; no los sobrescribas.

## Para saber más

- Decisiones y cambios: `docs/DECISIONES.md`.
- Índice de documentación técnica: `docs/DEBUG.md` y `docs/EMPIEZA-AQUI.md`.
- Convenio, horas y contratos: `docs/RRHH-TURNOS.md`, `docs/HORAS-ANUALES.md`.
- Turnos y nóminas: `docs/turnos/LEEME.md`, `docs/turnos/PUBLICACION.md`.
- Instalación y OrangePi: `docs/INSTALACION-ORANGE-PI.md`.

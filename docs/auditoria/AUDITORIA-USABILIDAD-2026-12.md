# Auditoría de producto y usabilidad · Malato Gestión

**Fecha:** 7 de diciembre de 2026  
**Alcance:** aplicación de gestión de la tienda (app viva en `docs/nube`), arquitectura modular en `packages/` + `apps/`, documentación de producto y pruebas.  
**Objetivo:** detectar por qué la complejidad de gestión empieza a trasladarse a la experiencia de las usuarias y proponer una forma de crecer sin que la pantalla de trabajo se llene de funciones.

---

## 1 · Resumen ejecutivo

La aplicación **funciona** y la base de conocimiento del negocio es excepcional: 224 tareas descritas con las palabras de la propiedad, menús grandes para tablet, progreso, avisos de guardado y una lógica de turnos y sustituciones muy pensada. El problema no es la cantidad de funciones: es **cómo se incorporan a la pantalla**.

La complejidad se está escapando por cuatro puertas:

1. **La pantalla principal es un menú de funciones**, no una respuesta a «¿qué hago ahora?». Hoy tiene 6 botones para Tienda y Coordinación, 5 para Gerencia, más 6 paneles de avisos. La cocina añadirá otro grupo (D-291/D-295). Cada función nueva añade un botón; cada botón nuevo es una decisión más para la persona que entra a trabajar.
2. **No hay una separación entre operación y gestión.** La lista diaria de tareas lleva「✎ cambiar」en cada tarea, controles de partes, producto, cascadas, pasar a otro día y «quién lo marcó». Cosas que son de coordinación o gerencia aparecen en la pantalla de quien está reponiendo.
3. **El modelo de roles no coincide con la realidad.** La propiedad decidió que los roles son **sombreros** (D-39) y que el login debe separar «quién eres» de «qué haces hoy» (D-205). La app viva pide **puesto + número** y deja entrar como Tienda o Coordinación sin PIN; la Jefa entra por un logo escondido con una clave compartida. El nuevo RBAC también tiene un **rol único** por sesión. La cocina, las sustituciones y la gerencia que hace de coordinadora no caben en ese molde.
4. **Hay dos productos en el repositorio.** La app viva es un HTML generado de 4.367 líneas (generador de 4.567), desplegado en Cloudflare, con 43 scripts de prueba manual. El «Bloque 0» modular (`packages/`, `apps/api`) tiene una arquitectura muy cuidada, pero **no tiene interfaz ni persistencia real**, y los módulos de catálogo, pedidos y analítica solo tienen migraciones. La documentación se contradice: el `README` describe la app viva; el `MANUAL` dice que «hoy no hay interfaz gráfica» (línea 135). Mantener dos productos duplica el coste y garantiza que la complejidad crezca.

**La tesis de esta auditoría:** la app no necesita más pantallas; necesita **menos destinos y mejor jerarquía**. La gestión debe vivir detrás, con sus tablas y sus filtros. La operación debe vivir delante, con **una sola pantalla «Mi día»**, tarjetas grandes y una acción principal por tarjeta. Los roles deben ser sombreros que se ponen y se quitan, no un botón de login que te encierra.

**Recomendación principal:** elegir **un solo producto** y construir una **separación clara Operación / Gestión**, con un presupuesto de navegación (máximo 5 destinos por rol) y un piloto de 2 semanas con 3 personas antes de migrar más funciones.

---

## 2 · Método y evidencias

Se revisaron:

- La app viva: `docs/nube/public/index.html` (4.367 líneas), `docs/nube/netlify/functions/nucleo.js`, `docs/nube/cloudflare/worker.js`.
- El generador: `.tools/generar-nube.py` (4.567 líneas) y la carpeta `.tools/` (43 scripts `probar-*.mjs`).
- La arquitectura nueva: `packages/contracts`, `packages/core`, `packages/module-*`, `apps/api`, `apps/web/ROADMAP-SHELL.md`.
- La documentación: `README.md`, `docs/MANUAL.md` (642 líneas), `docs/EMPIEZA-AQUI.md`, `docs/DECISIONES.md` (295 decisiones), `docs/ARQUITECTURA-MODULOS.md`, `docs/ADOPCION-NESTJS-REACT.md`, `docs/NUBE.md`.
- La base de datos: `db/README.md`, `db/seed/001_demo_store.sql`, migraciones de 8 módulos.
- Las pruebas: `node tools/run-tests.mjs` (7/7 ficheros, 42 tests en verde) y `node tools/check-boundaries.mjs` (47 ficheros, 0 violaciones).

Indicadores que resumen el estado:

| Indicador | Dato | Fuente |
|---|---:|---|
| Tareas descritas en la app viva | **224** | `DATOS` en `.tools/generar-nube.py` (línea 153) |
| Tareas en el Excel de la propiedad | 220 | `docs/EMPIEZA-AQUI.md` §5 |
| Botones en el menú de Tienda / Coordinación / Gerencia | **6 / 6 / 5** | `MENU_POR_PUESTO`, `index.html` 4012–4036 |
| Paneles de aviso en la portada | **6** | `pintaMenu`, `index.html` 4086–4087 |
| Proveedores / teléfonos | **31 / 59** | D-290, `docs/DECISIONES.md` |
| Productos en la semilla de base de datos | 30 | `db/README.md` |
| Productos de fruta y verdura clasificados | 104 | D-157 |
| Personas en plantilla | 6 | `docs/MANUAL.md` |
| Decisiones documentadas | 295 | `docs/README`/`DECISIONES.md` |
| Líneas de la app viva / del generador | **4.367 / 4.567** | `wc -l` |
| Scripts de prueba de la app viva | **43** | `.tools/probar-*.mjs` |
| Tests de la arquitectura nueva | **42 en 7 ficheros** | `tools/run-tests.mjs` |
| Módulos nuevos con servicio | **6 de 9** | tasks, inventory, pos, notify, store-context, healthcheck |
| Módulos nuevos sin servicio | 3 | catalog, orders, analytics (solo migración) |
| Interfaz nueva construida | **0 %** | `apps/web/` solo tiene el plan |

---

## 3 · Mapa actual: dos productos que no se hablan

| | **App viva (nube)** | **Bloque 0 modular** |
|---|---|---|
| Dónde vive | `docs/nube` (HTML generado + Worker + KV) | `packages/` + `apps/api` |
| Usuarias | La tienda real (Tienda, Coordinación, Jefa) | Nadie todavía |
| Interfaz | HTML generado, una sola página | `apps/web` es solo un roadmap |
| Datos | KV + estado en JSON; datos de tareas dentro del generador | En memoria; PostgreSQL solo en migraciones |
| Funciones | Tareas, panes, encargos, llamadas, cascadas, tahona, informes, turnos, asador | Tareas, stock, caja, avisos, healthcheck |
| Roles | `tienda`, `coordinacion`, `gerencia` | `OPERADORA`, `COORDINADORA`, `GERENCIA` |
| Pruebas | 43 scripts manuales | 42 tests automáticos |
| Despliegue | Manual: `generar-nube.py` + `wrangler` | No desplegado |

**El problema no es que existan las dos cosas; es que las dos crecen.** La app viva recibe cambios (pan, encargos, calendario) mientras el Bloque 0 construye otro producto. Los módulos nuevos no cubren las funciones que la tienda ya usa, y la app viva no usa el motor de módulos. Sin una decisión explícita, la complejidad se reparte entre dos bases de código y la usuaria acaba viendo la peor versión de ambas.

---

## 4 · Qué ve la usuaria hoy

### 4.1 Entrada

- Pantalla «¿En qué puesto estás?» con **Tienda** y **Coordinación**; después se elige el número (1–3 en tienda, 1–2 en coordinación) y se pulsa Entrar. **No hay PIN** para estos puestos.
- La **Jefa** entra tocando el logo y escribiendo una clave compartida que dura hasta las 15:00.
- La identidad es un **puesto fijo**: `quien.puesto` decide el menú, los permisos de facto y las tareas que se ven. No se puede cambiar de sombrero a media jornada.

### 4.2 Portada

- Cabecera con logo, «Tienda Malato», puesto y fecha, persona y barra de progreso.
- **Seis paneles de aviso** antes del menú: plantilla, cascada, edición, encargos, extras, «para arreglar».
- **Menú de botones** con dibujo y contador: Calendario, Registro de panes, Tareas extra, Mañana, Tarde, Cierre (Tienda); Calendario, Panes, Extra, Apertura, El día, Cierre (Coordinación); El día, Turno, Calendario, Panes, Extra (Gerencia).
- Cada sección tiene su propia navegación interna y un botón «◀ Menú» para volver. No hay barra global ni búsqueda.

### 4.3 Tarea

Cada tarea puede tener: casilla, partes (subchecklists), nota, producto de limpieza (solo en tareas de desinfectar), desplegable de opciones (bollería), «quién lo marcó», línea de cascada, menú «pasar a otro día» y botón **✎ cambiar**. El bloque se pliega y muestra «3 de 12». El estado se guarda con un aviso.

### 4.4 Gestión

- **Encargos**: alta en calendario, serie de entregas, aviso de pedir, resumen por días, WhatsApp al proveedor.
- **Llamadas**: 31 proveedores por letras, 59 teléfonos, llamar y apuntar la respuesta.
- **Tahona / panes**: entrada y devolución, informe por rango, corrección de un día.
- **Recuento del lunes**: tienda apunta, coordinación valida.
- **Turnos**: cuadrantes, ausencias, sustituciones.
- **Gerencia**: caja, pedidos, ofertas, informes, banca.
- **Asador**: documentos por producto; la cocina todavía no existe como puesto.

La app viva es, en la práctica, **una herramienta de operación con una capa de gestión cosida a botones**. Lo que la propiedad llama «gestión» no tiene una pantalla propia: se reparte entre secciones y avisos.

---

## 5 · Hallazgos

### H1 · La navegación crece por funciones, no por intenciones — **Alta**

La portada es un menú de funcionalidades. Cada función nueva (cocina, productos, proveedores, pedidos, ofertas, turnos) se convierte en un botón o en un panel de aviso. La propia decisión D-284 fija seis botones para Tienda/Coordinación; la cocina añadirá otro grupo (D-291/D-295). Con productos y proveedores creciendo, el menú no puede ser el índice del producto.

**Consecuencia:** la persona que entra a trabajar tiene que **elegir una función antes de saber qué hacer**. El sistema le pide recordar la estructura de la app, no la tarea.

**Evidencia:** `MENU_POR_PUESTO` (`index.html` 4012–4036); `pintaMenu` (4083–4103); D-284, D-291, D-295.

### H2 · La portada mezcla trabajo y avisos de gestión — **Alta**

Antes del menú se apilan seis paneles: plantilla, cascada, edición, encargos, extras y «para arreglar». Son cosas distintas con la misma prioridad visual. La propiedad pidió que los avisos se quedaran en la pantalla de botones «porque si no entras no los ves» (D-284); el efecto es que **la portada es un tablón de anuncios**, no un plan de trabajo.

**Consecuencia:** cada nuevo aviso compite con las tareas; la persona aprende a ignorar banners. La app ya tiene un patrón de «aviso gordo» y varios mini-avisos; no hay una bandeja única.

**Evidencia:** `pintaMenu` (4086–4087); estilos `.aviso`, `.aviso-mini`, `panelEncargos`; D-284.

### H3 · La ficha de tarea mezcla operación y gestión — **Alta**

La lista diaria incluye `✎ cambiar` en cada tarea, controles de cascada, «pasar a otro día» y partes. Cambiar el texto de una tarea es una acción de coordinación/gerencia, no de quien está reponiendo; sin embargo, está en la misma fila. La app tiene tres puertas para crear/modificar cosas (plantilla, cascada, edición) y la propiedad ya documentó fallos por botones que se pintan en una pantalla y no en otra (D-275, D-277).

**Consecuencia:** la tarea se convierte en un formulario; el gesto principal (marcar hecho) compite con acciones secundarias. Es la definición de complejidad que se traslada.

**Evidencia:** `index.html` 1131–1135 (cada tarea con `✎ cambiar`); D-275; D-277; `panelPlantilla`, `panelCascada`, `panelEdicion`.

### H4 · Los roles son puestos, no sombreros — **Alta**

La realidad: la gerencia hace de coordinadora, la coordinadora de tienda, la cocinera puede coordinar (D-39, D-110, D-136, D-205). La app: una persona elige **un** puesto y **un** número al entrar; no hay cambio de sombrero; la Jefa es un caso especial escondido. El nuevo RBAC también modela **un rol por sesión** (`SessionUser.role`), aunque la política de permisos sea jerárquica. La cocina no existe en `ROLES` (solo hay 3).

**Consecuencia:** la persona que hoy hace dos papeles no puede ver las dos listas; la que sustituye tiene que salir y entrar; la cocina obligará a otro parche. Además, el login sin PIN para Tienda/Coordinación es un riesgo de suplantación y no da trazabilidad fiable.

**Evidencia:** `index.html` 609–645 (login sin PIN), 647–692 (Jefa escondida); `packages/contracts/src/rbac.ts` (3 roles, `SessionUser.role`); D-39, D-205, D-291/D-295.

### H5 · La gestión no tiene pantalla; los datos viven en el generador — **Alta**

Los productos y proveedores son el crecimiento natural, pero no hay una pantalla de gestión: los proveedores se cargan como agenda y se navegan por letras; los productos de fruta/verdura son una decisión documentada (D-157) que acaba en desplegables; el catálogo de productos está pendiente (D-280). Los datos de las 224 tareas viven **dentro de `generar-nube.py`** y se inyectan en el HTML; añadir una tarea, un producto o un proveedor no es una operación de gestión, es un cambio de código y un despliegue.

**Consecuencia:** la complejidad de datos se convierte en complejidad de desarrollo; la app no puede crecer en productos/proveedores sin que alguien edite el generador. La nueva arquitectura tiene migraciones de `catalog` y `orders`, pero **no tiene servicios ni interfaz**.

**Evidencia:** `DATOS` en `.tools/generar-nube.py` (153), `__DATOS__` en el HTML; `packages/module-catalog` y `module-orders` solo con migración; D-280, D-157, D-290.

### H6 · La cocina añadirá otro menú, no otra forma de trabajar — **Alta**

D-291 y D-295 deciden que Cocina será un **puesto aparte con su menú** y que «lo ve todo el mundo». La cocina no necesita un menú de funciones: necesita **su día** (asador, temperaturas, tiempos, limpieza) y sus guías. Si se resuelve con otro grupo de botones, la portada de todas las personas crece otra vez.

**Consecuencia:** el patrón se repite: cada colectivo nuevo = otro grupo de botones. La cocina es la prueba de que la navegación actual no escala.

**Evidencia:** D-291, D-295; `MENU_POR_PUESTO`; `docs/asador/`.

### H7 · Mantenibilidad: la app viva es un monolito generado — **Alta**

4.367 líneas de HTML con CSS y JS inline, 174 funciones, datos embebidos, generadas por 4.567 líneas de Python; 43 scripts `probar-*.mjs`; sin CI; despliegue manual. Los propios documentos reconocen fallos por botones duplicados, nombres que se pisan y paneles que no se pintan en todas las pantallas (D-275, D-276, sección «normas»). No es un problema estético: es la causa de que cada cambio de interfaz sea caro y frágil, y de que la complejidad se acumule.

**Consecuencia:** cuanto más crece el producto, más lento es cambiar la pantalla; el equipo compensa con más parches y más avisos, justo lo que la propiedad nota.

**Evidencia:** `wc -l`, `grep -c "function "` (174), 43 scripts, ausencia de CI, D-275/D-276.

### H8 · La arquitectura nueva es buena, pero hoy es otro producto — **Alta**

El Bloque 0 tiene ideas sólidas: núcleo sin framework, manifiestos, fronteras R1–R6, tests, RBAC, eventos. Pero no tiene interfaz, no tiene persistencia real, sus módulos no cubren las funciones de la app viva y sus rutas previstas (`/reglas`, `/stock`, `/caja`) son otro vocabulario. El `MANUAL` dice «hoy no hay interfaz gráfica» (línea 135), mientras el `README` presenta la app viva desplegada. Esa contradicción es el síntoma: **no hay una decisión de producto sobre cuál es la app**.

**Consecuencia:** se construye un segundo producto mientras el primero se mantiene; la migración no está planificada por funciones, sino por capas. El riesgo no es técnico, es de enfoque.

**Evidencia:** `apps/web/ROADMAP-SHELL.md` (solo plan); `packages/module-catalog`/`orders` sin servicio; `MANUAL.md` 135; `README.md` 1–47; `ADOPCION-NESTJS-REACT.md` 29.

### H9 · La complejidad de gestión está bien encapsulada, pero no debe asomar — **Media**

El motor de reglas, el bus de eventos, el outbox y el RBAC son complejidad **interna**. La auditoría no propone eliminarlos: propone que no se conviertan en pantallas para la tienda. La ruta `/reglas` para Gerencia y los permisos `RULES_*` son potentes, pero en una tienda de 6 personas el valor está en **simular y entender**, no en editar JSON. La UI debe ofrecer «si pasa esto, haz esto» con nombres del negocio, no `facts`/`actions`.

**Evidencia:** `docs/ARQUITECTURA-MODULOS.md` (facts/actions/ECA); `module-tasks/manifest.ts` (ruta `/reglas`); `ROADMAP-SHELL.md` (tablero, reglas).

### H10 · Operación y gestión comparten lenguaje y atajos — **Media**

«Cascada», «partes», «encargos», «recuento», «visto bueno», «tahona», «guion», «plantilla» son términos del negocio, no de la app; están bien para la propiedad, pero un nuevo fichaje necesita aprenderlos. La app no tiene onboarding ni ayuda contextual por tarea (la «pata de conocimiento» está diseñada, no construida). La gestión añade más términos: proveedor, producto, lote, merma, regla, permiso.

**Consecuencia:** la formación depende de las personas mayores; el crecimiento de funciones aumenta la curva de entrada.

**Evidencia:** `docs/MANUAL.md` (glosario disperso); `parts`/`cascada`/`encargos` en `index.html`; D-46 (guías por tarea, pendiente).

### H11 · Sin búsqueda, sin filtros y sin acciones en lote — **Media**

La app navega por menús, letras y fechas. Con 31 proveedores y 224 tareas aún se sostiene; con más proveedores, productos y pedidos, la navegación por letras y los desplegables se vuelven lentos. No hay búsqueda global («¿dónde está X?»), ni filtros por proveedor/producto, ni acciones en lote.

**Evidencia:** `proveedores` por letras (`index.html` 3360+); menús; sin `search` global; `ROADMAP-SHELL` no incluye búsqueda.

### H12 · El modelo de datos nuevo no cubre el negocio actual — **Media/Alta**

Los módulos nuevos cubren tareas, stock, caja y avisos, pero no **catálogo, pedidos, proveedores, pan, tahona, encargos, turnos, informes**. Las migraciones de `catalog` y `orders` son solo el esqueleto. Si la migración avanza por capas técnicas y no por funciones, la app viva seguirá siendo la única que hace el trabajo real, y la nueva quedará como demo.

**Evidencia:** `packages/module-*` (servicios solo en tasks/inventory/pos/notify/healthcheck/store-context); `module-catalog`/`orders` solo migración; `ROADMAP-SHELL`.

### H13 · El despliegue y las pruebas no acompañan el crecimiento — **Media**

Generación manual + `wrangler`, sin staging ni CI; 43 pruebas manuales de UI, algunas de un solo caso; los errores se descubren en producción. El nuevo sistema sí tiene tests, pero no cubre la UI real. La app viva no tiene pruebas end-to-end de los 10 caminos críticos, ni snapshots visuales.

**Evidencia:** `docs/EMPIEZA-AQUI.md` §8 (publicación); `.tools/probar-*.mjs`; no `.github`/CI; tests nuevos 42.

### H14 · Lo que ya funciona bien (no romperlo) — **Fortaleza**

- Botones grandes y colores claros, pensados para tablet y para gente de pie.
- Progreso por bloques y «3 de 12»: da sensación de avance.
- Aviso de guardado y punto de sincronización: la usuaria sabe si se guardó.
- Lenguaje del negocio, no de la informática, en las tareas.
- La documentación de decisiones y el conocimiento del negocio son un activo enorme.
- El núcleo nuevo tiene fronteras verificadas y 42 tests; es una buena base para el futuro.
- La decisión de roles como sombreros y de no comparar personas está bien pensada; falta implementarla.

---

## 6 · Recomendaciones

### 6.1 Decisión de producto (P0, antes de seguir)

**Elegir un solo producto.** Mi recomendación: converger en la arquitectura modular, pero **por funciones y con la app viva como referencia**, no por capas. Mientras la shell nueva no cubra los caminos críticos, la app viva sigue siendo la app; no se le añaden más funciones de primer nivel sin pasar por el filtro de usabilidad.

Tres opciones:

| Opción | Qué implica | Riesgo |
|---|---|---|
| **A. Converger (recomendada)** | Congelar funciones nuevas de la app viva; construir la shell por caminos críticos; migrar datos y pantallas en 2–3 trimestres | Lento; hay que sostener la app viva mientras tanto |
| **B. Evolucionar la app viva** | Poner una capa de navegación y componentes sobre el HTML generado; usar el núcleo nuevo solo como backend | No resuelve el monolito; el generador sigue creciendo |
| **C. Seguir con dos** | Mantener app viva y Bloque 0 en paralelo | Duplica coste y garantiza complejidad; **no recomendada** |

### 6.2 Presupuesto de navegación y separación Operación / Gestión (P0)

- **Máximo 5 destinos por rol** (incluido «Mi día»). No se añade un destino sin quitar o fusionar otro.
- **Operación**: «Mi día», «Pedidos», «Avisos», «Yo». Todo lo demás, dentro.
- **Gestión**: catálogo, proveedores, pedidos, equipo/sombreros, reglas, informes, ajustes. Solo para quien tiene el permiso; nunca en la portada de operación.
- **Cocina**: su «Mi día», sus guías y sus tareas; no un menú nuevo de funciones.
- **Gerencia**: «Hoy» + «Gestión»; los informes y la configuración viven en Gestión, no en la portada de la tienda.

### 6.3 «Mi día» como pantalla principal (P0/P1)

Sustituir el menú por una pantalla que responda a «¿qué hago ahora?»:

1. **Cabecera**: saludo, persona, sombrero activo, turno y progreso del día.
2. **Ahora**: 1–3 tarjetas de lo que toca (con hora o motivo). Una acción principal por tarjeta.
3. **Después**: lo que viene; se puede abrir y ver partes.
4. **Pendiente / avisos**: encargos que hay que pedir, tareas atrasadas, «para arreglar»; como tarjetas, no como seis banners.
5. **Barra inferior**: Hoy · Pedidos · Avisos · (Gestión, si procede) · Yo.
6. **Botón «+»**: crear tarea extra/encargo/cascada, con tres intenciones claras; las opciones avanzadas, detrás.

### 6.4 Ficha de tarea (P1)

- Un título grande, una foto/guía si existe, las partes como checkboxes y **un botón «Hecho»**.
- «Reportar problema» siempre visible (una acción, un motivo).
- Las acciones de coordinación (cambiar texto, cascada, reasignar) detrás de un menú «⋯» y solo para quien puede.
- Nada de `✎ cambiar` en la fila de trabajo.
- Las tareas de varias personas se ven como una sola tarjeta con «hecho por» y progreso, no como duplicados.

### 6.5 Entrada y sombreros (P0)

- **Primero la persona** (PIN o huella/tablet recordada), **después el sombrero sugerido por el turno** («Hoy entras como Tienda; ¿cambiar?»).
- Un solo login para todas; la Jefa no es un logo escondido.
- Una persona puede tener varios sombreros; el cambio de sombrero es un gesto, no un logout.
- El sombrero activo se ve siempre en la cabecera; los permisos salen de los sombreros.
- La cocina es un sombrero más; no un cuarto menú.

### 6.6 Gestión de datos (P1)

- **Catálogo**: tabla con búsqueda, EAN, proveedor, precio, stock, estado; alta rápida desde tablet; importación CSV; historial.
- **Proveedores**: ficha con contactos, horarios límite, productos, pedidos; búsqueda y filtros.
- **Pedidos**: por proveedor/día, estados (preparar, enviar, recibir), avisos; el operador solo ve «lo que toca hoy».
- **Equipo/sombreros**: personas, sombreros, turnos, ausencias, sustituciones; no un rol fijo por persona.
- **Reglas**: simulador en lenguaje de negocio («si el stock baja de X, avisa a Y»), no JSON; solo Gerencia/Coordinación.
- **Importación** de datos: productos, proveedores, tarifas; no editar el generador.

### 6.7 Alertas y avisos (P1)

- Una **bandeja única** de avisos, agrupada por tipo y por «requiere acción hoy».
- En «Mi día», como máximo **un** aviso prioritario arriba; el resto, en la bandeja.
- Nada de seis paneles compitiendo en la portada.
- Cada aviso con una acción clara y un «hecho/posponer».

### 6.8 Calidad y crecimiento (P1/P2)

- **10 pruebas end-to-end** de los caminos críticos (entrar, ver mi día, marcar tarea, partes, encargo, llamada, pan, informe, cambio de sombrero, aviso).
- **CI** y staging; despliegue reproducible.
- **Design system** mínimo (botón, tarjeta, cabecera, aviso, tabla, campo) para que las pantallas no se dupliquen.
- **Feature flags** para activar la cocina/productos sin menús nuevos.
- **Métricas de usabilidad** y un panel de producto: toques por tarea, tiempo hasta completar, errores, avisos ignorados, tiempo de formación.
- **Onboarding**: guía de 5 minutos + ayudas por tarea; glosario.
- **Accesibilidad**: foco visible, contraste, etiquetas, tamaños; probar con una persona mayor o con poca familiaridad.

---

## 7 · Arquitectura UX propuesta

```
                         ┌──────────────────────────────┐
                         │        ENTRADA / YO          │
                         │ persona + PIN + sombrero     │
                         └──────────────┬───────────────┘
                                        │
              ┌─────────────────────────┴─────────────────────────┐
              │                                                   │
      ┌───────▼────────┐                                  ┌───────▼────────┐
      │   OPERACIÓN    │                                  │    GESTIÓN     │
      │  «Mi día»      │                                  │  (permisos)    │
      │  Pedidos       │                                  │  Catálogo      │
      │  Avisos        │                                  │  Proveedores   │
      │  Tarea         │                                  │  Pedidos       │
      │  Cocina        │                                  │  Equipo        │
      └───────┬────────┘                                  │  Reglas        │
              │                                           │  Informes      │
              │                                           └────────────────┘
              └──────────────┬──────────────────────────────────┘
                             │
                    ┌────────▼─────────┐
                    │  UN SOLO BACKEND │
                    │  datos + reglas  │
                    │  sin duplicar    │
                    └──────────────────┘
```

**Principios:**

1. **Una pregunta por pantalla.** «¿Qué hago ahora?» en operación; «¿qué quiero cambiar?» en gestión.
2. **La complejidad se queda detrás.** Reglas, eventos, permisos y catálogo no se ven en la operación.
3. **Datos, no menús.** Añadir un producto o proveedor no añade un botón.
4. **Un solo camino para cada cosa.** No dos puertas para cascadas, encargos o llamadas.
5. **Sombreros, no identidades.** La persona es la misma; el sombrero cambia.
6. **Hecho visible.** Progreso, guardado y confirmación en el mismo sitio.

---

## 8 · Plan de 90 días

| Semana | Qué | Resultado |
|---|---|---|
| 0–2 | Decidir producto (A/B/C), congelar funciones nuevas de primer nivel, definir «Mi día» y los 5 destinos, elegir 3 personas piloto, medir línea base | Decisión y prototipo de papel |
| 3–4 | Prototipo navegable de «Mi día» + entrada/sombreros + ficha de tarea; probar con 3 personas (5 tareas reales) | Lista de fricciones y ajustes |
| 5–6 | Implementar «Mi día» y ficha de tarea en la app elegida; avisos como bandeja; acciones de coordinación detrás de «⋯» | Piloto interno |
| 7–8 | Catálogo y proveedores en Gestión (lectura + alta rápida); pedidos del día en operación | Datos reales sin menús nuevos |
| 9–10 | Piloto en la tienda (2 semanas) con 3 personas; medir toques, tiempo y errores; no retirar la app actual | Informe de piloto |
| 11–12 | Decidir: migrar el resto o ajustar; retirar duplicados; documentar y formar | Plan del siguiente trimestre |

**Regla de oro del plan:** no se migra una función si antes no está cubierta por «Mi día» o por Gestión; no se añade un destino sin quitar otro.

---

## 9 · Métricas para no volver a llenar la pantalla

- **Destinos de primer nivel por rol** (objetivo ≤ 5).
- **Toques por tarea** (objetivo ≤ 2 para operación; ≤ 3 para coordinación).
- **Tiempo hasta completar** una tarea estándar y una tarea con partes.
- **Errores por tarea** y **tareas que quedan sin marcar**.
- **Avisos ignorados** / tiempo hasta atender un aviso.
- **Tiempo de formación** de una persona nueva (objetivo: < 30 min para su día).
- **SUS** o encuesta de 3 preguntas cada trimestre.
- **Número de funciones nuevas que añaden un botón** (objetivo: 0 sin quitar otro).

---

## 10 · Decisiones que necesito de la propiedad

1. ¿Converger en la arquitectura nueva (A) o evolucionar la app viva (B)?
2. ¿Quién entra en el piloto de 2 semanas? (3 personas, turnos distintos).
3. ¿Los sombreros se asignan por turno desde la plantilla o los elige la persona?
4. ¿La cocina es un sombrero o un puesto? (D-291/D-295 dicen puesto; la propuesta es sombrero).
5. ¿Quién es dueño del catálogo y de los proveedores? (D-02: coordinadoras).
6. ¿Qué datos son obligatorios para un producto y un proveedor?
7. ¿Se acepta un piloto en paralelo, sin retirar la app actual, durante 2 semanas?

---

## 11 · Anexo: evidencias concretas

- **Menús:** `index.html` 4012–4036.
- **Portada con avisos:** `pintaMenu`, 4083–4103.
- **Cada tarea con ✎ cambiar:** 1131–1135.
- **Login sin PIN / Jefa escondida:** 609–692.
- **Roles:** `packages/contracts/src/rbac.ts` 7–13, 150–157.
- **Nuevo RBAC de un rol:** `SessionUser.role`; no hay `user_roles`/rol activo.
- **Datos embebidos:** `.tools/generar-nube.py` 153; `index.html` 511.
- **Módulos sin servicio:** `packages/module-catalog`, `module-orders`, `module-analytics`.
- **Sin shell:** `apps/web/ROADMAP-SHELL.md`.
- **Contradicción de documentación:** `README.md` 1–47 frente a `MANUAL.md` 135.
- **Pruebas nuevas:** 7/7 ficheros, 42 tests; `tools/run-tests.mjs`.
- **Fronteras:** 47 ficheros, 0 violaciones; `tools/check-boundaries.mjs`.
- **43 scripts de prueba viva:** `.tools/probar-*.mjs`.
- **Decisiones clave:** D-39, D-110, D-136, D-205, D-280, D-284, D-287, D-290, D-291, D-295.


---

## 12 · Simulador de la propuesta

Además del PDF, hay un **prototipo navegable** para probar la propuesta antes de tocar la app:

- Archivo: `docs/auditoria/simulador/index.html`
- Servidor local: `http://127.0.0.1:3098/`
- Atajos: `/#dia`, `/#cocina`, `/#gestion`, `/#pedidos`, `/#antes`
- Contador de toques en la barra superior para comparar recorridos.
- No usa datos reales, no guarda nada y no modifica la app.

El objetivo del simulador es que la propiedad y el equipo puedan **tocar** la propuesta (entrar, marcar una tarea, cambiar de sombrero, llamar a un proveedor, dar de alta un producto y comparar con el «antes») antes de decidir la migración.

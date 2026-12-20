# Ver varias semanas de turnos · propuesta

**Para:** la dueña de Tienda Malato
**Qué es:** un repaso de cómo se ven hoy los horarios, cuatro formatos posibles para ver **varias semanas seguidas**, una recomendación y una demo visual para probarla.
**Fecha:** diciembre de 2026

> **En una frase.** Hoy la app enseña un mes de una persona (o un día y los 7 siguientes en la pantalla de la Jefa). Lo que falta es ver **varias semanas del equipo a la vez**. Propongo una rejilla de **semanas × personas** con una tira de colores y las horas de cada semana, y el día a día al tocar una casilla. Se puede ver en `docs/turnos/multisemana.html` y en las capturas `docs/capturas/turnos-multisemana-*.png`.

---

## 1 · Lo que hay hoy

### En la app

| Dónde | Qué enseña hoy |
|---|---|
| **Calendario laboral** (menú de cada persona: Tienda, Coordinación y Jefa) | **Tu mes**, día por día, con el horario de cada día. Cada fila de semana lleva su número de ciclo (S1…S3 en tienda; S1…S4 en coordinación y Jefa). Colores: verde mañana, azul tarde, ámbar domingo y festivo, rosa vacaciones. Debajo, los festivos del mes y los avisos fijos (los horarios se pueden modificar; en verano cambian). Botones ◀ mes · este mes · mes ▶. **Solo se ve una persona y un mes.** |
| **Turno** (solo en el menú de la Jefa) | **Un día**: quién trabaja, en qué turno y cuántas horas; quién está de vacaciones y quién la cubre. Debajo, un resumen de los **7 días siguientes**. |

### Lo que ya está calculado (y se puede reutilizar)

- **6 personas**: Tienda 1, Tienda 2, Tienda 3, Coordinadora 1, Coordinadora 2 y Jefa.
- **Turnos con horas**: en tienda tres turnos que rotan (mañanas y sábado · lunes mañana y tardes · domingo entero y tardes); en coordinación y Jefa, cuatro semanas distintas.
- **Dos ruedas que giran solas**: la de tienda es de **3 semanas** y la de coordinación y Jefa de **4**; las dos combinaciones vuelven a coincidir **cada 12 semanas**.
- **Festivos de cualquier año** y **días de cierre** de tienda (25 de diciembre y 1 de enero).
- **Vacaciones apuntadas**: hoy solo hay dos ausencias cargadas, y solo una es futura (Coordinadora 2, del 28 de diciembre al 4 de enero; sin cobertura apuntada).

### Los horarios que ya existen fuera de la app

| Fichero | Qué es | Para qué sirve aquí |
|---|---|---|
| `docs/referencia/PlantillasHorarios.xlsx` | La **rotación base** real: 4 semanas de Gerencia y Encargadas y 3 de Operarias. Cada semana es un bloque: una fila por persona y una columna por día. | Es lo que la app usa hoy para calcular los turnos. |
| `docs/referencia/horarios-verano-2026-anonimizado.xlsx` | El **verano real de 2026**: 16 semanas (15 de junio a 4 de octubre), con vacaciones, libres, horas semanales y marcas de turno. | Es el mejor ejemplo de «muchas semanas»: la propiedad ya planifica así. |
| `docs/calendario-2026/calendario-2026.xlsx` | Un intento de calendario anual: una hoja por mes, otra con todas las semanas del año seguidas, resumen, festivos y vacaciones. **Su propio README dice que no vale y que no se aplique**; se guarda como registro. | Enseña el formato que la propiedad ya conoce: **semanas en bloque con una columna de horas**. |

> **Ojo, importante.** La app calcula hoy la **rotación base** de las plantillas. No tiene cargados el verano real, los ajustes de festivos ni las vacaciones de verano. La demo de este documento también usa esa rotación base: sirve para **ver el formato**, no como cuadrante definitivo.

### Lo que falta

1. Ver **varias semanas seguidas**: hoy se ve un mes de una persona, o 7 días en la pantalla de la Jefa.
2. Ver **a todo el equipo a la vez** y comparar semanas entre personas.
3. Ver **totales**: horas por semana y por persona. Hoy el calendario no suma horas por semana.
4. Ver **el ciclo completo**: con ruedas de 3 y 4 semanas, hasta las 12 semanas no se repite la misma combinación. En un mes no se llega a ver.
5. Ver las **semanas raras en su sitio**: festivos, cierres, vacaciones y cambios de verano (el calendario de hoy avisa de que en verano cambian, pero no enseña cómo).
6. **Editar** los turnos desde la app: hoy los turnos y las ausencias están fijos dentro del programa y solo se cambian tocando el programa, no desde la app.

---

## 2 · Cuatro formatos posibles

### Formato A · Tira semanal (deslizar de semana en semana)

**Cómo se ve.** Cada semana es una columna de 7 días (un color por día y el número). En una fila caben 2 o 3 semanas en el móvil; se desliza el dedo a izquierda y derecha para recorrer los meses. Tocar una semana la abre como el calendario de siempre. Otra variante es una semana por tarjeta, deslizando de una en una.

**Ventajas**
- De un vistazo se ven **muchísimas semanas**: un verano entero, o todo el año.
- Es el gesto más natural del móvil (deslizar) y la tira de colores deja ver el patrón que se repite.
- Encaja bien con la idea de «una persona a lo largo del tiempo».

**Inconvenientes**
- En el móvil las casillas quedan **muy estrechas**: caben el color y el día, pero no el horario; hay que tocar para verlo.
- Solo enseña **una persona** cada vez; no compara tienda con coordinación ni sirve para ver quién cubre a quién.
- Si se desliza mucho, se pierde la referencia de qué semana es; y el gesto de deslizar puede chocar con el del menú.
- Editar ahí es incómodo.

**Cuándo conviene.** Para mirar a una persona a lo largo de muchos meses (por ejemplo, todo el verano) o en tablet u ordenador. No como pantalla principal para el equipo.

### Formato B · Cuadrícula del mes estilo Excel

**Cómo se ve.** Como las hojas del Excel: una tabla con **una fila por persona y una columna por día**, las semanas una debajo de otra, y el mes entero. Es lo que ya se conoce de las plantillas y del calendario anual. En un ordenador o tablet, con varias semanas apiladas, se parece bastante a la hoja de siempre; en el móvil, o se arrastra de lado o se ve una semana por pantalla.

**Ventajas**
- Es el formato **familiar**: se lee igual que el Excel y se compara persona a persona con facilidad.
- Es el mejor para **editar** y para **imprimir**; de hecho es el que usa la prueba editable que acompaña a esta propuesta (`docs/turnos/demo-turnos.html`).
- Cada casilla puede llevar el horario completo, sin comprimir.

**Inconvenientes**
- En el móvil **no caben** 6 personas × 7 días × varias semanas sin arrastrar de lado o poner la letra diminuta.
- Un mes son solo 4 o 5 semanas: **poco para ver cómo evoluciona** (el ciclo completo son 12).
- Con muchas semanas se convierte en un muro de texto; la evolución se ve peor que en una rejilla con totales.
- Si se mete edición, hay que decidir quién puede tocar y qué queda registrado.

**Cuándo conviene.** Para editar, para imprimir, para el reparto del día a día y para quien ya domina el Excel. En ordenador es la vista más cómoda; en móvil, para consultar un dato concreto.

### Formato C · Comparador de dos semanas

**Cómo se ve.** Se eligen dos semanas (por ejemplo, la semana 1 del ciclo y la semana 2; o la semana antes y después de un cambio) y se ven **una al lado de la otra** —en el móvil, una encima de otra— con las diferencias resaltadas. Al lado, el total de cada persona en las dos.

**Ventajas**
- Responde a una pregunta muy concreta: «**¿en qué se diferencia esta semana de aquella?**».
- Es útil para preparar verano, vacaciones o un cambio de turno: se ve a quién afecta y qué hueco deja.
- Muy claro y con poco texto.

**Inconvenientes**
- Solo **dos** semanas: no sirve para ver una tendencia ni el año.
- Hay que elegir las dos semanas cada vez; más clics.
- Dos cuadrículas completas no caben en el móvil sin apretar.
- No sustituye a una vista de conjunto.

**Cuándo conviene.** Para comparar dos momentos concretos: la semana que se va a cambiar contra la que hay ahora, o el verano de este año contra el del año pasado. Como complemento, no como pantalla principal.

### Formato D · Semanas en evolución (rejilla de semanas × personas + totales) ← *recomendado*

**Cómo se ve.** Una rejilla donde **cada fila es una semana** y **cada columna una persona**. En cada casilla va la semana comprimida en una tira de 7 colores (de lunes a domingo) con las **horas totales** de esa semana. A la izquierda, la fecha, el total del equipo y la semana del ciclo; abajo, el total de cada persona en el periodo. Al tocar una casilla se abre el **día a día** de esa persona y esa semana (el calendario de siempre). Debajo, las horas del equipo por semana en barras y «a tener en cuenta» (festivos, cierres, vacaciones).

**Ventajas**
- Es la que responde a «**¿cómo evolucionan los horarios?**»: en una pantalla se ve cada semana del equipo sin arrastrar de lado.
- Es **como las hojas del Excel, pero de lejos**: cada fila es una semana, cada columna una persona; en vez de 42 casillas, una tira y un número.
- **Los totales** convierten el calendario en algo que hoy no se puede consultar: horas por semana, por persona y del equipo.
- Las semanas raras **saltan a la vista**: en el ejemplo, la del 21 de diciembre cae a 127,5 h (cierra el 25) y la del 28 de diciembre a 115,5 h (cierra el 1 y Coordinadora 2 está de vacaciones); el martes 8 (Inmaculada) aparece en ámbar y Coordinadora 2 se ve en rosa toda la semana.
- Conserva los **colores que ya se conocen** del calendario laboral.
- Es la que mejor cabe en el móvil y la que menos cuesta leer.
- El detalle de los 7 días es el calendario de siempre: no hay que aprender dos lenguajes.

**Inconvenientes**
- En cada casilla no cabe el horario hora a hora: para eso hay que tocar (o ir al formato B).
- No es un editor: para tocar turnos conviene el formato Excel.
- Necesita que las **horas estén cuadradas** y que festivos, vacaciones y verano estén cargados; si no, la rejilla puede hacer ver como «semana vacía» lo que es una vacación sin apuntar.

**Cuándo conviene.** Para **mirar y decidir**: ver la evolución del equipo, detectar semanas raras, preparar vacaciones o verano y explicar las horas con un vistazo. No sustituye al Excel de edición.

### De un vistazo

| | A · Tira semanal | B · Mes tipo Excel | C · Comparador | D · Evolución |
|---|---|---|---|---|
| Semanas a la vez | muchas | 4–5 por mes | 2 | 8–12 |
| Cabe en el móvil sin scroll lateral | sí, casillas pequeñas | no (o una semana por pantalla) | no (una encima de otra) | **sí** |
| Compara personas | no (una cada vez) | sí | sí (2 semanas) | **sí** |
| Horas por semana | sí | sí | el total de cada semana | **sí** |
| Horas por persona en el periodo | no | con resumen aparte | en las dos semanas | **sí** |
| Se entiende de un vistazo | regular | alta, si ya se conoce el Excel | alta | **alta** |
| Bueno para editar | malo | **bueno** | malo | malo (para eso está B) |
| Ideal para | una persona a lo largo de meses | editar, imprimir, ver el día a día | comparar dos semanas concretas | **ver la evolución del equipo** |

---

## 3 · Recomendación: «Semanas en evolución» (formato D)

**Recomiendo el formato D como pantalla para ver varias semanas**, con el detalle de los 7 días al tocar una casilla. Es exactamente lo que enseña la demo.

**Por qué:**
- Es la que mejor responde a «**cómo evolucionan los horarios**»: se ve el equipo entero, semana a semana, en una sola pantalla de móvil y sin arrastrar de lado.
- Une lo que ya se conoce (los colores del calendario, las semanas en bloque con horas del Excel) con lo que falta (totales y vista de equipo).
- Las cosas que importan **se ven sin buscarlas**: el ciclo de cada persona, la semana del festivo, la de Navidad con la tienda cerrada, las vacaciones.
- No obliga a cambiar nada de lo que ya funciona: el calendario personal y la pantalla de Turno de la Jefa se quedan; esta vista **suma**.
- Deja claro para qué sirve cada formato: **D para mirar, B para editar, A para una persona, C para comparar dos semanas**.

**Cómo lo pondría en la app:**
1. Un botón **«Ver varias semanas»** o una pestaña **«Semanas»** dentro de «Calendario laboral»; también accesible desde la pantalla «Turno» de la Jefa.
2. Para la **Jefa**, la rejilla completa del equipo. Para cada trabajadora, su columna (o el equipo entero, si se decide que lo pueden ver todas).
3. En la misma pantalla, el detalle de los 7 días y un botón «Editar» que lleve al formato Excel.
4. Por defecto, **8 semanas** y botones para mover la ventana de 4 en 4; cuando se quiera ver el ciclo entero, 12 semanas.

---

## 4 · Lo que ya se ve al mirar 8 semanas (ejemplo de la demo)

Ocho semanas: del lunes 9 de noviembre al domingo 3 de enero. Con la regla de contar las horas del horario que se enseña:

- **El ciclo se nota.** Las horas de una persona cambian según la semana de la rueda: Coordinadora 2 va de **9,5 h a 26,5 h**; la Jefa, de **30 h a 46,5 h**; las de tienda, entre 16,5 y 22,5 h. No es que una trabaje más que otra: son semanas distintas. Y en 8 semanas **no se ve la rueda entera**: hacen falta 12.
- **Las horas del equipo no son todas iguales.** En semanas normales suma entre 150,5 y 156,5 h; la del **21 de diciembre** baja a **127,5 h** (cierra el 25) y la del **28 de diciembre** a **115,5 h** (cierra el 1 de enero y Coordinadora 2 está de vacaciones). Media de las 8: 145,4 h.
- **Los festivos cambian el horario que se enseña, pero no las horas de partida.** El martes 8 de diciembre (Inmaculada), la Tienda 1 tiene turno de mañana corto (11:00–14:30, 3,5 h) y el calendario enseña 9:00–15:00 (6 h); la Jefa pasa de 7,5 h a 7 h (8:00–15:00); el domingo 6 (Constitución), Coordinadora 1 pasa de 6 h a 7 h. **Hay que decidir cómo se cuentan los festivos antes de publicar totales**: las horas del horario que se enseña (lo que hace la demo) o las del turno base. No es un error: es una regla que faltaba por fijar.
- **La rotación base no es el cuadrante final de festivos.** Tal como está calculada, el 8 de diciembre salen Tienda 1 (mañana), Tienda 2 (tarde) y la Jefa; no hay coordinadora. La regla escrita dice que el festivo lo cubre **una sola persona de tienda a jornada completa**, con al menos una coordinadora. La app no tiene cargados ajustes de festivos. La vista lo deja a la vista, que es lo útil: **o se carga el cuadrante real, o la vista avisa de que es la rotación base**.
- **Las vacaciones son la pieza que falta.** Hoy solo hay dos ausencias cargadas. Con la vista, una semana de vacaciones se ve de un vistazo (en rosa) **si está apuntada**; si no, parece una semana vacía sin motivo. Para ver el verano hay que cargar el Excel de verano (o importarlo).

---

## 5 · Qué habría que tocar en la app

### Para ver varias semanas (fase 1, solo lectura)

- Añadir una **vista nueva** (botón o pestaña «Semanas») que lea los turnos y los pinte en la rejilla. **No hace falta cambiar cómo se calculan los turnos**: la app ya sabe los turnos, los ciclos, los festivos, los cierres y las ausencias; solo hay que colocarlos de otra forma y sumar horas. Es la fase pequeña.
- **Cargar lo que falta** para que la vista sea fiel: (a) las vacaciones de todo el año, (b) los ajustes de festivos, (c) el cuadrante de verano. Las vacaciones y el verano están en el Excel de verano; los festivos, en la hoja FESTIVOS del calendario anual y en las reglas de `docs/RRHH-TURNOS.md`; el de verano ya se lee para la prueba editable.
- Decidir **quién ve qué**: la Jefa ve todo el equipo; cada trabajadora, su columna; el equipo entero para todas es una decisión de la propiedad.
- Cerrar cuatro decisiones antes de enseñar totales:
  1. **Horas de un festivo**: ¿las del horario que se enseña o las del turno base?
  2. **Semana de lunes a domingo**: la app ya lo hace así; el Excel de verano mezcla semanas de lunes a domingo y de martes a lunes y conviene unificarlo.
  3. **Ventana por defecto**: 8 o 12 semanas (12 para ver el ciclo completo; 8 para una pantalla más corta).
  4. **Avisos**: que la vista muestre hechos; si una semana baja por vacaciones o cierre, que lo diga, no que lo señale como problema. (En la demo, las barras bajas van en ámbar y se explican.)

### Para editar (fase 2)

Lo que tiene sentido editar, dejando quieta la rueda de turnos:
- **Vacaciones y ausencias**: persona, fechas y quién cubre. Es lo que más falta hoy.
- **Ajustes por día**: cambiar un turno (mañana ↔ tarde), dar un libre, poner horario de festivo, dejar una nota en la semana.
- **Reparto de festivos y cocina**: más adelante, si se quiere llevar la cuenta de equidad (§11 de `docs/RRHH-TURNOS.md`).
- **No** se toca la rueda de turnos (los ciclos de 3 y 4 semanas) ni la forma de calcularla.
- **Con cabeza**: el cuadrante se entrega **15 días antes** y no se cambia salvo emergencia; los cambios de última hora deberían quedar anotados como excepción.
- **Quién edita**: la Jefa (y las coordinadoras, si se acuerda), con cada cambio fechado y firmado.
- **Dónde se guarda**: hoy los turnos y las ausencias están fijos dentro del programa; en la nube se guardan las tareas, las notas y el registro de panes. Editar turnos desde la app exige guardar esos cambios en la nube, con permisos; mientras no exista, la edición puede vivir en el Excel y la vista de la app solo leer.

### Lo que no cambiaría

- El **Calendario laboral** personal (mes): es lo que cada persona mira en el móvil. Se queda.
- La pantalla **Turno** de la Jefa (el día + 7 días): para el día a día. Se queda.
- La vista nueva **suma**, no sustituye a ninguna de las dos.

### Anexo para quien programe (se puede saltar)

- Puntos de apoyo que ya existen en `.tools/generar-nube.py`: `DATOS.turnos` (turnos de tienda, `tiendaSemanas`, `coord`, `oficina`, anclas y `ausencias`), `turnoDe()`, `tramoDe()`, `semanaCiclo()`, `festivosDe()`, `diaCerrado()`, `ausenciaDe()`; estilos y colores del calendario laboral (`tipo-manana`, `tipo-tarde`, `tipo-finde`, `tipo-vac`, `lab-*`). La demo replica esas mismas reglas en JavaScript.
- La vista nueva sería una pestaña más en `MENU_POR_PUESTO` y una función de pintado que use esos datos; no requiere tocar el motor de tareas ni la sincronización.
- Para la fase de edición: una capa de ajustes por fecha/persona (`cambios`, `vacaciones`, `cubres`) guardada en la nube, y un mapa de quién puede escribir. Hoy `AUSENCIAS` es una lista corta dentro del generador.
- La prueba editable `docs/turnos/demo-turnos.html` (con `docs/turnos/extraer-datos.py` y `datos-semanas.json`) ya lee el Excel de verano y es el punto de partida para la edición tipo Excel.

---

## 6 · La demo

- **`docs/turnos/multisemana.html`**: se abre con doble clic, **sin internet** y sin instalar nada. **Solo lectura.**
- Qué enseña: 8 semanas (9 de noviembre de 2026 a 3 de enero de 2027); botones ‹ › para mover la ventana 4 semanas y «Inicio» para volver; se toca una casilla y se abren los 7 días de esa persona; debajo, las horas del equipo por semana y «a tener en cuenta».
- **Capturas:**
  - `docs/capturas/turnos-multisemana-1.png` — pantalla inicial (la rejilla).
  - `docs/capturas/turnos-multisemana-2.png` — página completa con la Tienda 1 en la semana del 7 de diciembre (Inmaculada).
  - `docs/capturas/turnos-multisemana-3.png` — Coordinadora 2 en la semana del 28 de diciembre (vacaciones y 1 de enero cerrado).
- **Acompaña** a `docs/turnos/demo-turnos.html`: la prueba **editable** tipo Excel del verano 2026 (formato B). Una sirve para **mirar**; la otra, para **tocar**.
- **Límites:** los datos son la **rotación base** que calcula la app (sin nombres); la demo no está conectada, no guarda y no cambia nada de la app. Los días de cierre (25 de diciembre y 1 de enero) se pintan en gris oscuro para no confundirlos con un domingo (hoy el calendario los deja del color de un domingo).

---

## 7 · Resumen para decidir

1. **Formato:** recomiendo **D · Semanas en evolución** (rejilla de semanas × personas, con totales y detalle de los 7 días al tocar).
2. **Ventana:** 8 semanas de entrada, moviéndose de 4 en 4; 12 para ver el ciclo completo.
3. **Tres decisiones:** cómo se cuentan las horas de un festivo; quién ve el equipo entero; y si se cargan las vacaciones y el verano real.
4. **Siguiente paso:** si encaja, montar primero la vista de solo lectura con los datos que ya hay; después cargar vacaciones y verano; y por último la edición.

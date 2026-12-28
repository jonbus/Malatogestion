# Tarifas del pan · Zuaza, Tahona y PanMalato · 2026 → 2027 (D-425 · D-426 · D-428 · D-429)

**La tarifa se aplica sola por fecha.** El 1/1/2027 los precios nuevos de Zuaza
entran sin tocar código, sin regenerar la página y sin reiniciar nada. Hasta el
31/12/2026 se siguen usando los de 2026: nunca se aplican antes de tiempo.

La regla, para compra y para venta, es una sola:

> **Tarifa vigente = el tramo con `desde` más reciente que sea `<=` la fecha de
> referencia.** (Si no hubiera ningún tramo anterior, se usa el más antiguo.)

La **fecha de referencia** depende de para qué se calcule:

- en **Gestión** y para el **timer del asador**: el día de hoy (`DIA` en
  Gestión; la fecha local del sistema cuando corre el script);
- en el **asador**, para lo que se ve y se cobra en un pedido: la **fecha de
  recogida** del pedido (D-429). Si el pedido no trae fecha, se usa la de hoy.

Fechas siempre en `AAAA-MM-DD`. La «fecha de hoy» es la del día en la Pi
(`Europe/Madrid`): en Gestión es `DIA`, la fecha que da el servidor —con
`new Date()` como respaldo si la página aún no ha cargado—; en el asador es
la fecha local del sistema.

## Dónde se cambian ahora los precios

**Hoy NO hay una pantalla de «Precios de panadería» dentro de Gestión.** Los
precios se cambian en los **ficheros JSON de tarifas**, que son la fuente
única. La pantalla dentro de la app quedó como opcional y no se ha hecho; lo
que sí está hecho es que Gestión y el asador lean esos ficheros:

| Dónde | Qué se cambia | Cómo llega |
|---|---|---|
| `docs/precios/tarifas-pan-zuaza.json` | Compra y venta de los 8 panes de Zuaza | Gestión al regenerar (va incrustado en la página); el asador lo lee de `/opt/malato-precios/` en cada pedido (D-429) y el timer actualiza `products.price` |
| `docs/precios/tarifas-pan-tahona.json` | Compra (sin IVA) y venta de los 5 panes de Tahona | Gestión al regenerar; el asador lo lee de `/opt/malato-precios/` en cada pedido (D-429) y el timer actualiza `products.price` |
| `docs/precios/tarifas-pan-panmalato.json` | Venta de los 8 panes de PanMalato | El asador lo lee de `/opt/malato-precios/` en cada pedido (D-429) y el timer actualiza `products.price`; Gestión lo lleva incrustado, pero no tiene precios de compra de PanMalato |

Para que un precio nuevo entre en el asador hay que hacer **tres cosas**:

1. **Editar el JSON** (ver «Añadir una tarifa futura»): añadir el tramo con su
   `desde` y su `precio`; no se borran los tramos anteriores. Un precio que no
   se escribe no cambia.
2. **Regenerar y desplegar Gestión** (`python .tools/generar-nube.py` +
   `pwsh -File .tools/subir-pi.ps1`). Así la página que se sirve lleva el
   tramo nuevo incrustado.
3. **Llevar los JSON a `/opt/malato-precios/` en la Pi** (es la copia que leen
   el asador y el timer). En cada despliegue de Gestión hay que copiar los tres
   `tarifas-pan-*.json` y `aplicar-asador.py` a `/opt/malato-precios/`. El
   asador lee esos JSON en cada consulta (D-429): un pedido con fecha de
   recogida dentro del tramo nuevo ya se ve y se cobra al precio nuevo, sin
   reiniciar. El timer, además, pone `products.price` al día a las 00:05.

> **El 1/1/2027 no necesita nada de esto para Zuaza**: los tramos de 2027 ya
> están en el fichero, ya van incrustados en la página desplegada y ya están
> en `/opt/malato-precios/`. Desde el despliegue del asador del 28/12/2026
> (D-429), un pedido con recogida a partir del 1/1/2027 ya se cobra a la
> tarifa 2027; el timer solo actualiza `products.price` a las 00:05. Tahona y
> PanMalato **no tienen precios nuevos todavía**; cuando la dueña los diga, se
> añaden como tramos 2027 en sus JSON (y se copian a la Pi).

**Qué hace exactamente Gestión al regenerar** (solo lectura de los JSON):

- Zuaza: `PANES_ZUAZA` (compra), el cotejo de facturas, el resumen con coste y
  el catálogo de PVP usan el tramo vigente.
- Tahona: `PRECIOS_TAHONA` (compra **sin IVA**) y la estimación de la factura
  del mes salen del fichero; el precio de venta que se enseña en la hoja
  diaria de Tahona también. La estimación de un mes usa la tarifa **vigente el
  último día de ese mes** (un resumen de 2026 se estima con los precios de
  2026). En la hoja diaria, el precio de compra y el de venta son los del
  `DIA` de la app.
- PanMalato: los precios de venta quedan disponibles en la página
  (`precioPanPanmalato`, `tarifasPanmalatoDelDia`); Gestión no tiene precios
  de compra de PanMalato y no se inventan.

## Los tres ficheros

Cada fichero dice a qué grupo del asador se aplica (`"grupo": "zuaza" |
"tahona" | "panmalato"`). La estructura es la misma:

```json
{
  "titulo": "Tarifas del pan de Zuaza",
  "grupo": "zuaza",
  "panes": {
    "casero": {
      "nombre": "Casero",
      "compra": [
        { "desde": "2026-01-01", "precio": 2.80, "iva": 4, "re": 0.5 },
        { "desde": "2027-01-01", "precio": 3.06, "iva": 4, "re": 0.5 }
      ],
      "venta": [
        { "desde": "2026-01-01", "precio": 3.65 },
        { "desde": "2027-01-01", "precio": 3.85 }
      ]
    }
  }
}
```

- **`venta`** es el PVP, el precio al que se vende en el asador (IVA incluido).
  Es lo que aplica `aplicar-asador.py` a `products.price` y lo que se enseña en
  la hoja diaria de Tahona. **Obligatorio en todos los panes de los tres
  ficheros.**
- **`compra`** es el coste que se usa en Gestión:
  - **Zuaza:** **ya lleva dentro el IVA y el recargo de equivalencia**; no se le
    suma nada. `iva` y `re` se guardan como dato (y para el margen del
    catálogo). Tipos: 4 % + 0,5 % para todos menos el Txoripan, 10 % + 1,4 %.
  - **Tahona:** es el precio de compra **SIN IVA** (base), como el
    `PRECIOS_TAHONA` de D-369. En la estimación de la factura se le suman el
    **IVA 4 %** y el **recargo 0,5 %** (guardados como `iva: 4`, `re: 0.5`).
    No se ha convertido a precio con IVA incluido para no cambiar la
    estimación que ya estaba validada.
  - **PanMalato:** no hay precios de compra en Gestión; el fichero **no lleva
    `compra`** (no se inventa).
- Los **alias** relacionan la clave de Gestión con la del asador:
  - Zuaza: `txoripan` → `txoripan_zuaza`.
  - Tahona: `txoripan` → `txoripan_tahona`.
  - El resto de claves son iguales en Gestión y en el asador.

### Panes y precios actuales (2026)

**Zuaza** (8 panes; la pantalla de Zuaza mantiene su orden de siempre: Casero,
Pasas/Nueces, Integral, Txoripan, Molde, Barra Casera, Cereales y Maíz):

| Pan | clave | compra 2026 | venta 2026 | compra 2027 | venta 2027 |
|---|---|---:|---:|---:|---:|
| Casero | `casero` | 2,80 | 3,65 | 3,06 | 3,85 |
| Barra Casera | `barra_casera` | 1,56 | 2,15 | 1,63 | 2,25 |
| Molde | `molde` | 2,80 | 3,65 | 3,06 | 3,85 |
| Integral | `integral` | 2,40 | 3,15 | 2,68 | 3,45 |
| Cereales | `cereales` | 2,80 | 3,85 | 3,09 | 3,99 |
| Maíz | `maiz` | 2,80 | 3,85 | 3,09 | 3,99 |
| Pasas/Nueces | `pasas_nueces` | 3,41 | 4,65 | 3,62 | 4,85 |
| Txoripan | `txoripan` | 1,25 | 1,85 | 1,50 | 1,95 |

**Tahona** (5 panes; el asador los enseña en la pestaña «Tahona»):

| Pan en Gestión | clave en Gestión | clave en el asador | compra 2026 (sin IVA) | venta 2026 |
|---|---|---|---:|---:|
| Txapata | `txapata` | `txapata` | 1,12 | 1,85 |
| Txapatita | `txapatita` | `txapatita` | 0,74 | 1,10 |
| Barra de Pan | `barra` | `barra` | 0,98 | 1,50 |
| Cuarto de Pan | `cuarto` | `cuarto` | 0,74 | 1,20 |
| Txoripan Tahona | `txoripan` | `txoripan_tahona` | 0,98 | 1,80 |

**PanMalato** (8 panes; el asador los enseña en la pestaña «PanMalato»; solo
venta, no hay precios de compra en Gestión):

| Pan | clave | venta 2026 |
|---|---|---:|
| Mediterránea | `mediterranea` | 1,50 |
| Premiere | `premiere` | 1,45 |
| Baguette | `baguette` | 1,25 |
| Txapata Leña | `txapata_lena` | 1,60 |
| Trainera Cereales | `trainera_cereales` | 1,95 |
| Trainera Maíz | `trainera_maiz` | 1,95 |
| Hogaza Trigo Sartaceno | `hogaza_sartaceno` | 2,95 |
| 4 Puntas | `panmalato_4_puntas` | 1,85 |

> **Ojo con 4 Puntas:** está en la base y en la pestaña «PanMalato» del asador,
> pero **no** en la lista de encargos `PANES_PANMALATO` de Gestión. Se incluye
> en el fichero de tarifas para que su precio de venta también se actualice.

Los precios de venta de Tahona y PanMalato son los que tenía el asador el
28/12/2026, leídos de una **copia consistente** de
`/home/malato/app-pedidos/data/app.db` (API de backup de SQLite; la base real
tiene WAL y copiar solo `app.db` da una versión vieja). No se inventa ninguno.
Los precios de compra de Tahona son los que ya estaban en Gestión (D-369).

## Gestión (la app de la nube)

1. `.tools/generar-nube.py` lee los tres ficheros, valida que estén los panes
   esperados (Zuaza: compra y venta; Tahona: compra y venta; PanMalato: venta)
   y los incrusta tal cual en la página generada:
   `<script type="application/json" id="tarifas-pan-zuaza">…</script>`,
   `tarifas-pan-tahona` y `tarifas-pan-panmalato`. Si falta un fichero o un
   pan, el generador **para** con un aviso.
2. **Zuaza:** `PANES_ZUAZA` no es una lista fija: se construye en tiempo de
   ejecución con `construirPanesZuaza()` (que usa `precioPanZuaza(clave)` y
   `tramoPanZuaza`), leyendo `DIA`. Conserva la forma de siempre
   `[[clave, nombre, "precio,con,coma"], …]` y se reconstruye en `cargar()` y
   en cada `pinta()`. Si `DIA` todavía está vacío, usa la fecha local.
   Todos los usos de `PANES_ZUAZA` (pantalla de Zuaza, cotejo de la factura,
   sumas por producto…) leen esa lista ya actualizada. El precio de
   `PANES_ZUAZA` es el de **compra**; para el de venta está
   `precioPanZuaza(clave, fecha, "venta")`.
3. **Tahona:** `PRECIOS_TAHONA` ya no está escrito a mano. Se construye con
   `construirPreciosTahona()` / `precioPanTahona(clave, fecha, "compra")` y se
   refresca al cargar y en cada `pinta()` con `actualizarPreciosPanTahona()`.
   El precio de venta de la hoja diaria sale de `precioPanTahona(clave, undefined, "venta")`.
   La estimación de la factura (`bloqueFacturaTahona(mes)`) usa la tarifa del
   **mes mostrado**: `precioPanTahona(clave, ultimoDiaMes(mes), "compra")`.
4. **PanMalato:** `precioPanPanmalato(clave, fecha, "venta")`,
   `tarifasPanmalatoDelDia(fecha)` y `tarifasTahonaDelDia(fecha)` quedan
   disponibles en la página (y se prueban). No se usa para la compra.
5. El **catálogo de panes** (`docs/nube/extras/catalogo-panes.js`, solo Jefa)
   lee el mismo JSON de Zuaza: los panes de Zuaza se muestran con coste y PVP
   vigentes, en solo lectura, y el margen usa el IVA+RE que toca (1,045 o
   1,114). Tahona y PanMalato siguen siendo editables a mano en el catálogo.

**Importante para el 1/1/2027:** los tramos de 2027 de Zuaza ya están en el
JSON y, por tanto, ya van incrustados en la página desplegada. El día 1 no hay
que regenerar ni desplegar. Solo hay que regenerar cuando se **añada un tramo
nuevo** al fichero (ver más abajo).

### El resumen mensual de Zuaza con coste (D-426)

En **Registro de panes → Zuaza → 📊 Resumen del mes**:

- Debajo del nombre de cada pan sale su **coste de compra** vigente.
- Al final de cada tabla semanal hay una fila **«Total Coste»** =
  Σ_panes (entradas − devoluciones de la semana) × coste.
- Debajo de cada semana: «Total coste semana N: X €».
- El **Total del mes** lleva la columna **Coste** por pan y la línea
  **«Total coste del mes: Y €»**.
- **Por defecto** se usa la tarifa **del mes que se muestra** (la vigente el
  último día del mes): diciembre de 2026 → costes de 2026; enero de 2027 →
  costes de 2027. Se indica en la cabecera y en cada semana.
- El botón **«Ver con costes 2027»** (junto a los de mes; se marca en verde
  cuando está activo) cambia **todo** el resumen a la **última tarifa del
  fichero** (la de 2027) y pasa a **«◀ Ver con costes del mes»**. Vale para
  cualquier mes mostrado. Solo aparece si la última tarifa es posterior al mes
  que se ve (en un mes de 2027 ya no hace falta). Al entrar en el resumen
  vuelve a la tarifa del mes.

Ejemplo validado por la dueña (semana real 21–27 dic 2026 de la Pi):

| Pan | Neto (E−D) | Con costes del mes (2026) | Con la última tarifa (2027) |
|---|---:|---:|---:|
| Casero | 71 | 198,80 € | 217,26 € |
| Barra Casera | 18 | 28,08 € | 29,34 € |
| Molde | 4 | 11,20 € | 12,24 € |
| Integral | 2 | 4,80 € | 5,36 € |
| Cereales | 3 | 8,40 € | 9,27 € |
| Maíz | 6 | 16,80 € | 18,54 € |
| Pasas/Nueces | 23 | 78,43 € | 83,26 € |
| Txoripan | 25 | 31,25 € | 37,50 € |
| **Total Coste** | | **377,76 €** | **412,77 €** |

Capturas (28/12/2026): `docs/capturas/zuaza-resumen-coste.png` (diciembre
de 2026 con los costes del mes, 2026), `zuaza-resumen-coste-semana-2026.png`
(semana 21–27 dic, 377,76 €), `zuaza-resumen-coste-2027.png` (la misma semana
con la última tarifa, 412,77 €) y `zuaza-resumen-coste-2027-botones.png` (con
el botón ya en verde: «◀ Ver con costes del mes»). En Retirados, la captura
del alta con los campos nuevos es `docs/capturas/retirados-alta-nueva.png`.

## Asador (la app de la Pi)

### El precio del pan por FECHA DE RECOGIDA (D-429)

Desde el 28/12/2026 el asador no cobra el pan con `products.price` a secas, sino
con la tarifa de la **fecha de recogida** del pedido. El código está en
`/home/malato/app-pedidos` y la copia de referencia en
`docs/integracion/asador/`:

- **`tarifas.js`** (nuevo): lee los `tarifas-pan-*.json` de
  `/opt/malato-precios/` (se puede cambiar con `MALATO_TARIFAS_DIR`), con una
  caché por firma de ficheros: si se añade o cambia un JSON, se recarga solo,
  sin reiniciar el asador. Aplica la regla de siempre (tramo con `desde` más
  reciente `<=` fecha de recogida; si no hay ninguno anterior, el más antiguo)
  solo a los panes `category = 'panaderia'` que tengan `clave` en la tarifa de
  su `grupo` (Zuaza, Tahona, PanMalato; alias `txoripan_zuaza` y
  `txoripan_tahona`). Todo lo demás sigue con `products.price`. Si falta la
  carpeta o un fichero está mal, no rompe nada: esos panes usan
  `products.price` y se anota un aviso una vez.
- **API** `GET /api/products?date=AAAA-MM-DD`: `price` = PVP de la tarifa de esa
  fecha; `price_base` = `products.price`; `tarifa` = `{grupo, clave, fecha,
  desde, precio}`. Sin `date` (o con una fecha no válida) usa la de hoy. Los
  endpoints que modifican el catálogo devuelven el mismo formato.
- **Al crear un pedido** (`createOrder`), cada línea se cobra con la tarifa de
  `pickup_date` (si el pedido no trae fecha, la de hoy). El cliente no manda
  precios: el total y `order_items.unit_price` quedan ya con el precio correcto.
- **Al editar un pedido** (`updateOrder`), las líneas que ya estaban conservan
  su `unit_price`; las **nuevas** se cobran a la tarifa de la fecha de recogida
  del pedido. Los pedidos ya creados no se reescriben.
- **Pantalla** (`public/app.js`, versión 169): al cargar y al cambiar la fecha
  de recogida pide `/api/products?date=<fecha>` y pinta Panadería, el borrador y
  el total con ese catálogo; una reserva de pan ya elegida se recalcula al
  cambiar de fecha. El modal «Editar pedido» usa la tarifa de la fecha del
  pedido y el precio ya guardado de cada línea, igual que el servidor. El
  catálogo de Administración sigue mostrando y editando el precio **base**
  (`price_base`): en un pan con tarifa, ese precio base no es el que se cobra.
- **El timer diario** (`tarifas-pan-zuaza.timer` → `aplicar-asador.py`, 00:05)
  sigue igual y actualiza `products.price` de los 21 panes a la tarifa del día
  (el 1/1/2027, los 8 de Zuaza). Ya **no es lo que decide** el precio de un
  pedido: es la red de seguridad que mantiene al día el precio base
  (`price_base`) y el que usan los panes sin tarifa. Un pedido para recoger el
  2/1/2027 hecho el 28/12/2026 se cobra ya a 3,85 € (Casero) aunque
  `products.price` siga en 3,65 € hasta las 00:05 del día 1.
- **Pedidos anteriores al cambio**: los que ya existieran con recogida en 2027
  conservan su precio viejo (no se migran; el 28/12/2026 no había ninguno). Si
  apareciera uno, se corrige desde «Editar pedido» quitando y volviendo a
  añadir las líneas de pan, o pidiendo revisión.

#### Cómo se desplegó (28/12/2026)

- **Copia previa:** `server.js`, `db.js`, `public/app.js` y `public/index.html`
  → `.bak-20261228-224413` junto a cada fichero; base → copia consistente en
  `data/backups/2026-12-28_224413/app.db` (547 pedidos, `integrity ok`);
  tarifas → `/tmp/backup-asador-20261228-224413/precios/`.
- **Instalado:** `tarifas.js`, `server.js`, `db.js`, `public/app.js` y
  `public/index.html` (v=169) en `/home/malato/app-pedidos` (dueño `malato`) y
  los tres `tarifas-pan-*.json` en `/opt/malato-precios/` (los tres con
  `grupo`/`proveedor`; antes solo estaba el de Zuaza).
- **Reinicio:** `sudo systemctl restart malato.service` (servicio `malato`,
  `WorkingDirectory=/home/malato/app-pedidos`, usuario `malato`). Comprobado
  `systemctl is-active`, `/api/health`, `/api/version` → 169 y journal sin
  errores.
- **Prueba en real:** `node .tools/probar-asador-fechas.mjs` → **168/168 TODO
  BIEN**. El script crea un festivo temporal para el 31/12/2026 (jueves) y
  pedidos de prueba, y los borra en `finally`. Después se dejó la base como
  estaba: sin el festivo ni los pedidos de prueba, `next_order_number` de
  2027-01-02 de vuelta a 11, sin la jornada creada para el 31/12/2026 y con las
  secuencias de `day`/`day_stock`/`orders`/`order_items` restauradas.
- **Copia en el repo:** `docs/integracion/asador/` actualizada con los ficheros
  desplegados (incluye los cambios de diciembre que ya estaban en la Pi y no
  en la copia antigua) y `tarifas.js`.

#### Tabla, script y timer

- **Tabla y campo:** tabla `products` de `/home/malato/app-pedidos/data/app.db`.
  Los panes son las filas con `category = 'panaderia'` y `grupo` = `zuaza`
  (8), `tahona` (5) o `panmalato` (8). El precio guardado es `products.price`
  (precio base del catálogo; `price_base` en la API). El precio que se cobra en
  un pedido es el de la tarifa de la fecha de recogida (D-429). Se emparejan
  por `products.clave`; los alias están en los JSON
  (`txoripan_zuaza`, `txoripan_tahona`). El asador enseña 21 panes en total.
- **Script:** `docs/precios/aplicar-asador.py` (solo biblioteca estándar de
  Python 3; no necesita Node ni instalar nada). **Sin `--tarifas`, aplica
  todos los `tarifas-pan-*.json` que estén junto a él**; también se le pueden
  pasar uno o varios con `--tarifas RUTA` (repetible). Cada fichero va a su
  grupo (`grupo` del JSON, o el nombre del fichero). Lee el JSON, calcula el
  PVP vigente y:
  - si todos los precios ya son los que tocan, **no hace nada** (idempotente);
  - si hay cambios, **primero** guarda **una** copia de seguridad consistente
    de toda la base con la API de backup de SQLite (vale con el asador abierto
    y con WAL) en `data/backups/<AAAA-MM-DD_HHMMSS>/app.db`, un solo fichero;
  - actualiza **todos** los precios que cambian, de todos los proveedores,
    dentro de **una sola transacción** (`BEGIN IMMEDIATE`) y comprueba antes
    de confirmar que todos quedan bien;
  - después de confirmar, vuelve a abrir la base y repite la comprobación
    (y `integrity_check`).
- **No toca** pedidos, stock, ni ningún otro producto. Tampoco toca la base si
  un pan no está o hay dos con la misma clave: en ese caso para y avisa.
- Copia de seguridad: se llama como las del asador (`2027-01-01_000500`), así
  que aparece en su lista de copias y se puede restaurar desde la app.
  Contiene los precios **de antes** del cambio.
- Opciones: `--db RUTA` (por defecto la base real de la Pi), `--tarifas RUTA`
  (repetible), `--fecha AAAA-MM-DD` (por defecto hoy), `--backups-dir RUTA`,
  `--dry-run` (enseña lo que haría sin copia ni cambios).

### Cómo está instalado y programado en la Pi

En `/opt/malato-precios/` están `aplicar-asador.py`, los tres
`tarifas-pan-*.json` y el servicio. El timer **`tarifas-pan-zuaza.timer`**
(conserva el nombre de cuando era solo Zuaza) ejecuta el servicio **todos los
días a las 00:05** (hora local de la Pi, `Europe/Madrid`), con
`Persistent=true` (si la Pi estaba apagada, lo lanza al encenderla). El
servicio corre como **`malato`** (dueño de la base y del proceso del asador;
no lo ejecutes como root: la copia y la base quedarían con otro dueño). El
`ExecStart` **no pasa `--tarifas`**: aplica todos los ficheros de
`/opt/malato-precios/`. Es idempotente. Los tres JSON son también los que lee
el asador en cada pedido (D-429); por eso el timer y el asador comparten
carpeta. El timer actualiza `products.price`; el precio de venta de cada
pedido sale de la tarifa de su fecha de recogida.

Comprobar:

```
systemctl list-timers tarifas-pan-zuaza.timer --all
journalctl -u tarifas-pan-zuaza.service -n 30 --no-pager
```

Comprobar en seco (no toca nada; hoy debe decir «Sin cambios» de los 21
precios):

```
sudo -u malato /usr/bin/python3 /opt/malato-precios/aplicar-asador.py \
  --db /home/malato/app-pedidos/data/app.db --dry-run
```

**No** pases `--fecha 2027-01-01` sobre la base real antes del 1 de enero: eso
aplicaría la tarifa nueva antes de tiempo. La fecha de producción es siempre
la del día (el script no lleva `--fecha` en el servicio).

**Instalación desde cero** (por si hay que rehacerla; lo hace el Lead):

```powershell
$pw = $env:MALATO_PW
$hk = 'SHA256:Bu6CDPALdsd8HPlnpWoC699LzujpU7eX446cJ/ce0Ao'
$pi = 'jonserver@100.120.34.2'
pscp -batch -hostkey $hk -pw $pw docs/precios/aplicar-asador.py "${pi}:/tmp/aplicar-asador.py"
pscp -batch -hostkey $hk -pw $pw docs/precios/tarifas-pan-zuaza.json "${pi}:/tmp/tarifas-pan-zuaza.json"
pscp -batch -hostkey $hk -pw $pw docs/precios/tarifas-pan-tahona.json "${pi}:/tmp/tarifas-pan-tahona.json"
pscp -batch -hostkey $hk -pw $pw docs/precios/tarifas-pan-panmalato.json "${pi}:/tmp/tarifas-pan-panmalato.json"
pscp -batch -hostkey $hk -pw $pw docs/precios/systemd/tarifas-pan-zuaza.service "${pi}:/tmp/tarifas-pan-zuaza.service"
pscp -batch -hostkey $hk -pw $pw docs/precios/systemd/tarifas-pan-zuaza.timer "${pi}:/tmp/tarifas-pan-zuaza.timer"
plink -batch -hostkey $hk -pw $pw $pi "echo $pw | sudo -S -p '' sh -c 'install -d -m 755 /opt/malato-precios && install -m 644 /tmp/aplicar-asador.py /tmp/tarifas-pan-zuaza.json /tmp/tarifas-pan-tahona.json /tmp/tarifas-pan-panmalato.json /opt/malato-precios/ && install -m 644 /tmp/tarifas-pan-zuaza.service /tmp/tarifas-pan-zuaza.timer /etc/systemd/system/ && systemctl daemon-reload && systemctl enable --now tarifas-pan-zuaza.timer'"
```

Alternativa con cron (usar **una** de las dos, no las dos):
`docs/precios/cron/tarifas-pan-zuaza` en `/etc/cron.d/`; tampoco pasa
`--tarifas`, así que aplica todos los ficheros.

**Si hay que volver atrás:** la copia previa está en
`/home/malato/app-pedidos/data/backups/<fecha-hora>/app.db` y se puede
restaurar desde las Copias del asador. Ojo: restaurar la base entera devuelve
también pedidos y stock a ese momento. Para revertir solo los precios, es
mejor cambiar el fichero de tarifas o pedir revisión antes que restaurar.

## Añadir una tarifa futura

No hay que tocar código:

1. Añade a cada pan un tramo nuevo en `venta` (y en `compra` si ese proveedor
   la tiene: Zuaza y Tahona; PanMalato solo venta) con su `desde` (`AAAA-MM-DD`)
   y su `precio`. No borres los tramos anteriores.
2. Regenera Gestión y despliégala (`python .tools/generar-nube.py` +
   `subir-pi.ps1`): la página tiene que llevar el tramo nuevo incrustado.
3. Copia el JSON actualizado (y `aplicar-asador.py` si cambió) a
   `/opt/malato-precios/` en la Pi. El script del asador lo lee en cada pasada;
   el timer lo aplicará solo el día que toque. El servidor del asador también
   lee esos JSON en cada consulta (D-429), así que los pedidos con fecha de
   recogida dentro del tramo nuevo ya salen con el precio nuevo sin esperar al
   timer ni reiniciar.
4. Actualiza los precios esperados en `.tools/probar-tarifas.mjs` y
   `.tools/probar-asador-fechas.mjs` y pasa las pruebas (la segunda, contra el
   asador; ver abajo). Para el script del asador, `--fecha` sobre una copia.

Para un tramo nuevo de **Tahona** o **PanMalato**, además, hay que retocar la
prueba (`TAHONA` / `PANMALATO` y el bloque de «tramo futuro») para que
compruebe los precios nuevos; el mecanismo (JSON → timer → asador) ya está
probado con copias temporales.

El **1/1/2027 de Zuaza no es un caso de estos**: los tramos de 2027 ya están
en el fichero y ya van incrustados en la página desplegada.

## Pruebas

```
$env:BASE='http://127.0.0.1:8099/'
node .tools/probar-tarifas.mjs
node .tools/probar-tarifas.mjs --db "$env:TEMP\tarifas-asador\app-copia2.db"
node .tools/probar-asador-fechas.mjs
node .tools/probar-asador-fechas.mjs --solo-lectura
node .tools/probar-retirados.mjs
node .tools/probar-pi.mjs
```

- `probar-tarifas.mjs` valida los tres JSON (Zuaza: 8 panes, compra y venta,
  2026 y 2027, IVA/RE y regla por fecha; Tahona: 5 panes, compra **sin IVA** y
  venta 2026; PanMalato: 8 panes, solo venta 2026), la app en Chrome
  (`PANES_ZUAZA`, pantalla de Zuaza, cotejo, catálogo, `PRECIOS_TAHONA`,
  `precioPanTahona`, `precioPanPanmalato`, resumen de Zuaza con coste 2026 y
  2027) y el script del asador sobre una copia. Con `--db` usa esa copia
  (siempre trabaja sobre una copia temporal, nunca sobre el original); sin
  `--db` crea una base de prueba con los 21 panes.
- Asador: el **31/12/2026** no cambia nada de los 21 precios; el **1/1/2027**
  cambia solo los 8 de Zuaza (Tahona y PanMalato no tienen tramo 2027); la
  copia previa guarda todos los precios de antes; una segunda pasada es
  idempotente. Con copias temporales de los JSON de Tahona y PanMalato que
  llevan un tramo 2027: no se aplican antes de tiempo, se aplican el 1/1/2027
  (5 + 8) y la copia previa guarda el estado anterior. `--tarifas` con un solo
  fichero sigue funcionando.
- `--db` está pensado para una copia que todavía esté en tarifa 2026. La base
  de prueba sin `--db` sirve siempre.
- `probar-asador-fechas.mjs` (D-429) prueba el asador **por fecha de recogida**
  contra el servidor real (por defecto `http://100.120.34.2:8080/`, o `BASE` /
  `--base`): catálogo `?date=` (31/12/2026, 1/1/2027, 2/1/2027…), pantalla en
  Chrome sin ventana (precios de Panadería, borrador, reserva y total al abrir
  y al cambiar de fecha) y pedidos de prueba (31/12/2026 y 2/1/2027: `unit_price`
  por línea y total, edición con un pan nuevo a tarifa de la fecha, pedidos
  reales intactos y stock restaurado). **Crea** un festivo temporal para el
  31/12/2026, pedidos de prueba y la jornada del 31/12/2026, y borra el festivo
  y los pedidos en `finally`; `--solo-lectura` no crea pedidos, festivos ni
  jornadas nuevas (salta la comprobación del 31/12 en pantalla y los pedidos) y
  `--sin-navegador` salta Chrome. Borrar los pedidos no reinicia
  `next_order_number` de esos días ni borra la jornada del 31/12: el script lo
  avisa y hay que dejarlo a mano (como se hizo el 28/12/2026).
- `probar-pi.mjs` es la prueba completa de la app; no se ha debilitado. Incluye
  la sección `resumenCoste` (semana 21–27 dic 2026: 377,76 € con costes 2026 y
  412,77 € con la última tarifa, importes por pan y botón) y la de Retirados
  con Proveedor / Coste unitario.

Resultado de la última pasada (28/12/2026): `probar-tarifas` **TODO BIEN**
(441 comprobaciones con la copia real de la Pi; con la base de prueba, las
mismas salvo las que dependen de la copia), `probar-retirados` **TODO BIEN**,
`probar-pi` **TODO BIEN** en local y contra la Pi, y `probar-asador-fechas`
**TODO BIEN** contra el asador real de la Pi (**168/168** comprobaciones).

## Lo que no hace

- **No hay pantalla de «Precios de panadería» dentro de Gestión** (era opcional
  en el encargo): hoy se editan los JSON. No hay endpoint `/api/precios-pan`.
- No cambia los precios de **ningún otro** producto del asador (asador, pollos,
  etc.), ni los de Tahona/PanMalato más allá de los tramos que haya en sus
  ficheros.
- No inventa precios nuevos de Tahona ni PanMalato: los tramos 2027 de esos
  dos proveedores se añadirán cuando los diga la dueña.
- No modifica pedidos ya hechos: el asador guarda el precio de cada línea en
  `order_items.unit_price`; los pedidos nuevos usan la tarifa de la fecha de
  recogida (D-429) y las líneas nuevas de un pedido editado también; las
  líneas que ya estaban conservan su `unit_price`. No se reescriben pedidos
  antiguos.
- No cambia `products.price` al consultar una fecha: `price_base` es siempre
  el precio guardado. Solo el timer o la edición del catálogo lo cambian.
- No hay fusión automática del JSON de `docs/precios/` hacia
  `/opt/malato-precios/`: copiar los ficheros a la Pi es un paso del
  despliegue (ver arriba).

# Tarifas del pan de Zuaza · 2026 → 2027 (D-425)

**La tarifa se aplica sola por fecha.** El 1/1/2027 los precios nuevos entran
sin tocar código, sin regenerar la página y sin reiniciar nada. Hasta el
31/12/2026 se siguen usando los de 2026: nunca se aplican antes de tiempo.

La regla, para compra y para venta, es una sola:

> **Tarifa vigente = el tramo con `desde` más reciente que sea `<=` el día de hoy.**
> (Si no hubiera ningún tramo anterior, se usa el más antiguo.)

Fechas siempre en `AAAA-MM-DD`. La «fecha de hoy» es la del día en la Pi
(`Europe/Madrid`): en Gestión es `DIA`, la fecha que da el servidor —con
`new Date()` como respaldo si la página aún no ha cargado—; en el asador es
la fecha local del sistema cuando corre el script.

## El fichero único

`docs/precios/tarifas-pan-zuaza.json` es la única fuente de esta tarifa. La
usan **Gestión** (a través de `.tools/generar-nube.py`) y el **asador** (a
través de `aplicar-asador.py`). No hay precios de Zuaza escritos a mano en
ninguno de los dos.

```json
{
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

- **`compra`** es el coste que se usa en Gestión: **ya lleva dentro el IVA y
  el recargo de equivalencia**; no se le suma nada. `iva` y `re` se guardan
  como dato (y para calcular el margen del catálogo). Tipos: 4 % + 0,5 % para
  todos menos el Txoripan, que es 10 % + 1,4 %.
- **`venta`** es el PVP, el precio al que se vende en el asador (IVA incluido).
- El **Txoripan** se llama `txoripan` en el fichero (como en la pantalla de
  Zuaza), pero en el asador y en el catálogo su clave es `txoripan_zuaza`.
  La relación está en el propio fichero: `"alias": ["txoripan_zuaza"]`.

### Precios confirmados por la dueña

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

La pantalla de Zuaza mantiene su orden de siempre: Casero, Pasas/Nueces,
Integral, Txoripan, Molde, Barra Casera, Cereales y Maíz.

## Gestión (la app de la nube)

1. `.tools/generar-nube.py` lee `docs/precios/tarifas-pan-zuaza.json`, valida
   que estén los 8 panes con sus tramos de compra y venta, y lo incrusta tal
   cual en la página generada:
   `<script type="application/json" id="tarifas-pan-zuaza">…</script>`.
   Si falta el fichero o algún pan, el generador **para** con un aviso.
2. En la página, `PANES_ZUAZA` ya no es una lista fija: se construye en
   tiempo de ejecución con `construirPanesZuaza()` (que usa
   `precioPanZuaza(clave)` y `tramoPanZuaza`), leyendo `DIA`. Conserva
   exactamente la forma de siempre, `[[clave, nombre, "precio,con,coma"], …]`,
   y se reconstruye al cargar (`cargar()`) y en cada `pinta()`. Si `DIA`
   todavía está vacío, usa la fecha local (`new Date()`).
3. **Todos** los usos de `PANES_ZUAZA` (pantalla de Zuaza, cotejo de la
   factura, sumas por producto y el resto) leen esa misma lista ya
   actualizada. El precio de `PANES_ZUAZA` es el de **compra**; para consultar
   el de venta está `precioPanZuaza(clave, fecha, "venta")`.
4. El **catálogo de panes** (`docs/nube/extras/catalogo-panes.js`, solo Jefa)
   también lee el mismo JSON incrustado: los panes de Zuaza se muestran con
   el coste y el PVP vigentes, con esos dos campos **en solo lectura**, y el
   margen usa el IVA+RE que toca (1,045 o 1,114). Así «Guardar catálogo» no
   puede devolver los precios viejos al asador. Al guardar, el catálogo
   persiste esos valores en `panes.json` y los manda al asador; los demás
   proveedores (Tahona, PanMalato) siguen siendo editables a mano.

**Importante para el 1/1/2027:** los tramos de 2027 ya están en el JSON y,
por tanto, ya van incrustados en la página que se despliegue ahora. El día 1
no hay que regenerar ni desplegar. Solo hay que regenerar cuando se **añada un
tramo nuevo** al fichero (ver más abajo).

Para desplegar Gestión (lo hace el Lead, no este trabajo):

```
python .tools/generar-nube.py
pwsh -File .tools/subir-pi.ps1
```

`subir-pi.ps1` ya copia también los extras, incluido `catalogo-panes.js`.

## Asador (la app de la Pi)

- **Tabla y campo:** tabla `products` de `/home/malato/app-pedidos/data/app.db`.
  Los 8 panes de Zuaza son las filas con `category = 'panaderia'` y
  `grupo = 'zuaza'`. El precio de venta es `products.price`. Se emparejan por
  `products.clave`; el Txoripan es `txoripan_zuaza` (alias del fichero).
- **Script:** `docs/precios/aplicar-asador.py` (solo biblioteca estándar de
  Python 3; no necesita Node ni instalar nada). Lee el JSON, calcula el PVP
  vigente, y:
  - si los 8 precios ya son los que tocan, **no hace nada** (idempotente);
  - si hay cambios, **primero** guarda una copia de seguridad consistente de
    toda la base con la API de backup de SQLite (vale con el asador abierto y
    con WAL) en `data/backups/<AAAA-MM-DD_HHMMSS>/app.db`, un solo fichero;
  - actualiza los 8 precios dentro de una transacción (`BEGIN IMMEDIATE`) y
    comprueba antes de confirmar que los 8 quedan bien;
  - después de confirmar, vuelve a abrir la base y repite la comprobación
    (y `integrity_check`).
- **No toca** pedidos, stock, ni ningún otro producto. Tampoco toca la base si
  el pan no está o hay dos con la misma clave: en ese caso para y avisa.
- Copia de seguridad: se llama como las del asador (`2027-01-01_000500`), así
  que aparece en su lista de copias y se puede restaurar desde la app.
  Contiene los precios **de antes** del cambio.
- Opciones: `--db RUTA` (por defecto la base real de la Pi), `--tarifas RUTA`,
  `--fecha AAAA-MM-DD` (por defecto hoy), `--backups-dir RUTA`, `--dry-run`
  (enseña lo que haría sin copia ni cambios).

### Cómo se aplica y se programa en la Pi (lo hace el Lead)

No se ha instalado ni tocado nada en la Pi desde este trabajo. Los ficheros
para hacerlo están en `docs/precios/`:

```
docs/precios/aplicar-asador.py
docs/precios/tarifas-pan-zuaza.json
docs/precios/systemd/tarifas-pan-zuaza.service
docs/precios/systemd/tarifas-pan-zuaza.timer
docs/precios/cron/tarifas-pan-zuaza        (alternativa al timer)
```

**1 · Copiar los ficheros a la Pi** (desde este ordenador; `$pw` es la
contraseña de `jonserver`):

```powershell
$pw = $env:MALATO_PW
$hk = 'SHA256:Bu6CDPALdsd8HPlnpWoC699LzujpU7eX446cJ/ce0Ao'
$pi = 'jonserver@100.120.34.2'
pscp -batch -hostkey $hk -pw $pw docs/precios/aplicar-asador.py "${pi}:/tmp/aplicar-asador.py"
pscp -batch -hostkey $hk -pw $pw docs/precios/tarifas-pan-zuaza.json "${pi}:/tmp/tarifas-pan-zuaza.json"
pscp -batch -hostkey $hk -pw $pw docs/precios/systemd/tarifas-pan-zuaza.service "${pi}:/tmp/tarifas-pan-zuaza.service"
pscp -batch -hostkey $hk -pw $pw docs/precios/systemd/tarifas-pan-zuaza.timer "${pi}:/tmp/tarifas-pan-zuaza.timer"
pscp -batch -hostkey $hk -pw $pw docs/precios/cron/tarifas-pan-zuaza "${pi}:/tmp/tarifas-pan-zuaza.cron"
```

**2 · Instalar** en `/opt/malato-precios/` (root:root, 755; el script y el JSON
en 644) y el timer. En la misma sesión de PowerShell del paso 1 (si no,
vuelve a definir `$pw`, `$hk` y `$pi`):

```powershell
plink -batch -hostkey $hk -pw $pw $pi "echo $pw | sudo -S -p '' sh -c 'install -d -m 755 /opt/malato-precios && install -m 644 /tmp/aplicar-asador.py /tmp/tarifas-pan-zuaza.json /opt/malato-precios/ && install -m 644 /tmp/tarifas-pan-zuaza.service /tmp/tarifas-pan-zuaza.timer /etc/systemd/system/ && systemctl daemon-reload && systemctl enable --now tarifas-pan-zuaza.timer'"
```

(Equivale a entrar en la Pi y hacer:
`sudo install -d -m 755 /opt/malato-precios`,
`sudo install -m 644 /tmp/aplicar-asador.py /tmp/tarifas-pan-zuaza.json /opt/malato-precios/`,
`sudo install -m 644 /tmp/tarifas-pan-zuaza.service /tmp/tarifas-pan-zuaza.timer /etc/systemd/system/`,
`sudo systemctl daemon-reload`, `sudo systemctl enable --now tarifas-pan-zuaza.timer`.)

El servicio corre como **`malato`**, que es el dueño de la base y del proceso
del asador. No lo ejecutes como root: la copia y la base quedarían con otro
dueño. El script está en `/opt/malato-precios/`, separado de la app.

**3 · Comprobar en seco** (no toca nada; hoy debe decir «Sin cambios»):

```powershell
plink -batch -hostkey $hk -pw $pw $pi "echo $pw | sudo -S -p '' -u malato /usr/bin/python3 /opt/malato-precios/aplicar-asador.py --db /home/malato/app-pedidos/data/app.db --tarifas /opt/malato-precios/tarifas-pan-zuaza.json --dry-run"
```

Debe enseñar los 8 precios de 2026 y «Sin cambios». **No** pases
`--fecha 2027-01-01` sobre la base real antes del 1 de enero: eso aplicaría
la tarifa nueva antes de tiempo. La fecha de producción es siempre la del día
(el script no lleva `--fecha` en el servicio).

**4 · Programación.** El timer de systemd ejecuta el script **todos los días a
las 00:05** (hora local de la Pi, `Europe/Madrid`), con `Persistent=true` (si
la Pi estaba apagada, lo lanza al encenderla). Es idempotente: del 2 de enero
en adelante no cambia nada. El 1/1/2027, en la primera pasada, pone los 8
precios nuevos. El timer ya queda activado en el paso 2.

Comprobar:

```
systemctl list-timers tarifas-pan-zuaza.timer --all
journalctl -u tarifas-pan-zuaza.service -n 30 --no-pager
```

**Alternativa con cron** (usar UNA de las dos, no las dos): en vez del timer,
instalar el fichero de cron:

```powershell
plink -batch -hostkey $hk -pw $pw $pi "echo $pw | sudo -S -p '' sh -c 'install -m 644 /tmp/tarifas-pan-zuaza.cron /etc/cron.d/tarifas-pan-zuaza'"
```

deja el cron así (el usuario va antes del comando):

```
5 0 * * * malato /usr/bin/python3 /opt/malato-precios/aplicar-asador.py --db /home/malato/app-pedidos/data/app.db --tarifas /opt/malato-precios/tarifas-pan-zuaza.json >> /home/malato/app-pedidos/data/logs/tarifas-zuaza.log 2>&1
```

A diferencia del timer, cron **no recupera** una pasada perdida si la Pi
estaba apagada a las 00:05: la haría al día siguiente. Si se usa cron, no se
activa el timer (`systemctl disable --now tarifas-pan-zuaza.timer`).

**5 · El día 1/1/2027.** No hay que hacer nada: a las 00:05 el timer pasa la
tarifa a 2027. Para verlo sin esperar (o si la Pi estuvo apagada y no se usa
`Persistent`), se puede lanzar una pasada a mano:

```
sudo -u malato /usr/bin/python3 /opt/malato-precios/aplicar-asador.py --db /home/malato/app-pedidos/data/app.db --tarifas /opt/malato-precios/tarifas-pan-zuaza.json
```

y comprobar que quedan los 8 precios nuevos y que hay una copia nueva en
`/home/malato/app-pedidos/data/backups/`.

**Si hay que volver atrás:** la copia previa está en
`/home/malato/app-pedidos/data/backups/<fecha-hora>/app.db` y se puede
restaurar desde las Copias del asador. Ojo: restaurar la base entera devuelve
también pedidos y stock a ese momento. Para revertir solo los precios, es
mejor cambiar el fichero de tarifas o pedir revisión antes que restaurar.

## Añadir una tarifa futura

No hay que tocar código:

1. Añade a cada pan un tramo nuevo en `compra` y en `venta`, con su `desde`
   (`AAAA-MM-DD`) y su `precio`. No borres los tramos anteriores.
2. Regenera Gestión y despliégala (`python .tools/generar-nube.py` +
   `subir-pi.ps1`): la página tiene que llevar el tramo nuevo incrustado.
3. Copia el JSON actualizado a `/opt/malato-precios/tarifas-pan-zuaza.json`
   en la Pi. El script del asador lo lee en cada pasada; el timer lo aplicará
   solo el día que toque.
4. Actualiza los precios esperados en `.tools/probar-tarifas.mjs` y, si aplica,
   pasa la prueba con `--fecha` sobre una copia.

El **1/1/2027 no es un caso de estos**: los tramos de 2027 ya están en el
fichero y ya van incrustados en la página que se desplegará ahora.

## Pruebas

```
$env:BASE='http://127.0.0.1:8099/'
node .tools/probar-tarifas.mjs
node .tools/probar-tarifas.mjs --db "$env:TEMP\tarifas-asador\zuaza-app-copia.db"
node .tools/probar-pi.mjs
```

- `probar-tarifas.mjs` valida el JSON (8 panes, compra y venta, 2026 y 2027,
  IVA/RE y regla), la app en Chrome (PANES_ZUAZA, pantalla de Zuaza, cotejo y
  catálogo) y el script del asador sobre una copia: el **31/12/2026** no
  cambia nada, el **1/1/2027** cambia los 8, la copia previa guarda los
  precios de antes, y una segunda pasada es idempotente. Con `--db` usa esa
  copia (siempre trabaja sobre una copia temporal, nunca sobre el original);
  sin `--db` crea una base de prueba con los 8 panes.
- `--db` está pensado para una copia que todavía esté en tarifa 2026 (la
  migración). La base de prueba sin `--db` sirve siempre.
- `probar-pi.mjs` es la prueba completa de la app; no se ha debilitado.

Resultado de la última pasada (28/12/2026): `probar-tarifas` **TODO BIEN**
(286 comprobaciones con la copia real de la Pi; 280 con la base de prueba) y
`probar-pi` **TODO BIEN**.

## Lo que no hace

- No cambia los precios de la Tahona ni de PanMalato, ni sus tramos.
- No modifica pedidos ya hechos: el asador guarda el precio de cada línea en
  `order_items.unit_price`; los pedidos nuevos usan el `products.price` del
  momento.
- No instala nada en la Pi ni hace push (lo hace el Lead).

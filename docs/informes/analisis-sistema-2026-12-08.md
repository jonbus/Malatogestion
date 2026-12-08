# Análisis del sistema · 8 de diciembre de 2026

**Hora:** 15:50 (Europe/Madrid)  
**Máquina:** OrangePi 4 Pro · `orangepi4pro`  
**App:** MalatoGestión · `/opt/malato-gestion`

## Resumen

El sistema está **operativo**. La app responde en local, el portero de `/workers` responde y la URL pública responde **200**. Los datos de la tienda están en `estado.json`, con **2.695 marcas** y versión **4.818**. No hay datos de prueba en `actividades.json`.

Se han corregido las dos incidencias de mantenimiento detectadas:

1. **`malato-gestion-extras.timer`**: el instalador ya es idempotente y no intenta parchear un servidor que ya inyecta el panel. El servicio terminó correctamente.
2. **`cloudflared`**: actualizado de 2026.10.0 a **2026.12.0**. La URL pública sigue respondiendo 200.

Queda una característica conocida, no un fallo: **la app no tiene actividades propias por tienda/coordinadora**; todas heredan de la general.

## Servicios

| Servicio | Estado |
|---|---|
| `malato` (asador) | activo |
| `malato-gestion` (app 3001) | activo |
| `malato-workers-gateway` (portero 3002) | activo |
| `cloudflared.service` (túnel real) | activo · 2026.12.0 |
| `cloudflared-supermalato.service` | inactivo/legado |
| `tailscaled` | activo |

La URL pública `https://supermalato.es/workers/` responde **200**. El túnel real es `cloudflared.service`; `cloudflared-supermalato.service` es una unidad antigua que no está en uso.

## Servicios en fallo

| Unidad | Estado | Lectura |
|---|---|---|
| `apt-daily-upgrade.service` | failed | Actualización diaria de APT. No afecta a la app, pero conviene revisar. |
| `systemd-networkd-wait-online.service` | failed | Espera de red; habitual en esta Pi si otra unidad ya configuró la red. |
| `zramswap.service` | failed | Swap comprimido no activo; la Pi tiene memoria suficiente ahora mismo. |

## Aplicación y datos

- App local: **HTTP 200**.
- Portero local `/workers/`: **HTTP 200**.
- URL pública `/workers/`: **HTTP 200**.
- `estado.json`: **278 KB**, **2.695 marcas**, versión **4.818**.
- `claves.json`: **6 trabajadores**.
- `panes.json`: **20 productos**.
- `actividades.json`: **vacío**; no hay cambios de prueba.
- La app incluye la copia actualizada en `docs/integracion/gestion/` y el extra `extras/actividades.js`.

## Incidencias corregidas

- **Instalador de extras:** ahora detecta que `servidor-local.mjs` ya inyecta `jefa-asador.js` y los proxies, termina con éxito y no vuelve a fallar cada 10 minutos. Copia de seguridad: `instalar.sh.bak-*`.
- **Cloudflared:** paquete 2026.12.0 instalado; binario anterior guardado como `/usr/bin/cloudflared.bak-*`; servicio reiniciado y URL pública comprobada.

## Recursos

- Uptime: **40 días**.
- Carga: **0,48 / 0,47 / 0,44**.
- Disco `/`: **4,9 GB de 58 GB (9 %)**; **52 GB libres**.
- Memoria: **1,3 GB de 5,7 GB**; **4,4 GB disponibles**.
- Copias de gestión: hasta **2026-12-07 23:00**; la copia de hoy aún no se ha ejecutado a esta hora.

## Git y copia

- Repositorio: `git@github.com:jonbus/Malatogestion.git`.
- Rama: `main`.
- La copia de GitHub incluye la documentación, los informes, los bocetos y la copia de la app viva.
- **No se sube** `docs/privado/` (tablas con contraseñas), `.datos/`, `.pin` ni estados de la tienda.

## Riesgos y recomendaciones

1. **Revisar `apt-daily-upgrade`**, `systemd-networkd-wait-online` y `zramswap`; no son urgentes para la app, pero son deuda de mantenimiento.
2. **Claves históricas:** añadir o quitar actividades cambia el orden de las listas; las marcas antiguas pueden desplazarse. Si se quiere blindar, migrar a identificadores fijos por actividad.
3. **Actividades específicas:** hoy Tienda 1/2/3 y Coordinación 1/2 comparten la general. Si se quieren listas propias, hay que añadir almacenamiento por perfil.
4. **Copias:** la copia diaria de hoy aún no se había ejecutado a las 15:45; verificar que el timer de las 23:00 siga activo.

## Conclusión

La parte crítica —app, datos, portero y URL pública— **funciona**. Los dos puntos de mantenimiento que fallaban ya están corregidos; solo quedan las unidades secundarias de APT, red y zram.

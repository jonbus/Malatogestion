# Simulador de Charcutería · demo multiagente

Demostración **aislada** para enseñar a la Jefa cómo se puede desarrollar un bloque de Gestión con varios agentes. **No está conectado a MalatoGestión, al asador ni a ninguna base de datos.**

## Abrir

Abre `index.html` en el navegador. Funciona en local, sin servidor y sin red.

- `Catálogo`: CRUD de productos por proveedor, coste sin IVA, PVP con IVA, margen y activo/inactivo.
- `Cómo se hizo · 4 agentes`: explica el reparto de trabajo y los handoffs.
- `Restablecer ejemplo`: vuelve a los datos ficticios iniciales.
- Los cambios se guardan en `localStorage` del navegador.

## Cómo se construyó

Se lanzaron **tres agentes en paralelo** y luego un **agente integrador** unió el resultado:

| Agente | Aportación |
|---|---|
| **Analista funcional** | Alcance, modelo de datos, reglas de IVA/margen, claves estables y criterios de aceptación. |
| **Diseñadora de interfaz** | Cabecera, pestañas por proveedor, KPIs, tabla, modal de alta/edición, microcopy y responsive. |
| **QA** | Casos de prueba, cálculo del margen, duplicados, borrado, persistencia y errores de localStorage. |
| **Integrador** | Eligió los datos ficticios, construyó el HTML/CSS/JS, conectó localStorage y probó el flujo. |

### Handoff real

> Analista → “Convierte el bloque de panes en un modelo de charcutería con proveedores, coste/PVP, margen y CRUD.”
>
> Diseñadora → “Diseña la tabla y el formulario, con margen visible y alerta de bajo coste.”
>
> QA → “Dame los casos de prueba del CRUD, los cálculos y localStorage.”
>
> Integrador → “Une las propuestas y construye un HTML autocontenido sin tocar la app.”

## Decisiones de la demo

- **Proveedores ficticios:** Cárnicas Duero, Embutidos Sierra y Ahumados Norte.
- **Claves estables:** `CD-001`, `ES-001`, `AN-001`… No cambian al renombrar; serían la unidad de sincronización futura con el asador.
- **Coste:** sin IVA. **PVP:** con IVA.
- **IVA por producto:** charcutería **10 %**, pan 4 %, otros 21 %. Siempre se suma el recargo de equivalencia del **0,5 %**.
- **Margen:** `PVP / (1 + IVA + 0,005) − Coste`; se muestra sobre PVP sin IVA y sobre coste.
- **Quitar:** en la demo borra la fila; en la app real se haría con la lógica de desactivación e histórico.
- **Persistencia:** solo `localStorage` (`malato.charcuteria.sim.v1`). No hay red ni API.

## Pruebas realizadas

- Carga inicial con 3 proveedores y datos ficticios.
- Cambio de proveedor sin mezclar filas.
- Alta de producto con clave automática.
- Edición de nombre, coste, PVP y activo.
- Recálculo de margen en vivo:
  - 6,00 € coste / 9,50 € PVP con IVA 10 % → **+2,60 €/kg**, **+30,2 % s/ PVP**, **+43,3 % s/ coste**.
- Aviso rojo cuando el PVP no cubre coste + impuestos.
- Nombre duplicado bloqueado dentro del mismo proveedor.
- Borrado con confirmación.
- Persistencia tras recargar.
- Restablecer ejemplo.
- Sin peticiones de red; HTML autocontenido.

## Límites

- No lee ni escribe en MalatoGestión.
- No toca el asador.
- No usa datos reales de proveedores, clientes ni precios.
- No implementa permisos, stock, lotes, merma, pedidos a proveedor ni impresión.

# MalatoGestión · análisis de casos de uso por perfil

**Fecha:** 12 de diciembre de 2026  
**Alcance:** app actual de tienda, coordinación y jefatura  
**Base:** menús, datos y funciones reales de `public/index.html`, `extras/actividades.js` y la API local. No es un diseño teórico: los casos se han reconstruido desde la navegación y las acciones que ya existen.

---

## 1. Resumen ejecutivo

La aplicación no es un ERP completo: es una **herramienta de ejecución y seguimiento del trabajo diario** de una tienda pequeña. Su núcleo es:

1. Cada persona entra con su perfil.
2. Consulta las rutinas y tareas que le tocan según el día.
3. Marca lo que va haciendo.
4. Deja constancia de incidencias y encargos.
5. La jefa consulta el estado, hace pedidos, administra precios y lleva la parte administrativa.

El modelo tiene tres perfiles operativos:

| Perfil | Personas | Función principal | Nivel de decisión |
|---|---:|---|---|
| **Tienda** | 3 | Ejecutar apertura/atención/cierre, reponer, limpiar y registrar el día | Ejecución |
| **Coordinación** | 2 | Abrir la tienda, hornadas, fruta, pedidos, montaje y cierre | Ejecución + coordinación |
| **Jefa / Gerencia** | 1 | Compras, precios, caja, proveedores, personal, administración y supervisión | Gestión |

La app permite además **hacer de otro puesto**: la tienda puede hacer coordinación, coordinación puede hacer tienda y la jefa puede hacer coordinación. No es un cambio de usuario: es una delegación temporal y el autor real queda registrado.

---

## 2. Actores y frontera del sistema

### Actores primarios

- **Tienda**: persona de tienda, con turnos de mañana, tarde o domingo.
- **Coordinación**: coordinadora 1 o 2.
- **Jefa / Gerencia**: propietaria o responsable.

### Actor secundario

- **Sistema / API**: guarda estado, tareas, notas, encargos y sincronización.
- **GreenVB / proveedores**: origen de artículos, precios y mercancía; no es un actor de la app antigua, pero condiciona pedidos y stock.

### Frontera

Dentro de la app: rutinas, tareas, notas, encargos, pan, recuento, calendario, cumplimiento, precios, ofertas, personal y administración.

Fuera de la app: TPV, stock real, compras a proveedores, cobros, facturación y logística.

---

## 3. Catálogo de casos de uso

### 3.1 Casos comunes a todos los perfiles

| ID | Caso de uso | Actor | Resultado |
|---|---|---|---|
| C01 | Entrar y elegir persona | Todos | Sesión identificada |
| C02 | Cambiar fecha y contexto | Todos | Se consulta otro día |
| C03 | Hacer de otro puesto | Todos | Se trabaja sobre la lista del otro perfil |
| C04 | Consultar rutina y tareas | Todos | Se ve el trabajo previsto |
| C05 | Marcar tarea o subtarea | Todos | Progreso actualizado |
| C06 | Añadir nota o incidencia | Todos | Información compartida |
| C07 | Consultar cumplimiento | Todos | Porcentaje y evolución |
| C08 | Consultar calendario y turnos | Todos | Disponibilidad y horario |
| C09 | Editar el texto de una tarea | Todos | Cambio global en la plantilla |

#### C01 · Entrar y elegir persona

- **Precondición:** la app está disponible.
- **Flujo principal:** elegir puesto → elegir persona → introducir contraseña → cargar datos.
- **Alternativa:** contraseña incorrecta; se vuelve a pedir.
- **Resultado:** menú personalizado y estado del día.

#### C03 · Hacer de otro puesto

- **Precondición:** hay una sesión iniciada.
- **Flujo:** pulsar «Hacer de…» → elegir el puesto → se abre su menú y sus tareas.
- **Regla:** el tick queda en la lista del puesto que se está haciendo, con el nombre de quien lo hizo.
- **Resultado:** cobertura sin crear otra cuenta.
- **Riesgo:** no hay una autorización adicional; la confianza está en el usuario.

#### C05 · Marcar tarea o subtarea

- **Precondición:** tarea visible en el día o bloque.
- **Flujo:** pulsar la tarea → marcar/desmarcar → guardar.
- **Efectos:** actualiza progreso, cumplimiento, barra del día y posible cascada.
- **Alternativa:** error de red; queda pendiente de envío y se reintenta.

#### C07 · Consultar cumplimiento

- **Datos:** tareas hechas / tareas previstas.
- **Vista:** hoy, últimos 5 días, porcentaje y media.
- **Limitación:** mide cierre de tareas, no calidad, tiempo ni evidencia.

---

### 3.2 Tienda

| ID | Caso de uso | Disparador | Resultado |
|---|---|---|---|
| T01 | Abrir turno de mañana o tarde | Entrada al turno | Rutina y tareas del día abiertas |
| T02 | Ejecutar rutina diaria | Inicio del turno | Tareas base completadas |
| T03 | Ejecutar tareas del día de la semana | Día concreto | Limpiezas o reposiciones específicas |
| T04 | Registrar el pan | Llegada/venta de pan | Registro del pan del día |
| T05 | Gestionar encargos y avisos | Encargo recibido | Encargo visible y entregable |
| T06 | Hacer recuento del asador | Lunes o necesidad | Recuento guardado |
| T07 | Cerrar la tienda | Fin del día | Cierre completo y caja |
| T08 | Hacer de coordinación | Cobertura | Tareas de coordinación |

#### T01 · Abrir turno

**Flujo principal**

1. Entrar con la persona de tienda.
2. Elegir **Mañana** o **Tarde**.
3. Ver la rutina base, las tareas del día y «Antes de irse».
4. Marcar tareas y subtareas.
5. Añadir notas si algo no se puede hacer.

**Excepciones**

- No hay tarea del día para ese día: se muestra el aviso correspondiente.
- La tarea requiere producto o utillaje: se indica en la propia tarea.

#### T07 · Cerrar la tienda

Incluye:

- Limpieza y retirada de basura.
- Apagado de luces, aire y extractores.
- Recogida de fruta y pan.
- Desinfección de maquinaria.
- Caja.
- Apagado de balanzas, teléfono y datáfono.
- Alarma, persiana y cierre.

Es el caso de uso con más dependencias físicas y mayor riesgo operativo.

---

### 3.3 Coordinación

| ID | Caso de uso | Disparador | Resultado |
|---|---|---|---|
| CO01 | Abrir con patrón A o B | Llegada | Apertura adaptada al día |
| CO02 | Ejecutar bloques de apertura | Inicio de apertura | Hornadas y tienda listas |
| CO03 | Ejecutar rutina diaria | Durante el día | Pedidos, lineal y reposición |
| CO04 | Ejecutar tareas del día | Día concreto | Cadagua, pollos, bollería, etc. |
| CO05 | Preparar y pasar pedidos | Necesidad de reposición | Pedido en curso |
| CO06 | Registrar pan y encargos | Llegada/entrega | Trazabilidad del pan |
| CO07 | Hacer recuento / inventario | Necesidad de control | Recuento guardado |
| CO08 | Cerrar coordinación | Fin del día | Caja 3 y cámaras revisadas |
| CO09 | Hacer de tienda | Cobertura | Tareas de tienda |

#### CO01 · Apertura A/B

- **Patrón A:** lunes a sábado, apertura a las 8:00 (sábado 9:00).
- **Patrón B:** domingos y festivos, apertura a las 10:00.
- **Diferencia:** el domingo la coordinadora hace sola la apertura y a las 9:00 entran cocina y tienda.
- **Bloques:** al llegar, hornada, segunda hornada, antes de abrir y una vez abierta.

#### CO05 · Pedidos

- Preparar pedidos.
- Pasar pedidos.
- Revisar utillaje y subirlo del almacén.
- Guardar encargos semanales.
- Pedido de fruta los lunes y viernes.
- Pedido de planta/DiTrans desde jefatura.

---

### 3.4 Jefa / Gerencia

| ID | Caso de uso | Disparador | Resultado |
|---|---|---|---|
| J01 | Entrar y apoyar en tienda | Inicio del día | Presencia en tienda hasta las 9:00 |
| J02 | Mirar bancos y hacer caja | Inicio del día | Caja y bancos controlados |
| J03 | Dar entrada a mercancía | Recepción | Género registrado |
| J04 | Actualizar precios y etiquetas | Cambio de precio/novedad | Precios y etiquetas actualizados |
| J05 | Pedidos Cofresa y Digasa | Lunes/martes/miércoles | Pedido preparado/transmitido |
| J06 | Pedido de planta / DiTrans | Lunes a martes | Pedido de central cerrado |
| J07 | Preparar ofertas y cartelería | Antes del «hasta» | Oferta y stoppers listos |
| J08 | Frutas Tito: precios y etiquetas | Semanal | Fruta etiquetada |
| J09 | Facturas, talones y papeles | Recepción/contabilidad | Documentación ordenada |
| J10 | Horas, asesoría fiscal e hipoteca | Mensual | Obligaciones administrativas |
| J11 | Extracto bancario y cotejo | Del 20 al 30 | Extracto cuadrado |
| J12 | Personal, turnos y ausencias | Necesidad | Planificación actualizada |
| J13 | Editar texto de tareas e historial | Cambio de proceso | Plantilla o historial actualizado |
| J14 | Hacer de coordinación | Cobertura | Tareas de coordinación |

#### J04 · Precios y etiquetas

1. Detectar producto nuevo o cambio de precio.
2. Actualizar precio.
3. Sacar etiqueta.
4. Colocarla en tienda.
5. En ofertas, preparar cartelería y stoppers.

**Dependencia:** los precios definitivos viven en GreenVB; la app nueva de gestión todavía no sustituye esa fuente.

#### J05 · Pedidos a proveedores

- **Cofresa:** antes de las 11:00 del lunes.
- **Digasa:** contar leche, refrescos y cervezas; pedir al comercial.
- **Oferta manual:** estudiarla y preparar pedido.
- **Planta:** lunes y martes.
- **Frutas Tito:** precios y etiquetas.
- **Cierre:** validar y transmitir por DiTrans.

---

## 4. Matriz de permisos observada

| Acción | Tienda | Coordinación | Jefa |
|---|:---:|:---:|:---:|
| Entrar y consultar su menú | Sí | Sí | Sí |
| Marcar tareas de su perfil | Sí | Sí | Sí |
| Hacer de otro puesto | Sí | Sí | Sí |
| Añadir notas e incidencias | Sí | Sí | Sí |
| Registrar pan | Sí | Sí | Sí |
| Crear/gestionar encargos | Sí | Sí | Sí |
| Borrar encargos | No | No | Sí |
| Editar texto de tareas | Sí | Sí | Sí |
| Precios, etiquetas y ofertas | No | No | Sí |
| Pedidos y proveedores | No | Parcial | Sí |
| Caja, bancos y asesorías | No | No | Sí |
| Personal, turnos y ausencias | No | Parcial | Sí |

> **Matriz observada, no un RBAC formal.** La app separa por navegación y menús, pero no impone permisos duros en cada endpoint. Es una decisión de confianza operativa.

---

## 5. Flujo de trabajo por perfil

### Tienda

```text
Entrar
  → elegir mañana/tarde
  → rutina base
  → tareas del día
  → marcar/subtareas + notas
  → antes de irse
  → cierre
  → cumplimiento
```

### Coordinación

```text
Entrar
  → apertura A/B
  → bloques de hornada y montaje
  → rutina del día
  → pedidos/encargos
  → cierre de coordinación
  → cumplimiento
```

### Jefa

```text
Entrar
  → tienda hasta las 9:00
  → bancos y caja
  → entrada de mercancía
  → precios/etiquetas
  → pedidos y ofertas
  → administración
  → seguimiento
```

---

## 6. Diagramas UML

### Tienda

![Casos de uso · Tienda](informes/uc-tienda.png)

### Coordinación

![Casos de uso · Coordinación](informes/uc-coordinacion.png)

### Jefa / Gerencia

![Casos de uso · Jefa](informes/uc-jefa.png)

### Lámina conjunta

![UML de casos de uso por perfil](informes/casos-uso-perfiles.png)

Los fuentes PlantUML están en:

- `docs/informes/uc-tienda.puml`
- `docs/informes/uc-coordinacion.puml`
- `docs/informes/uc-jefa.puml`

---

## 7. Análisis crítico

### Fortalezas

1. **Modelo muy pegado a la operación real:** las tareas incluyen nombres, partes y avisos concretos.
2. **Cobertura entre perfiles:** el «hacer de» evita bloqueos por ausencias.
3. **Trazabilidad básica:** se guarda quién marca cada tarea.
4. **Cumplimiento visible:** permite detectar días flojos.
5. **Ciclo diario completo:** apertura, día y cierre.
6. **Conocimiento operativo centralizado:** no depende solo de la memoria.

### Riesgos

1. **Permisos difusos:** la navegación no equivale a autorización.
2. **Exceso de dependencia de la persona:** muchas tareas requieren contexto que no está en la app.
3. **Cumplimiento sin calidad:** una tarea marcada no demuestra que esté bien hecha.
4. **Stock desconectado:** la app no descuenta existencias ni cruza ventas.
5. **Duplicidad de fuentes:** GreenVB, app antigua y app nueva pueden discrepar.
6. **Sin evidencia:** no hay fotos, firmas ni comprobaciones físicas salvo excepciones.
7. **Tareas críticas con avisos textuales:** el riesgo depende de que alguien lea el aviso.
8. **Notificaciones limitadas:** no hay un sistema formal de alertas y escalado.

### Oportunidades

- Estado de tarea: pendiente / en curso / hecha / bloqueada / no aplica.
- Foto o comprobación en tareas críticas.
- Firma o doble check en caja y cierre.
- Panel por perfil con carga y bloqueos.
- Alertas si una tarea crítica sigue pendiente a una hora.
- Integración de stock y recepciones.
- Historial de cambios y auditoría.
- Modo móvil para tienda y coordinación.

---

## 8. Backlog recomendado

### Prioridad alta

1. Definir permisos formales por perfil y endpoint.
2. Añadir estado y comentario obligatorio en tareas bloqueadas.
3. Registrar autor, fecha y hora de cada cambio.
4. Alertas de tareas críticas no cerradas.
5. Evidencia en caja, cierre y recepción de mercancía.

### Prioridad media

6. Panel de carga por persona y día.
7. Historial de cumplimiento por semanas.
8. Integración con stock y ventas.
9. Plantillas editables con validación.
10. Informe de incidencias recurrentes.

### Prioridad baja

11. Firma digital.
12. Fotos en tareas.
13. Notificaciones push.
14. Modo offline avanzado.

---

## 9. Trazabilidad técnica

El análisis se apoya en:

- `MENU_POR_PUESTO` y `FILA_DIA`: menús de cada perfil.
- `DATOS`: rutinas de tienda, coordinación y jefatura.
- `cumplimientoHoy`, `barrasUltimos5`, `bloqueCumplimiento`: seguimiento.
- `tocarEn`, `hechaEn`, `lanzarCascada`: marcado y cascadas.
- `abrirDeOtro`, `prestado`: cobertura entre perfiles.
- `pintaPanes`, `pintaCalendario`, `pintaTurnos`: pan, calendario y turnos.
- `gestión de encargos`, `bloqueLlamada`, `bloqueRecuento`: operación.
- `extras/actividades.js`: informes y cumplimiento de Tienda/Coordinación.

---

## 10. Conclusión

La app está bien orientada a **ejecución diaria**, pero todavía trata los permisos y la trazabilidad como confianza operativa, no como control formal. El siguiente salto no es añadir más botones: es convertir las tareas en un **flujo con estado, evidencia y responsables**, y conectar ese flujo con stock, compras y ventas.

El UML muestra tres vistas del mismo sistema: la tienda ejecuta, coordinación coordina la apertura y el día, y jefatura gobierna compras, precios, administración y seguimiento. La zona más valiosa y más frágil es la **coordinación**, porque concentra apertura, hornadas, pedidos, montaje y cierre en muy pocas personas.

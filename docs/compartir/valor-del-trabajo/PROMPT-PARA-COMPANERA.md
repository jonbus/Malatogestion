# Cómo enviar el plugin «Valor del trabajo» a una compañera

## 1 · Envía el ZIP

Envía el archivo **`valor-del-trabajo.zip`** que está en esta misma carpeta. Dentro va:

- `work-value/` — el plugin completo (Host + cliente + locales + icono + docs).
- `PROMPT-PARA-COMPANERA.md` — el prompt que tiene que pegar en su Harness.

No hay datos de sesiones, ni claves, ni configuración tuya dentro del ZIP.

## 2 · Que lo descomprima y copie el prompt

Tu compañera descomprime el ZIP donde quiera (por ejemplo, `~/Descargas/valor-del-trabajo`). Después copia el bloque de abajo en el chat de **su** Harness y cambia `[RUTA]` por la ruta real de la carpeta `work-value`.

Si está en **tu mismo equipo** y usa otro perfil, puedes pasarle directamente esta ruta, sin ZIP:

```
/home/jon/Harness_aplicaciones/dsh-plugins/work-value
```

## 3 · Prompt para pegar en el Harness de tu compañera

```text
Quiero instalar en mi perfil de DeepSeek Harness el plugin local «Valor del trabajo» (@local/work-value), el mismo que ya funciona en otro equipo. El paquete está en esta ruta:

[RUTA]

Debe ser una carpeta que contenga package.json, cordis.patch.yml, index.js, ledger.js, client.js, locale/, docs/ e icon.svg. Trabaja solo en mi perfil de DSH; no toques ninguna aplicación de la tienda, ni datos reales, ni otros plugins.

Pasos:
1. Comprueba la versión de DSH y el perfil activo. Si no es una versión reciente que tenga los servicios sessionQuery y connection.fetch, dímelo antes de instalar.
2. Valida que la carpeta existe y que contiene esos archivos. No reescribas el plugin a mano ni copies archivos al perfil a mano.
3. Instala el bundle con plugin_manager install_bundle usando la ruta absoluta de la carpeta del plugin.
4. Comprueba que el bundle @local/work-value queda enabled y active, sin warnings y sin restart-required. Si hace falta recargar, pídeme que recargue la página.
5. Pídeme que abra la barra lateral izquierda y comprueba que aparece «Valor del trabajo». Abre la página y verifica que muestra proyectos, sesiones y peticiones con su contador. En el chat de cada sesión debe aparecer una barra debajo del redactor con la sesión y el acumulado del proyecto (todas las sesiones anteriores), y una tira de métricas encima de cada petición que escriba código. La barra debe salir en todas las sesiones, también en las que aún no tienen código.
6. Si algo falla, dime el error exacto y el estado del bundle; no inventes una instalación alternativa.
7. Al terminar, explícame cómo cambiar el precio/hora y las líneas/hora desde la propia página (se guardan en el navegador).

Criterios de aceptación:
- Entrada «Valor del trabajo» visible y activa en la barra lateral izquierda.
- Página con contador por proyecto y detalle por sesión/petición.
- Barra en el chat con sesión + acumulado del proyecto, presente en todas las sesiones, y tira por petición actualizándose al trabajar.
- Sin errores en la consola del navegador y sin cambios en la aplicación de la tienda.

Notas:
- Es un plugin local sin dependencias externas; lee los registros locales de las sesiones y no envía datos fuera del equipo.
- Los valores por defecto son 60 €/h y 25 líneas/hora; se cambian en la página.
- Si no tienes la herramienta plugin_manager, dime cómo usar Plugins > Añadir plugin con la carpeta local; no edites el perfil a mano.
```

## 4 · Si su DSH es más antiguo

El plugin se probó con DSH **0.2.2-rc.5** en el perfil web. Si su versión es anterior y falla algún servicio (`sessionQuery`, `connection.fetch`, `conversation.composer.dock`), es mejor actualizar DSH antes de forzar la instalación. Que te diga la versión y el error exacto.

## 5 · Qué no hay que enviar

- No envíes tu carpeta `~/.dsh` ni tu `cordis.patch.yml`: no hace falta y puede llevar credenciales.
- No envíes el estado de la tienda ni capturas con datos reales.
- El ZIP solo contiene el código del plugin; cada persona verá sus propias sesiones y proyectos.

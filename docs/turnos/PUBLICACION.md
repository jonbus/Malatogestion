# Turnos · borrador, publicación y nóminas

La tabla semanal de la Jefa (`propuesta-dias-A.html`) ya no vive solo en `localStorage`.
Ahora tiene un **estado central** y una **publicación con confirmación**.

## Fuente de los datos

| Pieza | Dónde está | Qué es |
|---|---|---|
| Cuadrante base 2026 | `datos-cuadrante-2026.json` | 53 semanas: rotación base + 16 semanas reales de verano. Es la base de las nóminas 2026. |
| Cuadrante base 2027 | `datos-cuadrante-2027.json` | 53 semanas: rotación base y festivos calculados (sin verano real todavía). |
| Vista 2026-2027 | `datos-cuadrante-2026-2027.json` | 105 semanas para la tabla A y el calendario. |
| Ediciones de la Jefa | Cloudflare KV, clave `turnos` | El borrador y la última versión publicada, en forma de ediciones por semana/persona/día. |
| Cuadrante publicado | `datos-publicados-2026.json` | La base con las ediciones publicadas ya aplicadas. Es la fuente del Excel y los PDF. |
| Tabla en la app | `propuesta-dias-A.html` incrustada | Muestra el borrador, guarda en el servidor y publica. |
| Calendario / El día | `docs/nube/public/index.html` | Usa el cuadrante base + las ediciones publicadas (`/api/turnos`). |

## Qué ocurre al editar y al publicar

1. La Jefa toca una casilla: se guarda en este navegador y, a los pocos instantes, como
   **borrador** en el servidor (`POST /api/turnos/borrador`). El calendario y las nóminas
   siguen usando la última versión publicada.
2. La Jefa pulsa **Publicar…** y confirma. El servidor guarda:
   - la versión `publicado`,
   - el historial con autor, fecha, número de celdas y detalle de lo cambiado,
   - y vacía el borrador.
3. El calendario y El día recargan las ediciones publicadas contra la base. En la app de la Jefa
   se repinta en el acto; el resto de dispositivos lo ven al recargar o al volver a entrar.
4. El proceso de publicación aplica las ediciones al cuadrante base 2026 y regenera:
   - `resumen-mensual-horas.xlsx` (12 meses),
   - los 12 PDF mensuales y el anual,
   - y la app con esos ficheros incrustados.

## Cómo se publican las nóminas

### A mano (siempre funciona)

```bash
python3 .tools/publicar-turnos.py --url https://app.supermalato.workers.dev
```

Para probar contra el servidor local:

```bash
python3 .tools/publicar-turnos.py --url http://127.0.0.1:8099
```

El script lee `/api/turnos`, escribe `datos-publicados-2026.json`, regenera Excel/PDF y la app.
Con `--deploy` ejecuta además `wrangler deploy`; sin él no despliega.

### Automático (opcional, al pulsar Publicar)

Hay un Action de GitHub (`Publicar turnos`) y el Worker puede avisarle con un
`repository_dispatch`. Para activarlo hay que poner:

- En **Cloudflare Workers → app → Settings → Variables and Secrets**:
  - `GITHUB_DISPATCH_TOKEN`: token de GitHub con permiso para lanzar el evento del repositorio
    (`jonbus/Malatogestion`).
  - Opcional: `GITHUB_REPO` si el repositorio cambia.
- En **GitHub → Settings → Secrets and variables → Actions**:
  - `CLOUDFLARE_API_TOKEN`
  - `CLOUDFLARE_ACCOUNT_ID`

Sin esos secretos, la publicación guarda el estado y el calendario se actualiza; para las
nóminas hay que lanzar el script de arriba. El Action también se puede lanzar a mano desde
Actions → **Publicar turnos** → **Run workflow**.

## Comprobaciones

```bash
node docs/nube/prueba-turnos.mjs                 # API: borrador, publicar, historial
python3 docs/turnos/prueba-resumen-mensual.py    # Excel y 12 PDF, cuadre, Jefa fuera
```

- `datos-cuadrante-2026.json` y `datos-publicados-2026.json` no se editan a mano: se regeneran.
- El cuadrante publicado **no incluye a la Jefa en las nóminas**; sus horas siguen en su fila.
- La tabla A y el calendario cubren **2026 y 2027** (105 semanas). Las nóminas regeneradas por
  el publicador son las de **2026**; las de 2027 se generarán cuando se cargue el verano real de
  2027. Al ver una semana de 2027 en la Jefa, la barra de nóminas 2026 se oculta.

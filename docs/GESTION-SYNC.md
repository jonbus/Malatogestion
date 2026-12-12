# Sincronización con la OrangePi

## Copia de trabajo

El código de la app antigua se trabaja en:

```text
app-gestion/
```

No se edita directamente `/opt/malato-gestion` desde dos máquinas.

## Comandos

### Bajar la versión actual de la Orange

```bash
./scripts/gestion-sync.sh bajar
```

Descarga solo código. Nunca descarga `.datos`, `.env`, `.copias` ni backups.

Si hay cambios locales sin publicar, se niega a bajarlos para no pisarlos.

### Ver estado

```bash
./scripts/gestion-sync.sh estado
```

Muestra:

- Cambios locales pendientes.
- Si la Orange cambió desde la última bajada.
- Fecha de la última bajada.

### Publicar manualmente

```bash
./scripts/gestion-sync.sh publicar
```

Antes de publicar:

1. Comprueba que la Orange no cambió desde la última bajada.
2. Si cambió, aborta y no pisa nada.
3. Guarda una copia del código actual en `/opt/malato-gestion-backups`.
4. Sube el código.
5. Reinicia el servicio solo si cambió `servidor-local.mjs`.
6. Comprueba que responde HTTP 200.

Simulación sin subir nada:

```bash
./scripts/gestion-sync.sh publicar --dry-run
```

### Publicación automática al guardar

```bash
./scripts/gestion-sync.sh vigilar
```

Vigila `app-gestion/` cada 2 segundos. Cuando detecta un cambio:

- Espera 2 segundos para no publicar un fichero a medio guardar.
- Publica automáticamente.
- Si la Orange cambió por otra vía, se detiene para no pisar cambios.

## Flujo recomendado

```bash
./scripts/gestion-sync.sh bajar
# editar en app-gestion/
./scripts/gestion-sync.sh publicar
```

O, para trabajar con publicación automática:

```bash
./scripts/gestion-sync.sh bajar
./scripts/gestion-sync.sh vigilar
# editar en app-gestion/
```

## Qué no se toca nunca

- `.datos/`
- `.copias/`
- `.env`
- `.pin`
- backups
- base de datos

## Copias de seguridad

Cada publicación crea:

```text
/opt/malato-gestion-backups/code-AAAAMMDD-HHMMSS.tgz
```

## Límite importante

Esto evita pisar cambios si se comprueba el estado antes de publicar, pero no sustituye a Git. Si dos personas editan a la vez, la segunda debe bajar y mezclar antes de publicar.

## Versión base en Git

La carpeta `app-gestion/` está versionada en el repositorio. Es la base oficial de la app antigua.

Cualquier otro PC debe:

```bash
git clone git@github.com:jonbus/Malatogestion.git
cd Malatogestion
git pull --rebase
```

Después edita en `app-gestion/`, no en la Orange.

Para publicar:

```bash
git add app-gestion
git commit -m "descripción del cambio"
git push
./scripts/gestion-sync.sh publicar
```

Si el otro PC publica primero, este PC debe hacer:

```bash
git pull --rebase
./scripts/gestion-sync.sh bajar
```

La comprobación de la Orange impide que una copia antigua pise cambios ya publicados.

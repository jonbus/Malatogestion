# Sincronización con la OrangePi

## Copia de trabajo

El código de la app antigua se trabaja en:

```text
gestion-local/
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

Vigila `gestion-local/` cada 2 segundos. Cuando detecta un cambio:

- Espera 2 segundos para no publicar un fichero a medio guardar.
- Publica automáticamente.
- Si la Orange cambió por otra vía, se detiene para no pisar cambios.

## Flujo recomendado

```bash
./scripts/gestion-sync.sh bajar
# editar en gestion-local/
./scripts/gestion-sync.sh publicar
```

O, para trabajar con publicación automática:

```bash
./scripts/gestion-sync.sh bajar
./scripts/gestion-sync.sh vigilar
# editar en gestion-local/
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

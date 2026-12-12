#!/usr/bin/env bash
# Sincronización segura del código de MalatoGestión con la OrangePi.
# Uso:
#   scripts/gestion-sync.sh bajar
#   scripts/gestion-sync.sh estado
#   scripts/gestion-sync.sh publicar [--dry-run]
#   scripts/gestion-sync.sh vigilar
set -euo pipefail

BASE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCAL="${MALATO_LOCAL:-$BASE/gestion-local}"
STATE="${MALATO_STATE:-$BASE/.gestion-sync}"
PI="${MALATO_PI:-jonserver@100.120.34.2}"
KEY="${MALATO_KEY:-$HOME/.ssh/id_ed25519_pi}"
REMOTE="${MALATO_REMOTE:-/opt/malato-gestion}"
STAGE="/home/jonserver/malato-gestion-stage"
BACKUPS="/opt/malato-gestion-backups"
SSH_OPTS=(-o BatchMode=yes -o StrictHostKeyChecking=accept-new -i "$KEY")
RSYNC_SSH="ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new -i $KEY"
EXCLUDES=(--exclude='.datos/' --exclude='.copias/' --exclude='node_modules/'
  --exclude='*.bak*' --exclude='*.log' --exclude='.pin' --exclude='.workers-*'
  --exclude='.env' --exclude='.gestion-sync/')

mkdir -p "$STATE"
if [ "${1:-}" = "vigilar" ]; then
  exec 8>"$STATE/watch.lock"
  flock -n 8 || { echo "Ya hay un vigilante en marcha."; exit 1; }
else
  exec 9>"$STATE/lock"
  flock -n 9 || { echo "Ya hay otra sincronización en marcha."; exit 1; }
fi

ssh_pi(){ ssh "${SSH_OPTS[@]}" "$PI" "$@"; }

manifest_local(){
  ( cd "$LOCAL" && find . -type f \
      ! -path './.datos/*' ! -path './.copias/*' ! -path './node_modules/*' \
      ! -name '*.bak*' ! -name '*.log' ! -name '.pin' ! -name '.workers-*' ! -name '.env' \
      -print0 | sort -z | xargs -0 sha256sum )
}
manifest_remote(){
  ssh_pi "cd '$REMOTE' && find . -type f \
      ! -path './.datos/*' ! -path './.copias/*' ! -path './node_modules/*' \
      ! -name '*.bak*' ! -name '*.log' ! -name '.pin' ! -name '.workers-*' ! -name '.env' \
      -print0 | sort -z | xargs -0 sha256sum"
}
download(){
  mkdir -p "$LOCAL"
  rsync -az --delete -e "$RSYNC_SSH" "${EXCLUDES[@]}" "$PI:$REMOTE/" "$LOCAL/"
}
local_diff_count(){
  diff -u "$STATE/baseline.sha256" "$STATE/local.sha256" 2>/dev/null | grep -c '^[+-][^+-]' || true
}
server_changed(){
  diff -u "$STATE/baseline.sha256" "$STATE/local.sha256" 2>/dev/null | grep -q 'servidor-local.mjs'
}

cmd_bajar(){
  mkdir -p "$LOCAL"
  if [ -f "$STATE/baseline.sha256" ] && [ -d "$LOCAL" ]; then
    manifest_local > "$STATE/local.sha256"
    if ! cmp -s "$STATE/baseline.sha256" "$STATE/local.sha256"; then
      echo "Hay cambios locales sin publicar."
      echo "Publica primero con: $0 publicar"
      echo "O guarda una copia y usa MALATO_FORCE=1 $0 bajar"
      if [ "${MALATO_FORCE:-0}" != "1" ]; then exit 2; fi
    fi
  fi
  echo "Bajando código desde $PI:$REMOTE …"
  download
  manifest_local > "$STATE/baseline.sha256"
  date '+%Y-%m-%d %H:%M:%S' > "$STATE/ultima-bajada.txt"
  echo "Código bajado en: $LOCAL"
  echo "Archivos: $(wc -l < "$STATE/baseline.sha256")"
}

cmd_estado(){
  [ -d "$LOCAL" ] || { echo "No hay copia local. Ejecuta: $0 bajar"; return 1; }
  manifest_local > "$STATE/local.sha256"
  local n=0
  if [ -f "$STATE/baseline.sha256" ]; then n=$(local_diff_count); fi
  echo "Copia local: $LOCAL"
  echo "Cambios locales desde la última bajada/publicación: $n líneas de diferencia"
  if [ -f "$STATE/ultima-bajada.txt" ]; then echo "Última bajada: $(cat "$STATE/ultima-bajada.txt")"; fi
  manifest_remote > "$STATE/remote.sha256"
  if [ -f "$STATE/baseline.sha256" ] && ! cmp -s "$STATE/baseline.sha256" "$STATE/remote.sha256"; then
    echo "AVISO: la Orange cambió desde la última bajada. Hay que volver a bajar antes de publicar."
  else
    echo "Orange: sin cambios respecto a la última bajada."
  fi
}

cmd_publicar(){
  [ -d "$LOCAL" ] || { echo "No hay copia local. Ejecuta: $0 bajar"; return 1; }
  [ -f "$STATE/baseline.sha256" ] || { echo "Falta la referencia. Ejecuta: $0 bajar"; return 1; }
  manifest_local > "$STATE/local.sha256"
  if cmp -s "$STATE/baseline.sha256" "$STATE/local.sha256"; then
    echo "No hay cambios locales que publicar."
    return 0
  fi
  echo "Comprobando que la Orange no haya cambiado desde la última bajada…"
  manifest_remote > "$STATE/remote.sha256"
  if ! cmp -s "$STATE/baseline.sha256" "$STATE/remote.sha256"; then
    echo "ERROR: la Orange cambió por otra vía. No se publica nada para no pisar cambios."
    echo "Vuelve a bajar y mezcla los cambios: $0 bajar"
    diff -u "$STATE/baseline.sha256" "$STATE/remote.sha256" | head -30 || true
    return 3
  fi
  echo "Cambios locales detectados: $(local_diff_count) líneas"
  if [ "${1:-}" = "--dry-run" ]; then
    diff -u "$STATE/baseline.sha256" "$STATE/local.sha256" | grep '^[+-][^+-]' | head -40 || true
    echo "Simulación: no se ha subido nada."
    return 0
  fi
  local restart=0
  server_changed && restart=1
  TS=$(date '+%Y%m%d-%H%M%S')
  echo "Preparando copia en la Orange…"
  ssh_pi "rm -rf '$STAGE' && mkdir -p '$STAGE'"
  rsync -az --delete -e "$RSYNC_SSH" "${EXCLUDES[@]}" "$LOCAL/" "$PI:$STAGE/"
  echo "Guardando copia de seguridad del código actual…"
  ssh_pi "sudo mkdir -p '$BACKUPS'; sudo tar -czf '$BACKUPS/code-$TS.tgz' -C '$REMOTE' --exclude='.datos' --exclude='.copias' --exclude='*.bak*' --exclude='node_modules' ."
  echo "Publicando…"
  ssh_pi "sudo rsync -a --delete --delay-updates --chown=root:root --exclude='.datos' --exclude='.copias' --exclude='node_modules' --exclude='*.bak*' --exclude='*.log' --exclude='.pin' --exclude='.workers-*' --exclude='.env' '$STAGE/' '$REMOTE/'"
  if [ "$restart" = "1" ]; then
    echo "Reiniciando servicio (cambió servidor-local.mjs)…"
    ssh_pi "sudo systemctl restart malato-gestion.service && sleep 1"
  else
    echo "Solo cambios estáticos: no hace falta reiniciar."
  fi
  HTTP=$(ssh_pi "curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:3001/" || true)
  echo "Comprobación HTTP: $HTTP"
  if [ "$HTTP" != "200" ]; then
    echo "ERROR: la app no responde. Copia de seguridad: $BACKUPS/code-$TS.tgz"
    return 4
  fi
  manifest_local > "$STATE/baseline.sha256"
  date '+%Y-%m-%d %H:%M:%S' > "$STATE/ultima-publicacion.txt"
  echo "Publicado correctamente. Copia: $BACKUPS/code-$TS.tgz"
}

cmd_vigilar(){
  [ -f "$STATE/baseline.sha256" ] || { echo "Primero ejecuta: $0 bajar"; return 1; }
  echo "Vigilando $LOCAL. Cada cambio se publicará automáticamente."
  echo "Pulsa Ctrl+C para parar."
  local last
  last=$(manifest_local)
  while true; do
    sleep 2
    local now
    now=$(manifest_local)
    if [ "$now" != "$last" ]; then
      sleep 2
      echo "Cambio detectado $(date '+%H:%M:%S')"
      if ! "$0" publicar --auto; then
        echo "Publicación detenida. Revisa el error y vuelve a bajar."
        exit 1
      fi
      last=$(manifest_local)
    fi
  done
}

case "${1:-}" in
  bajar) cmd_bajar ;;
  estado) cmd_estado ;;
  publicar) shift; cmd_publicar "${1:-}" ;;
  vigilar) cmd_vigilar ;;
  *) echo "Uso: $0 {bajar|estado|publicar [--dry-run]|vigilar}"; exit 1 ;;
esac

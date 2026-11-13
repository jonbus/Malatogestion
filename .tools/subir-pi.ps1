# Sube las notas del calendario a la Pi, que es la que esta en uso.
#
#   pwsh -File .tools/subir-pi.ps1
#
# · Pide la contrasena de la clave SSH (una vez para el primer scp y otra para ssh).
# · Antes de tocar nada guarda copia de los dos ficheros que cambia, en
#   /opt/malato-gestion/.copias/<fecha-hora>/.
# · Si la app no responde con las notas, vuelve atras sola y lo dice.
# · NO toca los datos: .datos/estado.json se queda como esta (las notas del
#   formato viejo se pasan a lista al leerlas, y no se pierde ninguna).
#
# Lo que sube son dos ficheros y nada mas:
#   docs/nube/netlify/functions/nucleo.js   -> netlify/functions/nucleo.js
#   docs/nube/public/index.html             -> public/index.html

[CmdletBinding()]
param(
  [string]$Pi      = 'jonserver@100.120.34.2',
  [string]$Destino = '/opt/malato-gestion',
  [string]$Clave   = (Join-Path $env:USERPROFILE '.ssh\malato_ed25519')
)

$ErrorActionPreference = 'Stop'

$raiz   = Split-Path -Parent $PSScriptRoot
$nucleo = Join-Path $raiz 'docs\nube\netlify\functions\nucleo.js'
$pagina = Join-Path $raiz 'docs\nube\public\index.html'

foreach ($f in @($nucleo, $pagina)) {
  if (-not (Test-Path -LiteralPath $f)) { throw "falta $f" }
}
if (-not (Test-Path -LiteralPath $Clave)) { throw "falta la clave $Clave" }

Write-Host ""
Write-Host "  subiendo a $Pi ($Destino)" -ForegroundColor Cyan
Write-Host ""

# ---------------------------------------------------------------- 1 · copiar
& scp -i $Clave $nucleo "${Pi}:/tmp/nucleo-notas.js"
if ($LASTEXITCODE -ne 0) { throw 'no se pudo copiar el nucleo; no se ha tocado nada' }

& scp -i $Clave $pagina "${Pi}:/tmp/index-notas.html"
if ($LASTEXITCODE -ne 0) { throw 'no se pudo copiar la pagina; no se ha tocado nada' }

# ------------------------------------- 2 · instalar y probar, en la propia Pi
$remoto = @'
set -eu
D=__DESTINO__
TS=$(date +%Y%m%d-%H%M%S)
B="$D/.copias/$TS"

echo "  copia de seguridad en $B"
mkdir -p "$B"
cp -a "$D/netlify/functions/nucleo.js" "$B/nucleo.js"
cp -a "$D/public/index.html" "$B/index.html"

if [ ! -w "$D/netlify/functions/nucleo.js" ] || [ ! -w "$D/public/index.html" ]; then
  echo "  !! no puedo escribir en $D (mira los permisos, o lanzalo con sudo)"
  exit 4
fi

volver() {
  set +eu
  echo ""
  echo "  !! algo ha fallado: se vuelve a lo de antes"
  cp -a "$B/nucleo.js" "$D/netlify/functions/nucleo.js"
  cp -a "$B/index.html" "$D/public/index.html"
  sudo systemctl restart malato-gestion || true
  echo "  !! restaurado. La copia sigue en $B"
  exit 1
}
trap volver ERR

echo "  comprobando lo que llega"
grep -q "nota-hecha" /tmp/nucleo-notas.js
grep -q "function bloqueNotas" /tmp/index-notas.html
grep -q "v-2026-10-27-101" /tmp/index-notas.html

echo "  instalando"
install -m 644 /tmp/nucleo-notas.js "$D/netlify/functions/nucleo.js"
install -m 644 /tmp/index-notas.html "$D/public/index.html"

echo "  reiniciando malato-gestion"
sudo systemctl restart malato-gestion

for i in $(seq 1 15); do
  sleep 1
  if curl -fsS http://127.0.0.1:3001/api/estado -o /tmp/estado-notas.json 2>/dev/null; then break; fi
done

echo "  probando lo que sirve la Pi"
grep -q '"notas"' /tmp/estado-notas.json
grep -q '"Puerta entrada"' /tmp/estado-notas.json
curl -fsS http://127.0.0.1:3001/ -o /tmp/pagina-notas.html
grep -q "function bloqueNotas" /tmp/pagina-notas.html
grep -q "v-2026-10-27-101" /tmp/pagina-notas.html

echo ""
echo "  OK: las notas estan arriba"
echo "  copia de lo de antes: $B"
systemctl is-active malato-gestion
'@

$remoto = $remoto.Replace('__DESTINO__', $Destino)

& ssh -t -i $Clave $Pi $remoto
if ($LASTEXITCODE -ne 0) { throw "la Pi devolvio $LASTEXITCODE" }

# ------------------------------------------------- 3 · comprobar desde aqui
Write-Host ""
Write-Host "  comprobando desde este ordenador, por la tailnet" -ForegroundColor Cyan

$anfitrion = ($Pi -split '@')[-1]
$base = "http://${anfitrion}:3001"
$estado = Invoke-RestMethod "$base/api/estado" -TimeoutSec 20
if ($null -eq $estado.notas) { throw 'la API publica no devuelve notas' }

$html = (Invoke-WebRequest "$base/" -UseBasicParsing -TimeoutSec 20).Content
if ($html -notmatch 'function bloqueNotas') { throw 'la pagina publica no trae las notas' }

Write-Host ""
Write-Host "  TODO BIEN: $($estado.notas.Count) nota(s) en la Pi, y la pantalla con el bloque «Notas»." -ForegroundColor Green
if ($html -match 'v-\d{4}-\d{2}-\d{2}-\d+') {
  Write-Host "  version de la pantalla: $($Matches[0])" -ForegroundColor Green
}
Write-Host ""

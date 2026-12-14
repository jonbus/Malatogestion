# Sube la aplicacion a la Pi, que es la que esta en uso.
#
#   $env:MALATO_PW = 'la contrasena de jonserver'
#   pwsh -File .tools/subir-pi.ps1
#
# · Copia nucleo.js e index.html a /tmp de la Pi y comprueba que llegan igual
#   (sha256), antes de instalar nada.
# · Guarda copia del codigo que habia en .copias/<fecha-hora>/.
# · Guarda copia del estado en .datos/estado-antes-<fecha-hora>.json.
# · Reinicia malato-gestion y comprueba los numeros (tahona, zuaza, marcas,
#   notas) y la pagina servida.
# · Si algo baja o falla, vuelve atras solo con el codigo.
#
# La contrasena NO esta en este fichero: se pasa por variable de entorno.

[CmdletBinding()]
param(
  [string]$Pi      = 'jonserver@100.120.34.2',
  [string]$HostKey = 'SHA256:Bu6CDPALdsd8HPlnpWoC699LzujpU7eX446cJ/ce0Ao',
  [string]$Destino = '/opt/malato-gestion',
  [string]$Pw      = $env:MALATO_PW
)

$ErrorActionPreference = 'Stop'

if (-not $Pw) { throw "falta la contrasena: `$env:MALATO_PW = '...'" }

$pscp  = 'C:\Program Files\PuTTY\pscp.exe'
$plink = 'C:\Program Files\PuTTY\plink.exe'
foreach ($exe in @($pscp, $plink)) {
  if (-not (Test-Path -LiteralPath $exe)) { throw "falta $exe (instala PuTTY)" }
}

$raiz   = Split-Path -Parent $PSScriptRoot
$nucleo = Join-Path $raiz 'docs\nube\netlify\functions\nucleo.js'
$pagina = Join-Path $raiz 'docs\nube\public\index.html'
foreach ($f in @($nucleo, $pagina)) {
  if (-not (Test-Path -LiteralPath $f)) { throw "falta $f" }
}

Write-Host "`n  subiendo a $Pi ($Destino)`n" -ForegroundColor Cyan

# ------------------------------------------------ 1 · copiar a /tmp y comprobar
& $pscp -batch -hostkey $HostKey -pw $Pw $nucleo "${Pi}:/tmp/nucleo-nuevo.js"
if ($LASTEXITCODE -ne 0) { throw 'no se pudo copiar el nucleo' }
& $pscp -batch -hostkey $HostKey -pw $Pw $pagina "${Pi}:/tmp/index-nuevo.html"
if ($LASTEXITCODE -ne 0) { throw 'no se pudo copiar la pagina' }
# los tres paneles de extras/ tambien van (D-413)
$extrasDir = Join-Path $raiz 'docs\nube\extras'
foreach ($ex in @('actividades.js', 'catalogo-panes.js', 'jefa-asador.js')) {
  $fex = Join-Path $extrasDir $ex
  if (Test-Path -LiteralPath $fex) {
    & $pscp -batch -hostkey $HostKey -pw $Pw $fex "${Pi}:/tmp/extra-$ex"
    if ($LASTEXITCODE -ne 0) { throw "no se pudo copiar el extra $ex" }
  }
}

$hNucleo = (Get-FileHash -LiteralPath $nucleo -Algorithm SHA256).Hash.ToLower()
$hPagina = (Get-FileHash -LiteralPath $pagina -Algorithm SHA256).Hash.ToLower()

$enLaPi = & $plink -batch -hostkey $HostKey -pw $Pw $Pi `
  "sha256sum /tmp/nucleo-nuevo.js /tmp/index-nuevo.html"
if ($LASTEXITCODE -ne 0) { throw 'no se pudieron leer las huellas en la Pi' }
$lineas = @($enLaPi | Where-Object { $_ -match '\s' })
if ($lineas[0] -notmatch $hNucleo) { throw 'el nucleo no llego igual a la Pi' }
if ($lineas[1] -notmatch $hPagina) { throw 'la pagina no llego igual a la Pi' }
Write-Host '  llegan igual (sha256)' -ForegroundColor DarkGray

# ------------------------------------- 2 · instalar y probar, en la propia Pi
$guion = @'
set -eu
D=__DESTINO__
TS=$(date +%Y%m%d-%H%M%S)
B="$D/.copias/$TS"

echo "  copia del codigo de antes: $B"
mkdir -p "$B"
cp -a "$D/netlify/functions/nucleo.js" "$B/nucleo.js"
cp -a "$D/public/index.html" "$B/index.html"
cp -a "$D/extras/actividades.js" "$B/actividades.js" 2>/dev/null || true
cp -a "$D/.datos/estado.json" "$D/.datos/estado-antes-$TS.json"
# las contraseñas de los trabajadores también se guardan (D-365)
cp -a "$D/.datos/claves.json" "$D/.datos/claves-antes-$TS.json" 2>/dev/null || true

volver() {
  set +eu
  echo ""
  echo "  !! FALLO: se vuelve al codigo de antes"
  cp -a "$B/nucleo.js" "$D/netlify/functions/nucleo.js"
  cp -a "$B/index.html" "$D/public/index.html"
  printf '%s\n' "$1" | sudo -S -p '' systemctl restart malato-gestion || true
  printf '%s\n' "$1" | sudo -S -p '' systemctl start malato-workers-gateway || true
  echo "  !! el estado NO se ha tocado; la copia sigue en $B"
  exit 1
}
# El portero de /workers tiene Requires=malato-gestion: si se para la app se
# para con ella y NO vuelve sola. Por eso se arranca siempre detrás.
sudo_arrancar() {
  printf '%s\n' "$1" | sudo -S -p '' systemctl restart malato-gestion
  printf '%s\n' "$1" | sudo -S -p '' systemctl start malato-workers-gateway
}

echo "  comprobando lo que llega"
grep -q "nota-hecha" /tmp/nucleo-nuevo.js
grep -q "function bloqueNotas" /tmp/index-nuevo.html
grep -q "puerta-clave" /tmp/index-nuevo.html
grep -q "aviso-nube" /tmp/index-nuevo.html

echo "  numeros de ANTES"
curl -fsS http://127.0.0.1:3001/api/estado -o /tmp/antes.json
python3 - <<'PY'
import json
d = json.load(open('/tmp/antes.json'))
open('/tmp/antes.txt', 'w').write('%d %d %d' % (
    len(d.get('tahona') or {}), len(d.get('zuaza') or {}), len(d.get('marcas') or {})))
print('  tahona %d · zuaza %d · marcas %d' % tuple(
    int(x) for x in open('/tmp/antes.txt').read().split()))
PY

echo "  instalando"
printf '%s\n' "$1" | sudo -S -p '' install -m 644 /tmp/nucleo-nuevo.js "$D/netlify/functions/nucleo.js"
printf '%s\n' "$1" | sudo -S -p '' install -m 644 /tmp/index-nuevo.html "$D/public/index.html"
for ex in actividades.js catalogo-panes.js jefa-asador.js; do if [ -f "/tmp/extra-$ex" ]; then printf '%s\n' "$1" | sudo -S -p '' install -m 644 "/tmp/extra-$ex" "$D/extras/$ex"; fi; done

echo "  reiniciando malato-gestion"
sudo_arrancar "$1" || volver "$1"

for i in $(seq 1 20); do
  sleep 1
  curl -fsS http://127.0.0.1:3001/api/estado -o /tmp/despues.json 2>/dev/null && break || true
done

echo "  numeros de DESPUES"
if ! python3 - <<'PY'
import json
antes = [int(x) for x in open('/tmp/antes.txt').read().split()]
d = json.load(open('/tmp/despues.json'))
ahora = [len(d.get('tahona') or {}), len(d.get('zuaza') or {}), len(d.get('marcas') or {})]
print('  tahona %d · zuaza %d · marcas %d' % tuple(ahora))
fallos = []
if ahora[0] < antes[0]: fallos.append('tahona')
if ahora[1] < antes[1]: fallos.append('zuaza')
if ahora[2] < antes[2] - 5: fallos.append('marcas')
notas = d.get('notas')
if not isinstance(notas, list): fallos.append('notas no es lista')
if fallos:
    print('  !! ha bajado: ' + ', '.join(fallos))
    raise SystemExit(1)
print('  no ha bajado nada')
PY
then
  volver "$1"
fi

echo "  comprobando la pagina que sirve"
curl -fsS http://127.0.0.1:3001/ -o /tmp/pagina-nueva.html
grep -q "function bloqueNotas" /tmp/pagina-nueva.html || volver "$1"
grep -q "puerta-clave" /tmp/pagina-nueva.html || volver "$1"
grep -q "aviso-nube" /tmp/pagina-nueva.html || volver "$1"

echo ""
echo "  OK: la Pi sirve la aplicacion nueva"
echo "  app: $(systemctl is-active malato-gestion)  ·  portero: $(systemctl is-active malato-workers-gateway)"
echo "  copia del codigo de antes: $B"
'@

$guion = $guion.Replace('__DESTINO__', $Destino)

$tmpLocal = Join-Path $env:TEMP ("desplegar-pi-" + [guid]::NewGuid().ToString('N') + ".sh")
[System.IO.File]::WriteAllText($tmpLocal, ($guion -replace "`r`n", "`n"), (New-Object System.Text.UTF8Encoding($false)))

try {
  $lejos = "/tmp/desplegar-pi.sh"
  & $pscp -batch -hostkey $HostKey -pw $Pw $tmpLocal "${Pi}:${lejos}"
  if ($LASTEXITCODE -ne 0) { throw 'no se pudo copiar el guion' }

  & $plink -batch -hostkey $HostKey -pw $Pw $Pi "bash $lejos '$Pw'"
  if ($LASTEXITCODE -ne 0) { throw "el despliegue devolvio $LASTEXITCODE" }
} finally {
  Remove-Item -LiteralPath $tmpLocal -Force -ErrorAction SilentlyContinue
  & $plink -batch -hostkey $HostKey -pw $Pw $Pi `
    "rm -f /tmp/desplegar-pi.sh /tmp/nucleo-nuevo.js /tmp/index-nuevo.html /tmp/antes.json /tmp/antes.txt /tmp/despues.json /tmp/pagina-nueva.html; sudo -k" 2>$null
}

# ------------------------------------------------- 3 · comprobar desde aqui
Write-Host ""
Write-Host "  comprobando desde este ordenador" -ForegroundColor Cyan

$anfitrion = ($Pi -split '@')[-1]
$base = "http://${anfitrion}:3001"
$estado = Invoke-RestMethod "$base/api/estado" -TimeoutSec 20
if ($null -eq $estado.notas) { throw 'la API no devuelve notas' }
$html = (Invoke-WebRequest "$base/" -UseBasicParsing -TimeoutSec 20).Content
if ($html -notmatch 'function bloqueNotas') { throw 'la pagina no trae las notas' }

Write-Host ""
Write-Host "  TODO BIEN: la Pi sirve las notas. $($estado.notas.Count) nota(s)." -ForegroundColor Green
if ($html -match 'v-\d{4}-\d{2}-\d{2}-\d+') { Write-Host "  version: $($Matches[0])" -ForegroundColor Green }
Write-Host ""

# ------------------------------------- 4 · guardar y subir a GitHub (D-389)
# Lo que se despliega queda apuntado en GitHub: si fallara, solo avisa.
Write-Host ""
Write-Host "  guardando en GitHub" -ForegroundColor Cyan
$sinc = Join-Path $PSScriptRoot 'sincronizar-github.ps1'
if (Test-Path $sinc) {
  & pwsh -NoProfile -File $sinc
  if ($LASTEXITCODE -ne 0) {
    Write-Host "  OJO: no se pudo subir a GitHub (el despliegue si esta hecho)" -ForegroundColor Yellow
  }
}

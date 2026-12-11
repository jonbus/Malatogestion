<#
  SINCRONIZAR CON GITHUB  ·  Tienda Malato
  ---------------------------------------------------------------
  Hace todo de una vez, sin preguntar:
    1. Apunta y guarda lo que haya cambiado (si hay algo).
    2. Trae lo que haya nuevo en GitHub y lo junta.
    3. Sube lo que falte.
  Si al juntar hubiera un choque de verdad (mismo trozo del mismo
  fichero cambiado en los dos sitios), NO deja nada a medias:
  deshace la mezcla y avisa, para hacerlo a mano.

  Uso:  pwsh -NoProfile -File .tools\sincronizar-github.ps1
#>

$ErrorActionPreference = 'Stop'
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

$env:GIT_TERMINAL_PROMPT = '0'
$env:GCM_INTERACTIVE = 'never'

function Aviso($texto, $color) { Write-Host "  $texto" -ForegroundColor $color }

# ¿estamos en un repositorio de git?
if (-not (Test-Path (Join-Path $raiz '.git'))) {
  Aviso 'esto no es un repositorio de git' 'Red'
  exit 1
}

try {
  # ---------------------------------------------------------------- 1 · guardar
  $cambios = git status --porcelain
  if ($cambios) {
    $cuantos = ($cambios | Measure-Object).Count
    Aviso "guardando $cuantos cambio(s)…" 'Cyan'
    git add -A
    if ($LASTEXITCODE -ne 0) { throw 'no se pudo preparar el guardado' }
    $fecha = Get-Date -Format 'yyyy-MM-dd HH:mm'
    git commit -m "Trabajo del $fecha" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'no se pudo guardar' }
  } else {
    Aviso 'no hay nada nuevo que guardar' 'DarkGray'
  }

  # ------------------------------------------------------------------ 2 · traer
  Aviso 'mirando si hay algo nuevo en GitHub…' 'Cyan'
  git fetch origin 2>&1 | Out-Null
  if ($LASTEXITCODE -ne 0) { throw 'no se pudo conectar con GitHub' }

  $detras = [int](git rev-list --count 'HEAD..origin/main')
  if ($detras -gt 0) {
    Aviso "en GitHub hay $detras commit(s) nuevo(s): se juntan…" 'Cyan'
    git merge --no-ff origin/main -m "Unir lo de GitHub con lo de este ordenador" 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) {
      git merge --abort 2>$null | Out-Null
      throw "hay un choque en un fichero: se ha deshecho la mezcla, hay que hacerlo a mano"
    }
  } else {
    Aviso 'en GitHub no hay nada nuevo' 'DarkGray'
  }

  # ------------------------------------------------------------------- 3 · subir
  $delante = [int](git rev-list --count 'origin/main..HEAD')
  if ($delante -gt 0) {
    Aviso "subiendo $delante commit(s)…" 'Cyan'
    git push origin main 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'no se pudo subir (¿credenciales de GitHub?)' }
    Aviso 'subido' 'Green'
  } else {
    Aviso 'no hay nada que subir' 'DarkGray'
  }

  # -------------------------------------------------------------- resumen
  $ultimo = git log -1 --pretty='%h · %s'
  $pendientes = git status --porcelain
  Write-Host ''
  Aviso 'TODO AL DÍA' 'Green'
  Aviso "último commit: $ultimo" 'Gray'
  if ($pendientes) { Aviso 'ojo: quedan cambios sin guardar' 'Yellow' }
  exit 0

} catch {
  Write-Host ''
  Aviso ('NO SE PUDO: ' + $_.Exception.Message) 'Red'
  exit 1
}

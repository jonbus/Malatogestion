@echo off
rem  SINCRONIZAR CON GITHUB  ·  Tienda Malato
rem  Guarda lo que hayas cambiado, trae lo de GitHub y sube lo que falte.
rem  Doble clic en este fichero y listo.

cd /d "%~dp0"
pwsh -NoProfile -File ".tools\sincronizar-github.ps1"
echo.
pause

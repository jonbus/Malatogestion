set -eu
D=/opt/malato-gestion
TS=$(date +%Y%m%d-%H%M%S)
B="$D/.copias/$TS"

echo "  copia del codigo de antes: $B"
mkdir -p "$B"
cp -a "$D/netlify/functions/nucleo.js" "$B/nucleo.js"
cp -a "$D/public/index.html" "$B/index.html"
cp -a "$D/.datos/estado.json" "$D/.datos/estado-antes-$TS.json"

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
install -m 644 /tmp/nucleo-nuevo.js "$D/netlify/functions/nucleo.js"
install -m 644 /tmp/index-nuevo.html "$D/public/index.html"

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
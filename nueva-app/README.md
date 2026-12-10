# Nueva aplicación Malato

Base independiente para productos, TPV, cobros, etiquetas e informes. **No escribe nunca en GreenVB ni en Oracle.**

## Estado actual

- Importador real de `VARI.ZIP` funcionando.
- Base SQLite: `/opt/malato-nuevo/datos/malato.db`.
- Pasarela de solo lectura: detecta el último `VARI.ZIP`, lo archiva y lo importa sin duplicados.
- Datos importados del backup del 6/12/2026:
  - 23.899 artículos.
  - 30.244 EANs.
  - 1.512 familias.
  - 693 proveedores.
  - 11 tipos de IVA.
  - 7 secciones.
  - 475 ofertas.
  - 22.280 relaciones proveedor-artículo.

## Uso

```bash
python3 scripts/importar_vari.py datos/backups/VARI-20261206.zip --db datos/malato.db
python3 scripts/sincronizar_vari.py --root /opt/malato-nuevo
```

## Origen

La pasarela lee de `//192.168.1.49/Greenvb/backup/Variaciones` mediante SMB, solo lectura. El backup actual es semanal; los datos maestros tendrán ese retardo hasta que exista otra vía.

## Pendiente

- Programar la pasarela con systemd.
- Leer `.FAC` y `.AUT` para el histórico de ventas.
- Diseñar la API y la portada nueva.
- Probar en paralelo sin tocar el sistema actual.

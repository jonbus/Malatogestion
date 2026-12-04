# Gastos del asador · facturas

Aquí se guardan los **datos de facturación** de los suministros del asador, para poder
calcular gastos más adelante. **Nunca se guardan datos personales**: ni nombre, ni DNI,
ni cuenta bancaria, ni dirección, ni CUPS, ni número de contador, ni referencia de
contrato. Solo lo que hace falta para el gasto: periodos, lecturas, consumos e importes.

## `facturas.json`

Una lista; cada factura es un objeto:

| campo | qué es |
|---|---|
| `id` | identificador corto, `año-mes-día` del fin del periodo |
| `clase` | `gas`, `luz`, `agua`… |
| `proveedor` | la comercializadora (dato de la empresa, no del cliente) |
| `factura` | número de factura |
| `fechaFactura` / `fechaCargo` | fechas de la factura y del cargo |
| `periodo` | `{ desde, hasta, dias }` del consumo |
| `lecturas` | `{ anterior: {fecha, valor, unidad}, actual: {...} }` |
| `consumo` | `{ m3, kwh, factor }` |
| `peaje` | peaje de acceso |
| `importes` | `{ terminoFijo, energia, peajeAcceso, impuestoHidrocarburos, alquilerEquipo, cuotaGts, tasaCnmc, gestion, baseImponible, iva, total }` |
| `iva` | `{ tipo, importe }` |
| `tramos` | desglose por tramos de precio (kWh y €/kWh) |
| `medioDiario` | consumo medio diario en € |
| `fichero` | de dónde salió (nombre del PDF), para poder comprobarlo |

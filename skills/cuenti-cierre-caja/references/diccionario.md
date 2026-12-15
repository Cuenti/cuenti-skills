# Diccionario del JSON del cierre de caja

El cierre se guarda como una «foto»: todo lo calcula el navegador al cerrar y se guarda tal cual; al abrir un cierre ya cerrado no se recalcula. Los nombres de campo tienen errores de tipeo reales (`descuedre`, `tota_neto`, `totaPropinaIng`, `id_conciliacio_pago`): úsalos tal cual si hay que leerlos.
Las claves que empiezan por `$$` son ruido de AngularJS (se ignoran). Las fechas pueden venir como texto ISO en UTC o como milisegundos; un valor cercano a 1970 significa «sin fecha».

## Identificación y ventana
| Campo | Significado |
|---|---|
| `id_conciliacio_pago` | N.º del cierre (dentro del JSON guardado puede venir 0; el archivo descargado lo trae aparte) |
| `empresa`, `nombreSucursal`, `id_sucursal`, `pais` | de quién es el cierre; el país define la tolerancia |
| `id_empleado` / `nombre_empleado` | cajero cuya caja se cierra (`0` = todos los cajeros) |
| `id_empleado_auditor` / `nombre_auditor` | quien ejecutó el cierre |
| `id_banco` / `nombre_banco` | filtro por banco (`0` = todos) |
| `fecha_i`, `fecha_f` | pago más antiguo y más reciente incluidos |
| `fecha_minima_venta`, `fecha_maxima_venta` | ventana de ventas usada para ventas, propina, domicilio y créditos |
| `fecha_conciliacion` | momento en que se cerró (hora del navegador del cajero) |
| `tiene_detalles_venta` | `false` si el período superó 15 días: se grabó SIN detalle de ventas (propina, domicilio y crédito en 0 no significan «no hubo») |
| `rangos_venta` | primer y último consecutivo de factura por prefijo |
| `nota` | observación libre del cajero |
| `diferenciaHoras` | horas entre el primer y el último pago incluidos |

## Medios de pago: `medios_pago[]`
| Campo | Significado |
|---|---|
| `id_medio_pago`, `nombre_medio_pago` | 1 Efectivo; los demás varían por empresa (el nombre manda) |
| `valor_sistema` | suma de los pagos de ese medio (incluye la base en efectivo) |
| `valor_sistema_egresos` | salidas de ese medio (solo efectivo) |
| `valor_empleado` | lo que el cajero contó/digitó |
| `total_avances` | recogidas (solo efectivo) |
| `diferencia_ingreso` | contado − (sistema − recogidas) |
| `diferencia_total` | contado − (sistema − recogidas − salidas): la que se muestra para efectivo |
| `descuedre` | `true` si esa diferencia pasa la tolerancia |
Los «Bonos» (id 9) se igualan al sistema, por eso casi nunca tienen diferencia.

## Totales
`total_ingresos_sistemas` (suma de `valor_sistema`), `total_salidas_sistema` (salidas de efectivo), `total_descuadre` (suma neta con signo de las diferencias), `descuadre` (si esa suma pasa la tolerancia), `total_base_caja`, `totalEfectivoSistema` (efectivo − recogidas),
`totalEfectivoEmpleado` (efectivo contado), `total_recogidas`, `totalAbonosCreditos`, `totaPropinaIng`, `totalDomiciliosIng`, `total_impuestos`, `total_deuda` («Total Créditos»), `total_salidas_devolucion` (pagos anulados, informativo),
`totalVentasAgrupadas`, `totalDiferenciaInventarios`.

## Movimientos: `grid`
- `grid.ingresos[]`: pagos recibidos. Campos útiles: `nFactura`, `n_transacion` (consecutivo interno, puede coincidir con el número de otra factura), `tipoDocumento` (1 factura; 9 remisión), `id_medio_pago`, `nombre_medio_pago`, `valor`, `nombre_cliente`, `nombre_banco`, `fecha_registro` (fecha del pago), `fecha_registro_factura`, `nota`, `propina`, `es_abono`, `n_caja` (nulo = anticipo).
  La **base de caja** es el pago cuya nota contiene «#ingreso de caja automatico».
- `grid.egresos[]`: salidas de **efectivo** (gastos, pagos). La nota suele decir para qué.
- `grid.anulaciones_conciliacion[]`: pagos anulados; informativos.
- `lstRecogida[]`: retiros de efectivo del cajón (`valor`, `nota`, fechas, `empleado`, `empleado_registro`).

## Ventas
- `ventasAgrupadas[]`: lo vendido por producto en la ventana (`nombre_producto`, `nombre_categoria`, `nombre_marca`, `cantidad` facturada, `cantidad_real` vendida, `tota_neto`).
- `ventasAgrupadasDetalle[]`: lo mismo por factura y producto (`nFactura`, `id_transacion`, `tipoDocumento`, `fecha_registro`…). Se usa para el puente ventas → ingresos y para el saldo por factura.
- `detalle_ventas_credito[]`: facturas a crédito calculadas por el servidor (`total_deuda`, `total_abono`, `total_credito` = saldo). Puede venir vacío aunque haya facturas con saldo.
- `detalle_ventas_0[]`: facturas de valor 0.

## Inventario y otros
`item_inventario[]` (conteo del cierre: `existencias_actuales`, `existencias_nuevas`, `diferencia` = sistema − contado, `descuadre`), `data_denominaciones` (conteo de billetes y monedas, o `null` si se digitó a mano), `tiketes_pendientes[]` (carnicería), `link` (enlace público del cierre).

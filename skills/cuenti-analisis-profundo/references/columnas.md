# Columnas del Excel de Cuenti (hoja «Detalle»)

La hoja «Léeme» del archivo lista las columnas que realmente trae cada archivo (las vacías se omiten). Significado y cuidados:

| Columna | Significado | Cuidado al analizar |
|---|---|---|
| Fecha | Fecha y hora de la venta | Úsala para tendencias, día de la semana y hora |
| Documento | Número de factura o documento | Una factura tiene varias filas; para contar facturas usa documentos distintos |
| Origen de la venta | De dónde viene la venta: «Plan Separe», «Remisión», otro documento anterior o «Venta directa» | Solo existe en los historiales de documentos. Para «¿cuánto vendo por Plan Separe?» usa las **ventas reales** (facturas, sin remisiones/PreFac) agrupadas por esta columna |
| Flujo del documento | Factura o remisión y de dónde viene: «Factura directa», «Factura desde Plan Separe», «Factura desde Remisión», «Remisión desde Plan Separe»… | Sirve para el paralelo de documentos (remisionados vs facturados, planes separe que se remisionan). Una remisión que luego se factura aparece como remisión y como «Factura desde Remisión»: no las sumes como ventas distintas |
| Tipo de documento anterior / N° documento anterior | Tipo y número del documento del que se generó la venta (`tipo_documento_anterior`, `n_transacion_anterior` en el export normal) | Vacías si la venta no viene de otro documento. Una remisión facturada aparece dos veces (la remisión y la factura): no las sumes |
| Cliente | Nombre del cliente | Solo aparece si el usuario lo incluyó; es dato personal |
| Tipo de cliente / Clase de cliente | Clasificaciones configuradas en el ERP | «General» suele ser la clase por defecto |
| Estado civil / Estrato | Datos del cliente | Solo de clientes registrados |
| Fecha de nacimiento | Fecha de nacimiento del cliente | Sirve para el análisis por generaciones; ignora fechas imposibles |
| País / Departamento / Ciudad | Ubicación del cliente | Pueden venir vacías en ventas a «consumidor final» |
| Producto / Referencia | Nombre y SKU del producto o servicio | Los servicios también aparecen como productos |
| Categoría / Marca / Centro de costo | Clasificaciones del producto | |
| Vendedor / Cajero | Quien vendió y quien registró | Pueden coincidir |
| Medio de pago | Forma de pago de la factura | «Crédito» es una venta a crédito, no un medio de pago real |
| Cantidad / Unidad | Unidades vendidas y su unidad de medida | No sumes cantidades de unidades distintas sin aclararlo |
| T.Neto antes de impuestos | Valor de la línea sin impuestos | Es «la venta». Úsala por defecto |
| T.Costo | Costo de la línea | Solo si el usuario tiene permiso para verlo |
| T.Utilidad | T.Neto antes de impuestos − T.Costo | Pueden salir valores negativos (ventas bajo costo) |
| T.Utilidad % | Margen de la línea | El margen de un grupo se calcula con sumas: utilidad total / venta total, no con el promedio de porcentajes |
| T.Neto | Valor de la línea con impuestos | No lo mezcles con «T.Neto antes de impuestos» |
| Vence / Pagada el / Saldo de la factura | Vencimiento de la factura, día en que quedó en cero y lo que aún debe | Solo en el Excel del cubo; se repiten en cada línea de la factura, no las sumes por línea |

## Hoja «Resumen»

Trae las mismas cifras agrupadas por los niveles que el usuario eligió en pantalla (por ejemplo Departamento › Ciudad). La columna «Tipo» indica si la fila es *Subtotal*, *Detalle* o *Total*; no sumes subtotales con detalle (se duplicaría).

## Export normal del Historial de Ventas (una sola hoja, una fila por documento)

Los scripts renombran las columnas a los nombres de arriba; si analizas el archivo a mano, esta es la equivalencia:

| Columna del archivo | Nombre en la skill | Cuidado |
|---|---|---|
| `fecha_factura` | Fecha | La columna `hora` y `Fecha Generación` se ignoran |
| `nFactura` | Documento | |
| `documento` | Tipo de documento | «Ventas», «Ventas Crédito», «PreFac» (remisión)… |
| `Cliente`, `Clase`, `Tipo` | Cliente, Clase de cliente, Tipo de cliente | «CONSUMIDOR FINAL» no es un cliente |
| `departamento`, `ciudad`, `zona` | Departamento, Ciudad, Zona | Pueden venir escritos distinto («BOGOTA D.C.» / «BOGOTA, D.C.»): se unifican |
| `Sucursal`, `Vendedor`, `Empleado` | Sucursal, Vendedor, Cajero | |
| `nombre_canal`, `nombre_mesa`, `medio_pago`, `estado_pago` | Canal de venta, Mesa, Medio de pago, Estado del pago | «Crédito» es venta a crédito |
| `total_sin_impuestos` | T.Neto antes de impuestos | **Es la venta.** Úsala por defecto |
| `total_neto` | T.Neto | Incluye impuestos |
| `costo_total` | T.Costo | **0 = sin costo registrado** (servicios o costo sin cargar), no margen 100 % |
| `utilidad` (dinero) y `utilidad%` (porcentaje) | T.Utilidad y T.Utilidad % | Ojo: en este archivo `utilidad` es plata y `utilidad%` es el porcentaje |
| `total_impuestos`, `propina`, `domicilio` | Impuestos, Propina, Domicilio | |
| `total_pendiente_pago`, `total_Abono`, `dias_pendiente`, `fecha_vencimiento` | Pendiente por pagar, Abonos, Días pendiente, Fecha de vencimiento | Sirven para la cartera por cobrar |
| `T.Devoluciones` / `total_devoluciones` | Devoluciones | Valor devuelto |
| `nota` | Nota | Texto libre; la skill saca el «concepto» sin fechas ni números |
| `es_nula` | (se usa para excluir anuladas) | Los documentos anulados no entran al análisis |

**Se descartan por privacidad o por no servir:** `identificacion`, `digito_verificacion`, `id_tipo_identificacion_*`, `telefono1`, `telefono2`, `email1`, `direccion`, `Contacto`, `Alias`, `n_transacion`, `n_documento`, `orden_compra`,
`Estampilla + IBUA`, `Impoconsumo + ICUI`, `total_retencion`, `Credito_pendiente` y las columnas totalmente vacías.

## Export normal de Ventas por producto (una sola hoja, una fila por línea de factura)

Se lee como el formato 1. Equivalencias: `# Fact` → Documento, `Fecha Registro` → Fecha, `T. Costo` → T.Costo, `T.Neto Antes de Impuestos` → T.Neto antes de impuestos, `T. Utilidad` → T.Utilidad, `T. Neto` → T.Neto, `Categoria` → Categoría, `Tipo Cliente` / `Clase Cliente` → Tipo / Clase de cliente, `Fecha Nacimiento` → Fecha de nacimiento, `nombre_centro_costo` → Centro de costo, `Tipo Unidad` → Unidad, `medio_pago`, `ciudad`, `departamento`, `pais` → Medio de pago, Ciudad, Departamento, País.

- `T. Utilidad %` del ERP **no es confiable**: sale 0 cuando el costo es 0 y `-Infinity`/vacío cuando la venta es 0. Los scripts lo recalculan como T.Utilidad / venta × 100 (vacío si la venta es 0).
- Una línea con **venta 0 y costo > 0** es un insumo incluido en un servicio o un obsequio, no una venta bajo el costo; el costo del servicio y el de sus insumos pueden estar en líneas distintas de la misma factura.
- Solo se leen las columnas anteriores: `Identificacion Cliente`, `identificacion_mandato`, `Movil`, `direccion`, `Alias`, códigos y columnas de impuestos y paquetes se descartan.

# Herramientas del analista de Cuenti para usar en una skill

Escribe en la skill el **nombre exacto** de la herramienta y los parámetros que necesita. La persona solo ve las herramientas que su administrador le permite; si una no está disponible, la herramienta lo dice.

## Periodos (sirven en casi todas)

`periodo`: `hoy`, `ayer`, `semana_actual`, `semana_anterior`, `ultimos_7_dias`, `ultimos_30_dias`, `ultimos_90_dias`, `mes_actual`, `mes_anterior`, `ultimos_12_meses`, `ano_actual`, `ano_anterior`; o `desde` y `hasta` (AAAA-MM-DD). `sucursal`: el número de la sucursal o `todas`.

## Ventas

| Herramienta | Para qué | Parámetros útiles |
|---|---|---|
| `novedades` | Resumen del día: pedidos de hoy, anomalías nuevas, ventas, cartera vencida | `empresa` |
| `reporte_ventas` | Reportes de ventas | `reporte`: resumen, por_dia, por_semana, por_mes, por_sucursal, top_productos (`por`: venta, margen, unidades), abc, combos, horas, margen_categoria, alertas, devoluciones, medios_pago, impuestos, proyeccion; restaurante: food_cost, menu, merma, turnos, propinas. `alcance`: fiscal o remisiones |
| `tablero` | Tablero interactivo de un periodo | `periodo` |
| `analisis_dinamico` | Cruces libres (tabla dinámica) | `niveles` y `dimensiones` (sucursal, marca, categoria, producto, mes, dia_semana, hora, vendedor, ciudad, medio_pago…), `medida` (venta, unidades, costo, utilidad, documentos), `vista` (tabla, pareto, graficos, calor) |
| `exportar` | Excel para analizar | `tipo`: ventas o clientes (anónimos) |
| `informe_profundo` | Análisis completo en Excel y HTML | `periodo` |

## Inventario y pedidos

| Herramienta | Para qué | Parámetros útiles |
|---|---|---|
| `inventario` | Existencias por producto y sucursal | `buscar`, `sucursal`, `sin_venta_dias` (60 = lo quieto) |
| `sugerido_compra` | Qué y cuánto pedir por proveedor | `sucursal` |
| `pedido_proveedor` | Pedido con enlace de WhatsApp (no envía nada) | `politica`, `ajuste_pct`, `cantidades` |

## Cartera, cierres, anomalías y comisiones

| Herramienta | Para qué | Parámetros útiles |
|---|---|---|
| `cartera` | Lo que deben los clientes (o, con `tipo=compras`, lo que se debe a proveedores) | `rangos`, `meta_recaudo`, `cliente`, `factura` |
| `cierre_caja` | Cierres de caja en vivo y por qué no cuadran | `fecha` o `dias`, `comparar_con` |
| `anomalias` | Precios, costos y descuentos fuera de lo normal | `tipo`, `severidad_min` |
| `comisiones` | Comisiones de vendedores con reglas propias | `reglas`, `periodo`, `pdf` |

## Otras

- `consultar`: SQL de solo lectura sobre las vistas del cubo. Úsala solo si ninguna herramienta anterior sirve; no está disponible para usuarios con sucursales limitadas.
- `preferencias` y `recordar_preferencia`: lo que el asistente recuerda de la persona (solo guardar lo que ella pida).
- `compartir_en_comunidad`: envía a revisión un prompt o una skill (vista previa sin `confirmar`; `confirmar=true` solo tras «sí, súbelo»).

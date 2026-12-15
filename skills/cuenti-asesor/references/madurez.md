# Niveles de madurez y plan a 30, 60 y 90 días

Basado en las etapas de Davenport y Harris (de «sin análisis» a «compite con datos»), los elementos DELTA (datos, liderazgo, metas, quién analiza) y la escalera descriptivo → diagnóstico → predictivo → prescriptivo. Ver `docs/skill_asesor.md` en el repositorio.

## Criterios (el nivel es el más alto que cumple TODOS sus criterios)

| Nivel | Nombre | Criterios (cómo se ven en los datos o en sus respuestas) | Pregunta que ya puede responder |
|---|---|---|---|
| 1 | Registro | Vende con Cuenti todos los días. Aún falta orden: muchos productos sin categoría o en «varios/general», o ventas con costo en 0 (los avisos de `reporte_ventas` lo dicen), o no usa inventario, o hay muchos productos con existencia por debajo de cero (las compras o los conteos no se cargan en Cuenti). | ¿Cuánto vendí? |
| 2 | Orden | Casi todo lo que vende tiene categoría y costo (los avisos no hablan de costos en 0 ni de productos sin categoría, o son menos del 10 % de la venta). Cierra caja a diario. Hay foto de inventario (`inventario` responde). | ¿Por qué vendí más o menos? ¿Qué me deja margen? |
| 3 | Control | Lo del nivel 2 y además: cuenta el inventario físico al menos una vez al mes; usa el copiloto de pedidos (hay políticas en `sugerido_compra`) **o**, si es restaurante o panadería, tiene recetas (hay `food_cost`); si vende a crédito, la cartera está en Cuenti y la revisa cada semana. | ¿Qué va a pasar? ¿Qué pido y cuánto? |
| 4 | Gestión con datos | Lo del nivel 3 y además: tiene metas (venta, margen o recaudo) y las sigue con una rutina programada; revisa anomalías; compara sucursales o usa el plano de la tienda o la ingeniería de menú para decidir. | ¿Qué hago para ganar más? |

Si un dato no se puede ver (por ejemplo, si cuenta inventario), se pregunta. Si no lo sabe, cuenta como no cumplido.

## Plan a 30, 60 y 90 días por nivel

| Nivel | 30 días | 60 días | 90 días |
|---|---|---|---|
| 1 | Cierre de caja diario desde la primera semana. Si lo que le duele es que se le acaban productos, «Stock Mínimo» (Productos → Articulos) a los 20 que más vende. Ordenar categorías (`sugerir_categorias`) y cargar costos en las compras de los 20 productos que más vende. Resumen diario programado. | Contar los 50 productos que más vende y corregir los que están por debajo de cero; registrar cada compra al recibirla. Revisar el margen por categoría. | Crear la primera política del copiloto de pedidos (o las recetas de los 10 platos más vendidos). Pasar a nivel 2. |
| 2 | Primer conteo físico completo y stock mínimo de los productos clave. Revisión semanal de anomalías. | Política de pedidos de los 2 proveedores principales (o recetas de los platos principales); si fía, cartera semanal. | Primera meta del mes (venta o margen) con seguimiento el día 25. Pasar a nivel 3. |
| 3 | Metas de venta y margen por mes; tablero semanal por sucursal. | Plano de la tienda (supermercado) o ingeniería de menú (restaurante); revisar el espacio contra la venta. | Revisión trimestral: qué categorías crecer o recortar y qué proveedores cambiar. Pasar a nivel 4. |
| 4 | Ajustar las políticas con lo que dice el pronóstico; comparar sucursales. | Probar un cambio (precio, ubicación, surtido) y medir antes y después. | Revisión trimestral con el equipo; repetir lo que funcionó en las demás sucursales. |

Adáptalo al tipo de negocio: una distribuidora pone la cartera y los vendedores antes que el plano; una tienda de ropa, las tallas y lo que no rota (`inventario sin_venta_dias=60`); una droguería, el control de vencimientos (lo que vence primero sale primero, y cada mes lo que vence en 90 días) y los pedidos por laboratorio; un bar, el conteo semanal de licores contra lo vendido; una distribuidora, la cartera por antigüedad y el cupo de cada cliente.

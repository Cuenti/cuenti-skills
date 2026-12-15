# Rutinas por tipo de negocio y nivel

Escoge de 3 a 5 hábitos. No propongas una tarea de algo que el negocio aún no tiene (sin pedidos sugeridos por proveedor, nada de «pedido del día»; sin recetas, nada de food cost): eso va en el plan como paso a configurar. Si el inventario no es confiable, «lo que se está acabando» espera hasta después del conteo. Reemplaza `<sucursal>` y `<proveedor>` con los nombres reales tal como vienen («1 - Centro»). Cada tarea empieza con «Usa Cuenti:» para que la IA use el conector.

## Catálogo de hábitos (texto exacto de la tarea programada)

| Hábito | Frecuencia | Para quién | Texto de la tarea |
|---|---|---|---|
| Resumen del día | Diario, 7:00 | Todos | `Usa Cuenti: ¿qué tienes para mí hoy? Dame las ventas de ayer de <sucursal> comparadas con el mismo día de la semana pasada y los precios o costos raros nuevos, en 5 líneas.` (si ya tiene pedidos sugeridos por proveedor, agrega «y los pedidos que tocan hoy») |
| Pedido del día | Diario, los días de pedido | Nivel 2+ con copiloto de pedidos | `Usa Cuenti: ¿hoy toca pedir? Si toca, muéstrame el sugerido de <proveedor> con el costo y el producto más urgente, y pregúntame si lo dejo listo para WhatsApp.` |
| Cierres de caja | Diario, al día siguiente | Todos los que manejan efectivo | `Usa Cuenti: revisa los cierres de caja de ayer de todas las sucursales y dime cuáles no cuadran y la explicación más probable, en tono amable.` |
| Lo que se está acabando | Diario o 2 veces por semana | Supermercado, minimercado, droguería | `Usa Cuenti: ¿qué productos que se venden bien se están acabando en <sucursal>? Solo los 10 más urgentes.` |
| Productos por debajo de cero | Semanal, lunes | Nivel 1 y 2 con existencias negativas | `Usa Cuenti: ¿qué productos que se venden bien aparecen con menos de cero unidades en <sucursal>? Solo los 15 que más venden.` |
| Cartera | Semanal, lunes | Quien vende a crédito (distribuidora, mayorista) | `Usa Cuenti: ¿cuánto me deben, cuánto está vencido y a quién cobro primero esta semana para llegar a la meta?` |
| Anomalías | Semanal, lunes | Nivel 2+ | `Usa Cuenti: muéstrame las anomalías nuevas de la semana que más plata mueven (precios, costos, descuentos) y qué hacer con cada una.` |
| Semana en una mirada | Semanal, lunes | Todos | `Usa Cuenti: dame el tablero de la semana pasada de <sucursal> comparada con la anterior y dime las 3 cosas que más cambiaron.` |
| Margen | Semanal o mensual | Nivel 2+ | `Usa Cuenti: ¿qué categorías y productos me dejaron menos margen la semana pasada y cuáles vendí por debajo del costo?` (si es mensual: «el mes pasado») |
| Food cost y menú | Semanal | Restaurante, panadería con recetas | `Usa Cuenti: dame el food cost de la semana pasada y los platos que se volvieron menos rentables.` |
| Comisiones | Mensual, día 1 | Quien paga comisiones a vendedores | `Usa Cuenti: calcula las comisiones del mes pasado con mis reglas de siempre.` |
| Cierre del mes | Mensual, día 25 | Nivel 2+ | `Usa Cuenti: ¿cómo voy a cerrar el mes en ventas y margen, comparado con el mes pasado y con el mismo mes del año pasado?` |
| Lo que no rota | Mensual | Ropa, ferretería, droguería | `Usa Cuenti: ¿qué tengo en inventario sin venderse hace más de 60 días y cuánta plata es al costo?` |
| Plano de la tienda | Mensual | Supermercado con plano | `Usa Cuenti: ¿qué zona del plano de <sucursal> vende más por metro y cuál está fría este mes?` |
| Revisión trimestral | Trimestral | Nivel 3+ | `Usa Cuenti: compara el último trimestre con el anterior por categoría y sucursal, y dime qué crecer, qué recortar y qué proveedor revisar.` |

## Qué escoger

| Tipo | Nivel 1 | Nivel 2 | Nivel 3 y 4 |
|---|---|---|---|
| Supermercado y minimercado | Resumen del día, cierres de caja | + pedido del día, lo que se está acabando, anomalías | + margen, plano de la tienda, revisión trimestral |
| Tienda de barrio | Resumen del día, cierres de caja | + lo que se está acabando | + pedido del día, margen |
| Droguería | Resumen del día, cierres de caja | + lo que se está acabando, anomalías | + pedido del día, lo que no rota |
| Restaurante, cafetería, panadería | Resumen del día, cierres de caja | + food cost y menú | + cierre del mes, revisión trimestral |
| Ropa, calzado, boutique | Resumen del día, semana en una mirada | + lo que no rota | + margen, revisión trimestral |
| Distribuidora y mayorista | Resumen del día, cartera | + comisiones, anomalías | + margen, cierre del mes |

## Cómo programarla (una línea)

- **Claude**: pídele en el chat «programa esta tarea cada día a las 7» o créala en las tareas programadas de la app y pega el texto.
- **ChatGPT**: Programado > Nueva tarea, y pega el texto.
- Cuenti no manda mensajes por su cuenta: la tarea corre en su Claude o su ChatGPT.

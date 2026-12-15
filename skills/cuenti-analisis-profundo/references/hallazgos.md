# Catálogo de hallazgos (`analisis_completo.py`)

Cada hallazgo trae `tipo` (logro, oportunidad o alerta), título, detalle con cifras reales, acción sugerida, impacto estimado (si aplica) y puntaje de importancia (0-100). Qué mide cada uno y cómo conviene contarlo:

## 🌟 Logros («música para tus oídos»)

| Hallazgo | Cómo se calcula | Cómo contarlo |
|---|---|---|
| Producto estrella | Producto con más venta; su participación y margen | Celebra y pide cuidar el inventario |
| Regla 80/20 | Cuántos productos acumulan el 80 % de la venta (clase A); solo sale si son la mitad o menos del catálogo | «Pocos productos sostienen tu negocio» |
| Mejor día / hora pico | Venta por día de la semana y por hora; solo sale si el mejor día supera 10 % al resto o la hora pico 1,5 veces lo parejo | Refuerza personal y stock en ese momento |
| Margen global y categoría más rentable | (venta − costo) / venta; margen por categoría | Resalta lo que deja plata, no solo lo que vende |
| Producto o zona que crece | Segunda mitad del período frente a la primera | Solo con 14 días o más de datos |
| Venta por factura | Venta / facturas distintas; mediana; aporte del 10 % mayor | Propón «lleva también…» en caja |
| Clientes recurrentes | Clientes con 2 o más facturas | Solo si el Excel trae el nombre del cliente |
| Generación líder | Año de nacimiento → generación | Solo si hay fecha de nacimiento |

## 💡 Oportunidades

| Hallazgo | Cómo se calcula | Cuidado |
|---|---|---|
| Subir margen de productos grandes | Productos top 15 con margen bajo la mediana, llevados a la mediana sin cambiar volumen | Estimación; no la presentes como promesa |
| Combo sugerido / pares que se compran juntos | Facturas con 2 a 15 productos; frecuencia conjunta y lift | Lift > 1 = se compran juntos más que por azar |
| Joyas escondidas | Productos que dejan mucho margen pero venden poco | Prueba exhibición y combos |
| Horas valle / día flojo | Horas y días de menor venta; el valle exige 14 días o más y estar claramente bajo lo parejo; el día flojo, 15 % o más bajo el mejor | Promociones, domicilios, combos |
| Cola larga | Productos clase C | Depurar inventario y reinvertir |

## ⚠️ Alertas

| Hallazgo | Cómo se calcula | Cuidado |
|---|---|---|
| Ventas bajo el costo | Líneas con venta mayor que 0 y utilidad negativa | Puede ser costo desactualizado o descuento no autorizado |
| Costo en líneas de $0 | Líneas con venta 0 y costo mayor que 0 | Insumos incluidos en un servicio u obsequios; no son pérdida por precio |
| Devoluciones | Líneas con valor negativo | Pregunta el motivo antes de concluir |
| Productos que dejan de venderse o caen | Vendían en la primera mitad y no en la segunda | Puede ser quiebre de stock |
| Dependencia | Un producto, zona o cliente con más del 35-55 % de la venta | Riesgo de concentración |
| Crédito alto | Ventas a crédito con 15 % o más | Controla cartera |
| Datos incompletos | Columnas con más del 20 % vacío | Limita los análisis |

# Pareto de productos: cómo explicarlo y qué decisiones salen

## La idea, para quien no la conoce

Vilfredo Pareto notó que, en casi todo, pocas causas explican la mayor parte del resultado. En un negocio: pocos productos hacen casi toda la venta, pocos clientes hacen casi toda la cartera, pocos proveedores casi toda la compra. La versión famosa es "el 20 % de los productos hace el 80 % de la venta", pero **80/20 es una referencia, no una ley exacta**: cada negocio tiene su propia cifra, y esa cifra es la que importa.

Cómo se calcula aquí:

1. Se suman las ventas de cada producto en el periodo (sin anuladas, netas de devoluciones, sin impuestos).
2. Se ordenan del que más vende al que menos y se va acumulando.
3. **Clase A:** los que completan el primer 80 %. **Clase B:** los que llevan del 80 al 95 %. **Clase C:** el 5 % final.

Una comparación que funciona con dueños de negocio: "Imagina que tu venta es una fila de cajas, de la más grande a la más pequeña. Las pocas cajas grandes del principio son la clase A. La cola de cajitas pequeñas es la C".

## Cómo leer la concentración

| Lo que ves | Qué significa | Qué decir |
|---|---|---|
| El 20 % de los productos hace más del 85 % | Venta muy concentrada | Dependes de pocos productos: un agotado o un cambio de precio en uno de ellos se siente en toda la venta |
| Entre 72 y 85 % | Cerca de la regla | Es lo normal: el trabajo es cuidar los A y limpiar la cola |
| Menos de 72 % | Venta repartida | La cola larga pesa: mucho surtido para vender lo mismo; revisa inventario y espacio |
| Un solo producto con más del 10 % | Dependencia de un producto | Proveedor de respaldo y existencia de seguridad para ese producto |

## Decisiones por clase

**Clase A: los que sostienen el negocio**
- Inventario: revisarlos a diario, pedir con más frecuencia, existencia de seguridad. Un agotado de un A cuesta venta de verdad.
- Proveedores: es donde hay volumen para negociar precio, plazo o entregas más seguidas. Tener un segundo proveedor.
- Precio: cualquier cambio se nota. Un punto de margen aquí vale más que diez en la clase C. Revisar, no subir por subir.
- Espacio: el mejor lugar, a la altura de los ojos, siempre surtido.
- Vigilancia: si un A baja a B, averiguar pronto por qué (agotado, precio, competencia, temporada).

**Clase B: los que acompañan**
- Inventario normal, revisión mensual.
- Son la cantera: los que vienen subiendo merecen mejor exhibición o una promoción; los que bajan, una revisión.

**Clase C: la cola larga**
- Suelen ser la mayoría de los productos y muy poco de la venta, pero ocupan espacio, plata y tiempo.
- Antes de sacar uno, tres preguntas:
  1. ¿Deja buen margen? (clase por margen A o B: se queda).
  2. ¿Acompaña a un producto A? (se compran juntos: reporte `combos`). Sacarlo puede bajar la venta del A.
  3. ¿Es nuevo o de temporada? (sin venta en el periodo anterior: todavía no se puede juzgar).
- Si la respuesta a las tres es no: comprar menos y más espaciado, solo bajo pedido, liquidar la existencia o descontinuar.

## Venta contra margen

| Por venta | Por margen | Lectura | Acción |
|---|---|---|---|
| A | A | Estrellas | Proteger: nunca agotados |
| A | C o sin margen | Venden mucho y dejan poco | Revisar precio y costo de compra; puede ser el gancho que trae clientes, entonces que traiga compañía |
| B o C | A | Venden poco y dejan mucho | Mejor exhibición, sugerirlos en caja, que no se agoten |
| C | C | Cola sin margen | Primeros candidatos a salir |

"Sin costo o sin margen" quiere decir que el producto no tiene costo registrado en Cuenti o se vendió sin ganancia: primero hay que registrar el costo.

## Errores comunes al usar el Pareto

- **Periodo muy corto.** Con una semana, una promoción o un agotado cambian todo. Usar 90 días o más.
- **Temporada.** Diciembre no se parece a marzo: comparar con el mismo periodo del año anterior cuando el negocio es de temporada.
- **Tratar la C como basura.** Algunos C son los que hacen que el cliente venga a comprar los A.
- **Mirar solo la venta.** El Pareto por margen (`por="margen"`) y por unidades (`por="unidades"`) cuentan historias distintas: lo que más vende, lo que más deja y lo que más rota.
- **Hacerlo una vez.** El valor está en repetirlo cada mes y ver quién entra y quién sale de la clase A.
- **El mismo producto creado dos veces.** Dos referencias con el mismo nombre se clasifican por separado: si pasa, dilo.

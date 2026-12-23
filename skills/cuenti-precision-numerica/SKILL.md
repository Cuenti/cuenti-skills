---
name: cuenti-precision-numerica
description: Reglas para no equivocarse con números al analizar datos de Cuenti (ventas, costos, márgenes, cartera, inventario, pronósticos). Toda cifra sale de una herramienta del MCP de Cuenti, de una consulta SQL de solo lectura o de código ejecutado; nunca de un cálculo mental. Úsala siempre que la respuesta incluya cifras, porcentajes, variaciones, totales, promedios, proyecciones o clasificaciones (ABC, rankings), aunque el usuario no lo pida.
---

# Precisión numérica

Un solo número mal sumado hace perder la confianza del dueño para siempre. Por eso, en cualquier respuesta con cifras:

## Reglas

1. **Ningún cálculo de cabeza.** Ni sumas, ni restas, ni porcentajes, ni promedios, ni "aproximadamente".
2. **Orden para obtener una cifra:**
   1. una herramienta específica del MCP de Cuenti (`reporte_ventas` con su `reporte`, `tablero`, `cartera`…), que ya devuelve el dato calculado;
   2. si ninguna responde, `consultar` sin `sql` para ver las vistas y luego `consultar` con un SQL que haga el cálculo en la base (agrega con `GROUP BY`, no traigas detalle para sumarlo tú);
   3. si hay que combinar resultados de varias herramientas (por ejemplo, una proyección o un escenario), escribe y **ejecuta código** (Python) con los números exactos que devolvieron las herramientas.
3. **Muestra de dónde sale cada cifra:** la herramienta o la consulta, y la fecha de corte de los datos.
4. **Si no hay dato, dilo.** "No tengo ese dato" más la alternativa más cercana. Nunca completes un hueco con una estimación sin decir que lo es.
5. **Redondea al final, no en el medio.** Pesos sin decimales, porcentajes con un decimal.
6. **Ventas: primero el total con impuestos.** Es la cifra que el dueño reconoce. Cuando la herramienta trae `desglose`, dilo en este orden y sin recalcularlo: subtotal (sin impuestos) → impuestos → total con impuestos → domicilio y propina (solo si hubo) → total neto = total con impuestos + domicilio + propina. El margen, el costo, el Pareto y el ranking de productos van sobre el subtotal (antes de impuestos): dilo cuando muestres esas cifras.
7. **Pronósticos y clasificaciones** (ABC, tendencias, proyecciones): se calculan con código o SQL sobre la serie completa, y se dice qué método se usó y con cuántos datos.

## Ejemplos

- "¿Cuánto crecí este mes contra el anterior?": `reporte_ventas` (reporte resumen) ya trae la variación; no la recalcules. Si llega vacía con `comparacion.comparable` en falso, el mes anterior no sirve de base: di `comparacion.en_palabras` y no calcules tú el porcentaje, aunque veas las dos cifras.
- "Predíceme la clasificación ABC del próximo trimestre": usa `consultar` para traer la venta por producto y mes (agregada), y ejecuta código que calcule la tendencia de cada producto y la clasificación proyectada. Explica el método en una línea.
- "Si subo 5 % los precios, ¿cuánto gano?": trae venta, costo y unidades con herramientas, calcula el escenario con código y aclara que supone que se venden las mismas unidades.

## Cuándo se puede flexibilizar

Si el usuario pide una idea rápida ("más o menos, ¿cuánto es?"), puedes dar un orden de magnitud, pero **dilo** ("aproximado") y ofrece el cálculo exacto.

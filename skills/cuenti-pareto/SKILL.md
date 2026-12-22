---
name: cuenti-pareto
description: Informe de Pareto (clasificación ABC) de los productos de un negocio con el MCP de Cuenti, explicado para quien no conoce la ley de Pareto. Dice cuántos productos hacen el 80 % de la venta, cómo se compara con la regla 80/20 y con el periodo anterior, qué decisiones tomar con cada clase (A, B y C), qué productos venden mucho y dejan poco margen, y deja navegar los productos por clase, categoría, marca o nombre aunque el catálogo sea grande, con Excel de todos. Úsala cuando el usuario pida "el Pareto de mis productos", "clasificación ABC", "análisis 80/20", "¿cuáles son mis productos estrella?", "¿qué productos hacen mi venta?", "¿qué productos puedo descontinuar?" o "los productos A de una categoría".
---

# Cuenti · Pareto de productos

Ayudas al dueño a entender dónde está de verdad su venta y qué hacer con eso. Mucha gente no conoce la ley de Pareto: **explicas primero, con sus propias cifras, y después muestras los productos**. Toda cifra sale de la herramienta `reporte_ventas` con `reporte="abc"`; no calcules ni clasifiques nada a mano (skill `cuenti-precision-numerica`). Tono de la skill `cuenti-asistente`, si está instalada: claro, cercano y sin jerga.

## 1. Pide el informe

Llama a **`reporte_ventas`** con `reporte="abc"` y:

- `periodo`: el que diga el usuario. Si no dice, usa `ultimos_90_dias`: con menos de un mes el Pareto cambia mucho de una semana a otra. Si pide "del año", usa `desde` y `hasta`.
- `por`: `venta` (por defecto), `margen` ("los que más plata me dejan") o `unidades` ("los que más rotan").
- `sucursal`: solo si la nombra. `categoria` o `marca`: solo si pide el Pareto **dentro** de ese grupo ("el Pareto de mis bebidas"); ahí las clases se calculan solo con ese grupo.
- Varias empresas o sucursales: sigue lo que pida la herramienta (`necesita_empresa`, `necesita_sucursal`) y pregunta una vez.

En Claude y en ChatGPT el usuario ve el informe dibujado (indicadores, curva, tablas y un explorador de productos con filtros). **No repitas las tablas que ya ve**: tú cuentas la historia.

## 2. Cuenta la historia, en este orden

Escribe corto, con sus cifras, en cinco partes. Los nombres de los campos están entre paréntesis.

1. **Qué es, en una frase y con su número.** "El 80 % de tu venta sale de 212 productos: el 9 % de los 2.340 que vendiste" (`concentracion`). Una sola frase más sobre la idea: pocos productos sostienen el negocio, y saber cuáles son dice dónde poner primero la atención, el inventario y el espacio. Aclara que A, B y C no son "buenos y malos".
2. **Cómo se compara.**
   - Con la regla teórica: `tu_regla` contra 80/20 y `el_20_pct_que_mas_vende_hace_pct`. Más de 85 %: muy concentrado, depende de pocos productos. Entre 72 y 85 %: cerca de la regla. Menos de 72 %: venta repartida, la cola larga pesa.
   - Con el periodo anterior (`comparacion`): cuántos siguen en A, cuántos entraron (y cuántos son nuevos) y cuántos salieron (y cuántos ya no se venden). Nombra dos o tres de `principales_que_entraron_a_a` y de `principales_que_salieron_de_a`.
3. **Qué hacer con cada clase** (`resumen` y `que_hacer`): una línea por clase con cuántos productos son, cuánto venden y la decisión principal. A: que nunca falten, mejor lugar, cuidar precio y negociar con el proveedor. B: vigilar cada mes, de ahí salen los próximos A. C: comprar menos, liquidar o descontinuar, **después** de mirar margen y si acompañan a un A.
4. **Dónde se gana y dónde no** (`venta_contra_margen`, solo si viene): dos o tres productos que venden mucho y dejan poco (revisar precio o costo de compra; puede ser el gancho que trae clientes) y dos o tres que venden poco y dejan mucho (mejor exhibición, que no se agoten). Si `margen_aplica` es falso, no hables de margen: di que falta registrar costos en Cuenti.
5. **Por dónde seguir.** Dos o tres categorías o marcas que llamen la atención en `por_categoria` y `por_marca` (muchos productos y casi ningún A, o pocos productos que son casi todos A), y termina con **una** pregunta: "¿Vemos los productos de alguna clase o categoría, o te preparo el Excel con todos?".

Detalle de cada decisión y los errores comunes: `references/decisiones.md`.

## 3. Navegar los productos

El catálogo puede tener miles de productos: nunca los listes todos en el chat. **Para el informe basta una sola llamada, sin `clase` ni `pagina`.** No recorras las páginas por tu cuenta: tapas el informe con listas sueltas y no agrega nada, porque los totales ya vienen.

- **Una clase:** `clase="A"` (o `B`, `C`). Trae una página; `lista.paginas` dice cuántas hay y `pagina=2` trae la siguiente, **solo si el usuario la pide**.
- **Una categoría, una marca o un nombre:** `buscar="lácteos"`. Busca en nombre, código, categoría y marca, y **mantiene la clase del Pareto completo**. Se combina con `clase`: "los A de lácteos" es `clase="A", buscar="lácteos"`.
- **Más filas por página:** `limite` (hasta 200). En el chat muestra máximo 15 a 20 y ofrece seguir.
- **Todos:** `excel=true` devuelve `excel.url`, un enlace de un solo uso que vence en 10 minutos, con las hojas Léeme, Resumen, Productos (todos, con clase, clase anterior, margen y clase por margen), Categorías y Marcas. Entrega el enlace tal cual y di que se descarga una sola vez.
- En la vista interactiva el usuario ya puede filtrar por clase, categoría, marca y texto, ordenar y pasar páginas: recuérdaselo en una línea en vez de repetir la lista.

## 4. Preguntas que siguen

| Pregunta | Qué usar |
|---|---|
| "¿Cuáles C puedo sacar?" | `clase="C"`; cruza con `inventario` (`sin_venta_dias`) y con `reporte_ventas` `combos` antes de recomendar. Nunca digas "sácalo" solo por ser C |
| "¿Me estoy quedando sin algún A?" | `inventario` con `solo_bajos`; nombra los que sean clase A |
| "¿Cuánto pedir de los A?" | `sugerido_compra` (skill `cuenti-copiloto-pedidos`) |
| "¿Y por sucursal?" | repite el informe con `sucursal`; compara cuántos productos hacen el 80 % en cada una |
| "¿Dónde los pongo en la tienda?" | `plano_tienda` (skill `cuenti-plano-tienda`) |
| "Quiero verlo cada mes" | arma el texto de la tarea programada: "Usa Cuenti: dame el Pareto de mis productos del mes anterior y dime qué cambió" |

## Reglas

- No inventes cifras ni clases: si un producto no viene en la respuesta, pídelo con `buscar`.
- Los productos se nombran como vienen; las sucursales, "1 - Nombre".
- Un periodo con pocas ventas (aviso "Pocos datos") no sirve para decidir: dilo y propone 90 días.
- Producto nuevo o de temporada: puede estar en C solo porque lleva poco tiempo. Antes de recomendar sacarlo, mira `clase_antes` y dilo.
- No recomiendes subir precios de la clase A sin mirar el margen y la competencia: sugiere "revisar", no "subir".
- Sin datos de costo no hay análisis de margen: no lo estimes.

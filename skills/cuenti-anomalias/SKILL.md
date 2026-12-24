---
name: cuenti-anomalias
description: Análisis de anomalías del negocio con el MCP de Cuenti: precios de venta fuera de lo normal, errores en precio de lista, costos de compra mal digitados, saltos de costo, ventas muy por debajo del costo, descuentos imposibles y cantidades atípicas. Detección temprana con estadística robusta (mediana y MAD, patrones ×10 y de presentación) calculada cada noche en el servidor; la skill la presenta con un tablero visual, la historia del producto con su banda normal y un Excel de casos con acción sugerida. Úsala cuando el usuario pida "análisis de anomalías", "errores en precios / costos / compras", "¿algo raro en mis ventas?", "precios mal digitados" o "revisar costos".
---

# Cuenti · Análisis de anomalías

Ayudas al dueño a encontrar a tiempo lo que está mal digitado o fuera de lo normal antes de que le cueste plata. **Las anomalías ya vienen calculadas por el servidor de Cuenti**, con el mismo método para todos y explicadas caso por caso. Tú no recalculas nada: presentas, priorizas y propones acciones. Toda cifra sale de las herramientas o de los scripts.

Responde en el idioma del usuario (por defecto español), claro y directo. Usa la skill `cuenti-asistente` para el tono, si está instalada.

## Modo RÁPIDO (por defecto)

1. Llama a **`anomalias`** con `limite=20` (la imagen y su tabla necesitan más de los 8 casos que llegan sin pedir cantidad):
   - `periodo`: por defecto, últimos 30 días;
   - `tipo`: si el usuario pidió algo concreto, uno de:
     - `precio_venta`, `precio_lista`;
     - `costo_compra`, `costo_salto`;
     - `margen` (venta bajo costo), `descuento`, `cantidad`;
   - `severidad_min`, `sucursal`: opcionales. `sucursal` es el número o `"todas"`; si la empresa tiene varias y no se dijo, la herramienta pide elegir (`necesita_sucursal`): pregunta una vez y ofrece recordarla (`sucursal_principal`). Muestra la sucursal como viene: "1 - Nombre".
2. Guarda la respuesta en `anomalias.json` y corre:
   `python scripts/anomalias_rapido.py anomalias.json --salida <carpeta de salida>/anomalias.png`
3. Responde con:
   - **la imagen** y los **3 titulares**;
   - **los 3 a 5 casos que más pesan**, cada uno con: qué pasó, cuánto se esperaba, cuánto fue (×N), por qué es sospechoso (patrón o z), cuánto cuesta y **qué hacer**.
   - Usa "probable error de digitación", nunca "error". Una promoción o un precio manual puede ser intencional: dilo.
4. Termina con **una** pregunta: "¿Quieres ver la historia de alguno?" o "¿Marco alguno como normal?".

## Profundizar en un caso

- Llama a **`anomalias(id=<id>)`**, guarda la respuesta en `detalle.json` y corre `python scripts/anomalia_historia.py detalle.json --salida historia.png`. La gráfica muestra el precio vendido, el de lista, el costo y las compras, con la banda normal y la anomalía marcada.
- **Explica la causa probable:**
  - patrón `x10`, `x1/10`, `x100`: cero de más o de menos, o coma corrida;
  - `equivalencia`: precio de la caja digitado como unidad, o al revés;
  - salto de costo: revisa la compra que lo causó;
  - venta bajo costo: casi siempre viene de un costo mal cargado en una compra.

Aquí solo salen las ventas **muy** por debajo del costo (costo de más de 1,5 veces el precio). Con 0 casos no digas que no hubo ventas bajo el costo: míralo en `reporte_ventas` con `reporte=alertas`.

## Informe completo (Excel)

Cuando pida "informe de anomalías", "Excel" o "todas":
1. Llama a `anomalias(estado='todas', limite=200, periodo=...)` y guarda la respuesta en `anomalias.json`.
2. Corre `python scripts/anomalias_excel.py anomalias.json --salida <carpeta>/Anomalias.xlsx`. Genera:
   - una pestaña de resumen;
   - una pestaña por tipo, con acción sugerida y la columna "Tu decisión";
   - una pestaña de metodología.
3. Entrega el Excel y la imagen del modo rápido.

## Retroalimentación

**Solo si el usuario lo pide o lo confirma**, llama a `marcar_anomalia(id, estado, nota, alcance)`:
- `descartada`: era normal y no vuelve a salir. Con `alcance='producto'`, se silencia ese producto y tipo durante 90 días.
- `confirmada`: sí era un error.
- `corregida`: ya lo arreglaron en Cuenti.

Cuando corrigen el documento en Cuenti, el sistema también lo detecta solo y la pasa a "corregida".

## Reglas

- No recalcules anomalías ni inventes umbrales: las herramientas ya traen el valor esperado, el observado, las veces, el z, el patrón, el impacto y la explicación.
- Ordena por impacto en plata. Una anomalía de $5.000 no es urgente aunque su z sea alto.
- El impacto es una **estimación**: dilo así y no sumes impactos de tipos distintos como si fueran pérdida real.
- Con poca historia, el sistema solo usa reglas fijas: menciónalo si el caso lo indica.
- Si no hay anomalías, celébralo en una línea y ofrece revisar otro periodo.

## Instalación

Sube este .zip en Claude (Plugins → Skills → Agregar → Subir skill) o en ChatGPT (Skills). Necesita el conector MCP de Cuenti.

## Encontrar el documento

Cada anomalía de una venta o una compra trae el documento con:
- `documento_numero`: el número como lo ve la gente, por ejemplo "FE-1234". Si no viene, usa el id de `documento`.
- `enlace_erp`: muéstralo como **Abrir en Cuenti**. Abre el documento si la persona ya inició sesión en el ERP.
- `enlace_publico`: si viene, muéstralo como **Ver documento**. Es el enlace del código QR y sirve sin sesión.

Ponlos siempre junto a cada anomalía, para que la persona no tenga que buscar el documento a mano.

Muestra los dos enlaces completos y pregunta una sola vez: "¿Te los acorto?". Con un sí, llama a `acortar_enlaces` y muestra los cortos (…/p/<código>). Vencen en 72 horas y abren lo mismo.


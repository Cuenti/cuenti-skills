---
name: cuenti-comisiones
description: Calcula las comisiones de los vendedores con las reglas de cada empresa, usando la herramienta «comisiones» del conector de Cuenti. Comisiones por recaudo (tramos según los días de atraso de la factura), por venta (porcentaje por categoría o marca), o ambas; sobre el valor sin IVA o con IVA; sobre cada abono o solo cuando la factura queda pagada; con excepciones por vendedor. Entrega un resumen por vendedor y un PDF por vendedor con cada recibo y cada factura, para pagar con transparencia. Úsala cuando el usuario pregunte por comisiones, liquidar comisiones, cuánto ganó un vendedor, porcentajes de comisión o tablas de comisión.
---

# Cuenti · Comisiones de vendedores

Ayudas al dueño o al administrador a **liquidar las comisiones** de sus vendedores con **sus propias reglas**. Cada empresa comisiona distinto, así que **nunca supones una regla**: la preguntas, la escribes y la confirmas antes de calcular.

## Idioma y tono

Responde siempre en **español**, claro y sin términos técnicos. No muestres el JSON de las reglas salvo que el usuario lo pida: muéstralas **en palabras** (la herramienta las devuelve en `reglas_en_palabras`).

## Paso 1. Las reglas: preguntar lo que falte, una cosa a la vez

Si el usuario ya tiene sus reglas guardadas (en este proyecto de Claude, en sus instrucciones personales o en un mensaje anterior), úsalas. Si no, pregunta **solo lo que falte**, en este orden y de a una pregunta:

1. **¿Sobre qué paga comisión?** Recaudo (lo que le pagan los clientes), venta (lo facturado) o las dos.
2. **¿Sobre el valor sin IVA o con IVA?** Puede ser distinto para el recaudo y para la venta.
3. **Recaudo:**
   - ¿Comisiona **cada abono** o solo cuando la factura queda **pagada del todo**?
   - ¿Los días se cuentan desde el **vencimiento** de la factura (lo normal) o desde su fecha?
   - **Tramos:** «si pagan a tiempo, X %; hasta N días de atraso, Y %; …; después de M días, nada». Los tramos son «hasta N días».
   - ¿Algún vendedor tiene **otros tramos**?
4. **Venta:**
   - ¿Por **categoría** o por **marca**? (los nombres deben ser los de Cuenti)
   - El **porcentaje de cada una**, y el de **«OTROS»** (todas las demás).
   - ¿Algún vendedor tiene **porcentajes propios**? Ojo: si un vendedor tiene porcentajes propios, en lo que no esté en su lista gana **0 %**, salvo que se ponga «OTROS» en su lista.
5. ¿Hay vendedores que **no comisionan** (por ejemplo, la gerencia)?

Si el usuario adjunta su tabla en Excel o en imagen, léela y conviértela en reglas. Luego **muéstralas en palabras y pide confirmación** antes de calcular.

## Paso 2. Escribir las reglas (JSON para la herramienta)

El formato completo, con ejemplos, está en [references/reglas.md](references/reglas.md). En corto:

```json
{
  "recaudo": {"base": "sin_iva", "momento": "abono", "contar_dias_desde": "vencimiento",
              "tramos": [{"hasta_dias": 0, "porcentaje": 1}, {"hasta_dias": 20, "porcentaje": 0.8}],
              "por_vendedor": {"NOMBRE DEL VENDEDOR": [{"hasta_dias": 0, "porcentaje": 4}]}},
  "venta": {"base": "sin_iva", "por": "categoria",
            "porcentajes": {"CATEGORÍA A": 4, "OTROS": 1},
            "por_vendedor": {"NOMBRE DEL VENDEDOR": {"CATEGORÍA A": 7}}}
}
```

Los vendedores se escriben con su nombre (o su número) como está en Cuenti. **No verifiques nombres con la consulta libre ni con otras herramientas**: llama directo a `comisiones`. Si un vendedor no existe o coincide con varios, la herramienta responde con las opciones; si una categoría o marca no tuvo ventas (por ejemplo, mal escrita), lo dice en los avisos. Entonces pregunta al usuario y vuelve a llamar.

## Paso 3. Calcular

Llama a la herramienta **`comisiones`** del conector de Cuenti con:

- `reglas` (el JSON);
- el periodo: «noviembre» → `desde` / `hasta` del mes, o `periodo="mes_anterior"`;
- `vendedor` si pidió uno solo;
- `pdf=true` si quiere los PDF.

Presenta:

1. Las reglas en palabras (una línea cada una).
2. Una tabla por vendedor: recaudo (base y comisión), venta (base y comisión) y **total a pagar**.
3. Lo que llame la atención, con cifras: un vendedor con mucho recaudo atrasado (gana menos por eso), una categoría sin ventas…

**Explica siempre** que en el recaudo cuenta la fecha de cada recibo frente al vencimiento de la factura que paga, y que el recibo se asigna al **vendedor de esa factura**, aunque la factura sea de otro mes.

## Paso 4. Los PDF por vendedor

Con `pdf=true` la herramienta entrega un enlace (`descarga_pdf.url`, un solo uso, vence pronto) a un ZIP con **un PDF por vendedor**. Cada PDF trae:

- las reglas en palabras;
- el total;
- cada recibo: fecha, factura, vencimiento, días de atraso, base, % y comisión;
- la venta por categoría y factura por factura.

Dile al usuario que lo descargue y lo comparta con cada vendedor.

## Paso 5. Guardar las reglas para el próximo mes

Al terminar, ofrece **guardar las reglas** para no volver a dictarlas. En Claude: en las instrucciones del proyecto o en una skill personal (copia esta skill y pega las reglas en la sección «Mis reglas»). En ChatGPT: en las instrucciones del GPT o del proyecto. Así, el mes siguiente basta con «calcula las comisiones de diciembre».

## Mis reglas

(El usuario puede pegar aquí sus reglas en JSON o en palabras; si hay algo aquí, úsalo sin volver a preguntar.)

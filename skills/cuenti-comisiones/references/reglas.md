# Formato de las reglas de comisión

Todo es opcional salvo lo que se usa. Una empresa puede comisionar solo por recaudo, solo por venta o por las dos.

## Recaudo (`recaudo`)

| Campo | Valores | Por defecto | Qué significa |
|---|---|---|---|
| `base` | `sin_iva` \| `con_iva` | `sin_iva` | Sin IVA: el recibo se multiplica por subtotal ÷ total de la factura que paga |
| `momento` | `abono` \| `pagada` | `abono` | `abono`: cada recibo del periodo comisiona. `pagada`: solo las facturas que quedaron pagadas del todo en el periodo, con todos sus recibos, y los días de atraso del día en que quedó en cero |
| `contar_dias_desde` | `vencimiento` \| `fecha_factura` | `vencimiento` | Desde dónde se cuentan los días de atraso. Sin fecha de vencimiento, se usa la de la factura |
| `tramos` | lista de `{"hasta_dias": N, "porcentaje": X}` | — | Para todos. Se toma el primer tramo con días ≤ N. Pagar antes o el mismo día = días ≤ 0. Después del último tramo: 0 %. `"hasta_dias": null` = sin límite |
| `por_vendedor` | `{"NOMBRE": [tramos]}` | — | Tramos propios de un vendedor (reemplazan a los generales) |
| `vendedores` | `["NOMBRE", ...]` | todos | Solo estos comisionan por recaudo |

## Venta (`venta`)

| Campo | Valores | Por defecto | Qué significa |
|---|---|---|---|
| `base` | `sin_iva` \| `con_iva` | `sin_iva` | Venta neta de devoluciones, sin o con IVA |
| `por` | `categoria` \| `marca` | `categoria` | Cómo se agrupan los productos |
| `porcentajes` | `{"GRUPO": X, "OTROS": Y}` | — | % por categoría o marca; `OTROS` = cualquier otra |
| `por_vendedor` | `{"NOMBRE": {"GRUPO": X}}` | — | % propios de un vendedor. Lo que no esté en su lista: 0 %, salvo que su lista tenga `OTROS` |
| `vendedores` | `["NOMBRE", ...]` | todos | Solo estos comisionan por venta |

Los nombres de categorías y marcas se comparan sin mayúsculas ni tildes. Si un nombre de la regla no tuvo ventas en el periodo, la herramienta lo avisa: puede estar mal escrito.

## Ejemplo 1: recaudo por días y venta por marca, con un vendedor especial

Tabla de la empresa:

- **Recaudo, para Ana y Juan:** a tiempo 1 %; hasta 20 días 0,8 %; hasta 30, 0,6 %; hasta 40, 0,4 %; hasta 60, 0,2 %; más de 60, nada.
- **Recaudo, para Pedro:** a tiempo 4 %; hasta 20 días 3 %; hasta 35, 2,5 %; hasta 45, 2 %; hasta 55, 1 %; hasta 60, 0,5 %; más de 60, nada.
- **Venta por marca:** Marca A 4 %; Marca B 3 %; Marca C 2 %; las demás 1 %. Pedro solo comisiona la Marca A, al 7 %.

```json
{
  "recaudo": {
    "base": "sin_iva", "momento": "pagada", "contar_dias_desde": "vencimiento",
    "tramos": [{"hasta_dias": 0, "porcentaje": 1}, {"hasta_dias": 20, "porcentaje": 0.8},
               {"hasta_dias": 30, "porcentaje": 0.6}, {"hasta_dias": 40, "porcentaje": 0.4},
               {"hasta_dias": 60, "porcentaje": 0.2}],
    "por_vendedor": {"PEDRO": [{"hasta_dias": 0, "porcentaje": 4}, {"hasta_dias": 20, "porcentaje": 3},
                               {"hasta_dias": 35, "porcentaje": 2.5}, {"hasta_dias": 45, "porcentaje": 2},
                               {"hasta_dias": 55, "porcentaje": 1}, {"hasta_dias": 60, "porcentaje": 0.5}]}
  },
  "venta": {
    "base": "sin_iva", "por": "marca",
    "porcentajes": {"MARCA A": 4, "MARCA B": 3, "MARCA C": 2, "OTROS": 1},
    "por_vendedor": {"PEDRO": {"MARCA A": 7}}
  }
}
```

## Ejemplo 2: solo recaudo, con IVA, cada abono cuenta

```json
{"recaudo": {"base": "con_iva", "momento": "abono",
             "tramos": [{"hasta_dias": 30, "porcentaje": 2}, {"hasta_dias": 60, "porcentaje": 1}]}}
```

## Ejemplo 3: solo venta, 3 % parejo sin IVA, la gerencia no comisiona

```json
{"venta": {"base": "sin_iva", "porcentajes": {"OTROS": 3}, "vendedores": ["ANA", "JUAN", "PEDRO"]}}
```

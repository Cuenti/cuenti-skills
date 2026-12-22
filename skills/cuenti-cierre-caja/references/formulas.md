# Fórmulas del cierre de caja (las mismas que usa el ERP)

Notación: `I(m)` = valor_sistema del medio m · `E(m)` = salidas del medio m (solo efectivo) · `C(m)` = contado · `R` = total de recogidas.

```
Sistema por medio     I(m) = suma de los pagos de ese medio en grid.ingresos        (la base de caja está dentro del efectivo)
Salidas por medio     E(m) = suma de grid.egresos de ese medio                      (en la práctica solo efectivo)
Recogidas             R    = suma de lstRecogida.valor                              (se descuentan solo del efectivo)

Medios distintos de efectivo:   esperado = I(m)                  diferencia = C(m) − I(m)
Efectivo (id 1):                esperado = I(1) − R − E(1)       diferencia = C(1) − esperado
```
**Efectivo esperado en el cajón = ingresos en efectivo (con la base) − recogidas − salidas de efectivo.**
Diferencia **positiva = sobrante**, **negativa = faltante**.

## Tolerancia y descuadre
- Colombia: hay descuadre si |diferencia| > $ 500 (justo $ 500 no cuenta). Otros países: > 0,5.
- Se evalúa por cada medio y sobre el **total**: `total_descuadre = suma con signo de todas las diferencias`. Un sobrante puede tapar un faltante: +20.000 en un medio y −20.000 en otro dan `total_descuadre = 0` y `descuadre = NO` aunque cada medio individualmente pase la tolerancia.

## Totales que muestra la pantalla
- Total Dinero Ingresado = Σ sistema de todos los medios · Salidas = Σ salidas de efectivo.
- «Diferencia» del pie de totales = ingresado − salidas del sistema. **No es la diferencia de arqueo** (no compara con lo contado).
- Total Ingresos Solo Efectivo = efectivo − recogidas − base.
- Total Ingresos Pagados de Ventas = total ingresado − base − propina − domicilio (la propina y el domicilio vienen incluidos dentro de los pagos).
- Total Ventas = Σ `tota_neto` de las ventas por producto (lo vendido en la ventana, cobrado o no).

## Créditos y abonos
- **Abono:** pago recibido un día distinto al de su factura (y que tiene fecha de factura).
- **Saldo por cobrar de una factura** (cálculo de la skill) = valor de la factura (Σ `tota_neto` de sus líneas) − pagos recibidos en este cierre; se cuenta solo si el saldo supera $ 1 (±0,5 es redondeo).
- **Ventas de días anteriores ya pagadas:** el archivo solo trae los pagos de este cierre. Una factura con fecha anterior al inicio del cierre y sin pago aquí puede haberse pagado en otro cierre: con los datos de Cuenti (el conector lo consulta) sale de «por cobrar» y se dice aparte («ya pagadas en otro cierre»). Sin esos datos, dila como «sin pago en este cierre», no como deuda segura.
- **Puente ventas → ingresos:** ventas − por cobrar = pagos de esas facturas; + abonos de ventas de otros días + base + otros ingresos sin factura = total ingresado. Cuentan como venta las facturas (tipo 1) y las remisiones (tipo 9). Si un pago trae su factura pero las líneas de esa factura no llegaron, se muestra como «Pagos de ventas sin el detalle de su factura», nunca como «otros ingresos».

## Inventario
`diferencia = existencias del sistema − existencias contadas` → positivo = falta producto físico (signo contrario al dinero). Hay descuadre si |diferencia| > 0,01.

## Redondeo
No hay redondeo en el cierre: ignora residuos menores a $ 0,01. Diferencias de centavos o de un peso son ruido de redondeo.

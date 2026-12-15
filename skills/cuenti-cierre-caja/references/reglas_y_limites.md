# Reglas, trampas y límites

## Trampas que una IA suele cometer
1. **Signos.** Diferencia = contado − esperado. Positivo = sobrante. En inventario es al revés.
2. **Un cierre no es un día.** No digas «ventas del día» por la fecha de cierre; usa la ventana de fechas.
3. **Ventas ≠ ingresos.** Hay créditos, abonos de otros días, base, propina y domicilio de por medio (`puente`).
4. **La base no es venta.** Está dentro del efectivo del sistema; no digas «ventas en efectivo = efectivo del sistema».
5. **Recogidas.** Reducen el efectivo esperado; aclara si hablas de «contado en el cajón» o «contado + recogido».
6. **El descuadre general es una suma neta.** Mira siempre medio por medio.
7. **Contado de tarjeta o transferencia = lo que digitó el cajero**, no un reporte del datáfono ni del banco.
8. **Una factura puede tener varios pagos y varios medios:** suma por factura antes de decir «se pagó con tarjeta». Con el número de factura, el consecutivo interno (`n_transacion`) puede coincidir con el de otra factura: usa `nFactura`.
9. **Propina y domicilio ya están en los pagos:** no los sumes ni los restes de nuevo.
10. **Anulaciones:** informativas; no restan de ningún total ni reabren el cierre.
11. **Cierre por banco o por cajero:** un cierre filtrado no incluye los pagos de otros bancos o cajeros; no concluyas faltantes por eso.
12. **Cierre sin detalle de ventas** (`tiene_detalles_venta = false`): propina, domicilio y créditos en 0 no significan que no hubo.
13. **Cierres antiguos:** pueden no traer `medios_pago`, `rangos_venta`, inventario o créditos; ausencia ≠ cero.
14. **Remisiones (tipo 9)** se ven como «R-n». También tienen pagos y entran al cierre.
15. **Medios de pago que no se muestran al cajero:** algunos medios se ocultan por reglas internas de Cuenti, pero sus pagos cuentan en los totales. Si la suma de lo visible no coincide con el total, suma todos los medios. Preséntalo con neutralidad, no como un error.
16. **Cierre ciego:** un cajero sin permiso para ver el sistema no vio las diferencias al cerrar; el archivo sí las trae. No digas que «debió verlas».
17. **Fechas:** hora de Colombia salvo que el archivo traiga otra zona. La fecha del cierre es la hora del equipo del cajero.
18. **Créditos:** el «Total Créditos» guardado puede estar en $ 0 aunque haya facturas con saldo; usa `creditos` y aclara que es un cálculo con los pagos de este cierre.

## Lo que el archivo NO dice (no lo inventes)
- Si una transferencia ya llegó al banco, o lo que reportó el datáfono.
- Quién anuló un pago, quién registró un movimiento y por qué; el motivo de una salida sin nota.
- El nombre de quien debe un crédito (solo la factura); los pagos hechos en cierres anteriores.
- Costos, utilidad y margen; el precio unitario o el descuento por línea.
- El resultado de la factura electrónica ante la DIAN.
- Comparaciones con otros cierres, metas o días anteriores.
- Los permisos del usuario que cerró.
- La causa real de un faltante o sobrante: solo hipótesis.

## Cómo explicar una diferencia (plantilla)
1. Di la cifra en lenguaje de cajero: «En efectivo debías tener $ X y contaste $ Y: faltan $ Z».
2. Di si pasa o no la tolerancia (±$ 500) y si otro medio la compensa.
3. Da 2-4 hipótesis ordenadas por respaldo en el archivo (`explicar`), marcadas como hipótesis.
4. Cierra con qué revisar: la factura o recogida concreta, el reporte del datáfono, un nuevo conteo.

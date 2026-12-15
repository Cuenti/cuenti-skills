# Catálogo de dudas típicas y cómo responderlas

Primero corre `resumen_cierre.py`; luego, según la duda, `consultar_cierre.py "<archivo>" <consulta>`. SÍ = el archivo lo responde · PARCIAL = con matices · NO = falta información.

## Diferencias, sobrantes y faltantes
| Duda | Consulta | ¿Responde? |
|---|---|---|
| ¿Cuadró mi caja? ¿hay descuadre? | resumen (CUADRE) | SÍ |
| ¿Cuánto debía haber en efectivo? | `medios` (Esperado de Efectivo) | SÍ |
| ¿Cuánto fue la diferencia de cada medio? ¿sobrante o faltante? | `medios` | SÍ |
| ¿Por qué me dio faltante/sobrante? | `explicar --medio X` | PARCIAL: descarta causas con datos; la causa real no está |
| Mi descuadre total es 0 pero hay diferencias, ¿por qué? | resumen (aviso de compensación) | SÍ: es la suma neta con signo |
| ¿La diferencia es grave o está tolerada? | `medios` (tolerancia ±$ 500) | SÍ |
| ¿Cómo conté el efectivo (billetes y monedas)? | `campo data_denominaciones` | SÍ si se usó la calculadora |

## Efectivo, base, recogidas y salidas
| Duda | Consulta | ¿Responde? |
|---|---|---|
| ¿Con cuánto abrí caja? | resumen (Base de caja) / `ingresos --sin-factura` | SÍ |
| ¿Cuánto retiré en recogidas y cuándo? | `recogidas` | SÍ |
| ¿Qué salidas de efectivo hubo? | `egresos` | PARCIAL: el motivo solo si hay nota |
| ¿Cuánto efectivo manejó la caja en total? | contado + recogidas (calcúlalo) | SÍ |
| ¿Cuánto debo consignar? | contado en efectivo − la base que se deja | PARCIAL: la política de la base es del negocio |

## Tarjetas, transferencias y otros medios
| Duda | Consulta | ¿Responde? |
|---|---|---|
| ¿Qué facturas entraron por tarjeta/QR/transferencia? | `ingresos --medio texto` | SÍ |
| ¿Cuánto vendí por cada medio? | `medios` | SÍ |
| ¿Por qué no cuadra el datáfono con el sistema? | `explicar --medio X` | PARCIAL: el contado lo digita el cajero; el reporte del datáfono no está |
| ¿Qué banco recibió cada pago? | `ingresos` (columna Banco) | SÍ |
| ¿La transferencia ya llegó al banco? | — | NO: hace falta el extracto |

## Ventas, productos y facturas
| Duda | Consulta | ¿Responde? |
|---|---|---|
| ¿Cuánto vendí? ¿cuántas facturas? | resumen (VENTAS) | SÍ si el cierre trae detalle de ventas |
| ¿Por qué ventas e ingresos no coinciden? | `puente` | SÍ |
| ¿Qué productos se vendieron más? ¿hubo devoluciones de producto? | `productos --top N` | SÍ |
| Ventas de una categoría o marca | `productos --categoria X` | SÍ |
| ¿Cómo se pagó la factura N? ¿qué saldo tiene? | `factura N` | SÍ |
| ¿Qué ventas fueron de valor 0? | `campo detalle_ventas_0` | SÍ (sin el motivo) |

## Anulaciones, créditos y abonos
| Duda | Consulta | ¿Responde? |
|---|---|---|
| ¿Se anuló algo? ¿afecta mi descuadre? | `anulaciones` | PARCIAL: no dice quién ni por qué; no afecta el descuadre |
| ¿Cuánto vendí a crédito / cuánto me deben? | `creditos` | PARCIAL: saldo calculado; sin nombre del deudor |
| ¿Cuánto recaudé en abonos? | `ingresos --abonos` | SÍ |
| ¿Qué pagos son de otro día? | `ingresos --abonos` | SÍ |

## Propinas, inventario y contexto
| Duda | Consulta | ¿Responde? |
|---|---|---|
| ¿Cuánto fue de propina y domicilios? | resumen (DINERO) | SÍ el total; por mesero NO |
| ¿Cuadró el inventario? ¿qué productos faltaron? | `inventario` | SÍ si hubo conteo |
| ¿Quién cerró, de quién es la caja, de qué fechas? | resumen (encabezado) | SÍ |
| ¿Cómo estuvo frente al cierre de ayer? | — | NO: hace falta el historial de cierres |
| ¿Qué hago para evitar el descuadre? | consejo según `explicar` | PARCIAL: consejo, no dato |

# Segmentos: RFM y segmentación avanzada

## Parte 1 · RFM

## Puntajes

| Letra | Qué mide | Cómo se puntúa |
|---|---|---|
| **R** (recencia) | Días desde `ultima_compra` hasta la **fecha de corte** del archivo (hoja «Léeme») | Quintiles 1–5; **5 = compró más recientemente** |
| **F** (frecuencia) | `tickets` en el periodo | Quintiles 1–5; 5 = compra más seguido |
| **M** (monto) | `venta` en el periodo (sin impuestos, neta de devoluciones) | Quintiles 1–5; 5 = el que más compra |

- Quintiles por rango: `pd.qcut(serie.rank(method="first"), 5)`. Los empates se desempatan por orden, así siempre hay 5 grupos parejos.
- Con menos de 5 clientes: puntaje = `ceil(rango × 5 / n)`.
- Clientes con `tickets = 0` no entran en RFM (quedan como «Sin compras (fuera de RFM)»).
- Ventas negativas (devoluciones) se conservan: esos clientes quedan con M = 1.

## Orden de evaluación

Cada cliente queda en el **primer** segmento que cumple, en este orden fijo. Así nadie queda en dos segmentos ni sin segmento.

| # | Segmento | Regla | Acción sugerida |
|---|---|---|---|
| 1 | Campeones | R≥4, F≥4, M≥4 | Plan de puntos o atención preferente; pedir referidos; avisarles primero de lo nuevo. |
| 2 | No los podemos perder | R≤2, F≥4, M≥4 | Llamada o WhatsApp esta semana con una oferta personal en su categoría favorita. |
| 3 | En riesgo | R≤2, F≥3 | WhatsApp con oferta personalizada de su categoría principal y vigencia corta. |
| 4 | Leales | F≥4 | Combos y complementarios para subir el ticket; reconocer su fidelidad. |
| 5 | Necesitan atención | R=3, F≥3 | Recordatorio con promoción por tiempo limitado. |
| 6 | Nuevos | R=5, F=1 | Bienvenida e incentivo para la segunda compra. |
| 7 | Prometedores | R≥4, F=1 | Invitación a volver con oferta de su categoría principal. |
| 8 | Potenciales leales | R≥4, F 2–3 | Inscribirlos en plan de puntos o tarjeta de sellos. |
| 9 | A punto de dormirse | R=3, F≤2 | Oferta de los más vendidos o de temporada. |
| 10 | Hibernando | R=2, F≤2 | Campañas masivas de bajo costo. |
| 11 | Perdidos | R=1, F≤2 | Una sola campaña de reactivación; si no responden, sacarlos de la lista. |

**Por qué «En riesgo» va antes que «Leales»:** un cliente que compraba mucho (F≥4) pero lleva tiempo sin volver (R≤2) es una alarma, no un cliente leal. «No los podemos perder» va antes que «En riesgo» porque además gasta mucho (M≥4).

## Cómo profundizar

- Lista de contacto de la semana: filtra la hoja «Clientes» por `segmento` en «No los podemos perder» y «En riesgo», ordena por `venta` y cruza con `categoria_principal` para elegir la oferta. Si el archivo trae la columna `cliente` (la persona tiene permiso para ver clientes), úsala; si no, el dueño busca el nombre en Cuenti con el `cliente_ref` y tú nunca lo pides ni lo inventas.
- Cartera: un cliente «En riesgo» con `saldo_cartera > 0` puede haber dejado de comprar por la deuda; sugiere un acuerdo de pago antes de la oferta.
- Geografía: compara el % de Campeones por ciudad para decidir dónde reforzar domicilios o promociones.

## Parte 2 · Segmentación avanzada (`scripts/segmentacion.py`)

Solo usa numpy (no necesita scikit-learn). Entra cada cliente con `tickets > 0`; se necesitan al menos 30. Todas las columnas y hojas nuevas son opcionales: si faltan, esas variables simplemente no entran.

### Variables

| Bloque | Variables | Transformación |
|---|---|---|
| Montos y conteos | `venta`, `tickets`, `ticket_promedio`, `unidades`, `n_productos`, `saldo_cartera` | log(1 + x) con signo (las devoluciones quedan negativas) |
| Comportamiento | `recencia_dias`, `antiguedad_dias`, `meses_activos`, `dias_entre_compras`, `items_por_ticket`, `unidades_por_ticket`, `n_categorias`, `n_sucursales`, `margen_pct` | tal cual; los vacíos se llenan con la mediana |
| Hábitos (0–100) | `pct_fin_de_semana`, `pct_manana`, `pct_tarde`, `pct_noche`, `pct_descuento`, `pct_promocion`, `pct_devoluciones`, `pct_remision` | tal cual; vacíos con la mediana |
| Dummies | `tipo_persona`, `ciudad`, `medio_pago_principal`, `sucursal_principal` | one-hot de los 8 valores más comunes + «otra» |
| Participaciones | hoja «Categorias» (`categoria`) y hoja «Medios» (`medio_pago`) | fracción de la venta del cliente en cada una |

Luego: se quitan las variables sin variación, se estandarizan (z) y se recortan a |z| ≤ 4. **Cada bloque de dummies o participaciones pesa como una sola variable** (cada columna se divide por √número de columnas del bloque), para que una ciudad con 8 dummies no tape a la frecuencia.

### Método

1. **PCA por SVD** sobre la matriz estandarizada: varianza explicada y cargas de los ejes 1–3 (hoja «Componentes»). Signo fijo: en cada eje la carga más grande es positiva.
2. **KMeans** sobre los componentes que suman el 80 % de la variación (mínimo 2): quita el ruido de variables sueltas. Inicio k-means++, 10 reinicios, máximo 100 iteraciones, semilla 7. Se queda el reinicio de menor inercia.
3. **Elección de k** entre 3 y 7 con la **silueta** media sobre una muestra fija de hasta 2.000 clientes. Gana la silueta más alta; si empatan, el k menor. Guía: > 0,5 grupos muy claros; 0,25–0,5 razonables; < 0,25 grupos que se parecen (presentarlos como orientativos).
4. **Numeración:** el grupo 1 es el de mayor venta, el 2 el siguiente, etc. Mismo archivo ⇒ mismos grupos.

### Nombres y acciones

- Para cada grupo se calcula el z medio de cada variable (sin pesos). Se toman, de mayor a menor |z|, los rasgos con |z| ≥ 0,3 hasta juntar 3 frases distintas, con plantillas fijas: p. ej. `tickets` + → «que compran seguido», `recencia_dias` + → «que no vuelven hace tiempo», `pct_descuento` + → «que buscan descuentos», categoría + → «que compran Licores», medio + → «que pagan con nequi», ciudad + → «de Armenia». Las dummies solo se nombran en positivo y nunca «otra» ni «Sin dato». Sin rasgos fuertes: «Clientes promedio».
- La acción sale de reglas fijas sobre el z medio, en este orden: valiosos que se están yendo → recuperar; venta alta y recientes → cuidar (VIP); saldo alto → revisar cartera; descuentos/promoción altos → avisar promociones; frecuentes de ticket bajo → combos; poca variedad → venta cruzada; recencia alta → reactivación barata; si no, contacto del mes.

### Cómo leer el mapa de vectores (biplot)

- Cada **punto** es un cliente (muestra de hasta 3.000), con el color de su grupo; los círculos numerados son el centro de cada grupo.
- Cada **flecha** es una variable (las 10 que más pesan en los ejes 1 y 2). Los clientes que están **hacia donde apunta** la flecha tienen más de esa variable; los del lado contrario, menos.
- Flechas que van **en la misma dirección** se mueven juntas (p. ej. venta y frecuencia); flechas **opuestas** se excluyen; flechas en ángulo recto no tienen relación.
- Los ejes dicen qué % de la variación total explican. La hoja «Componentes» trae la lectura en palabras para cada eje («a la derecha, clientes con más…; a la izquierda, clientes con más…»).
- El radar complementa el mapa: cada eje es el percentil 0–1 del cliente frente a los demás, promediado por grupo (recencia invertida: 1 = compró hace poco; crédito = saldo en cartera).


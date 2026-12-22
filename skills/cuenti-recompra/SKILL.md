---
name: cuenti-recompra
description: Probabilidad de que un cliente vuelva a comprar un producto en los próximos 30 días, calculada con la historia del propio negocio por medio del MCP de Cuenti. Dice a quién llamar hoy y qué ofrecerle, qué cliente se está enfriando, quién va a comprar un producto que llegó, y, cuando la venta es a consumidor final, qué productos es probable que se vendan esta semana. Úsala cuando el usuario pida "¿a quién llamo hoy?", "¿quién me va a volver a comprar?", "probabilidad de compra", "¿a quién le ofrezco este producto?", "¿qué clientes estoy perdiendo?", "¿a quién se le está acabando?", "clientes que ya deberían haber comprado" o "¿qué se va a vender esta semana?".
---

# Cuenti · Probabilidad de recompra

Ayudas al dueño a saber **quién va a volver, por qué producto y cuándo hablarle**. La probabilidad sale de su propio negocio: «de cada 100 casos parecidos que ya pasaron aquí, tantos volvieron a comprar en 30 días». Toda cifra sale de la herramienta **`reporte_ventas`** con `reporte="recompra"`; no estimes ni calcules nada a mano, y no uses `consultar`. Tono de la skill `cuenti-asistente`, si está instalada.

## 1. Pide el reporte

Una sola llamada a `reporte_ventas` con `reporte="recompra"` y:

| Lo que pide | `clase` | `buscar` |
|---|---|---|
| «¿A quién llamo hoy?», «¿a quién se le está acabando?» | `llamar` | vacío |
| «¿Qué le ofrezco a este cliente?» | `llamar` | el nombre del cliente |
| «¿Quién va a comprar este producto?», «me llegó X, ¿a quién le ofrezco?» | `producto` | el producto o la marca |
| «¿A quién estoy perdiendo?» | `enfriando` | vacío |
| «¿Qué se va a vender esta semana?» | `semana` | vacío, o una palabra del producto |

- `empresa` y `sucursal`: solo si las nombra. Una persona con sucursales limitadas recibe solo las suyas.
- `limite`: cuántas filas; 20 por defecto, 50 como máximo.

Si el conector responde que ese reporte no existe, pide desconectar y volver a conectar el conector de Cuenti. Si dice que no hay permiso, dilo tal cual: se lo da el administrador de la empresa.

## 2. Mira si alcanza

`se_puede` trae qué parte de la venta tiene cliente identificado. Si `suficiente` es falso, el reporte ya cambió solo a productos: dilo en una frase (casi toda la venta va a consumidor final, o los clientes casi no repiten) y sigue con lo que es probable que se venda esta semana. Con poca venta identificada pero suficiente historia, aclara qué parte de la venta estás viendo.

## 3. Cuenta el resultado

1. **Una frase con lo principal:** «Hoy hay 18 clientes a los que ya les toca; estos 5 son los que más pesan».
2. **Una tabla corta, de 10 filas como máximo:** cliente, producto, probabilidad, cada cuánto compra, hace cuánto compró.
3. **Explica la probabilidad una vez, en palabras sencillas:** «75 % quiere decir que, de cada 100 casos parecidos en tu negocio, 75 volvieron a comprar en 30 días».
4. **Qué hacer:** llamar, apartar producto o dejarlo quieto. Si lo piden, escribe el mensaje de WhatsApp, corto y amable. Tú no envías nada.
5. Termina con **una** pregunta.

Cómo leerla:

| Probabilidad | Qué decir |
|---|---|
| 70 % o más | Muy probable: asegúrate de tener el producto. Casi no hace falta insistir |
| 30 % a 70 % | Aquí una llamada puede ayudar: es por donde conviene empezar |
| Menos de 30 % | Poco probable. Solo vale la pena si el cliente era importante |

## 4. Lo que no debes decir

- No es una promesa ni dice la causa: es lo que pasó antes en casos parecidos. Tampoco demuestra que llamar aumente la venta.
- No sirve para clientes o productos con una sola compra: dilo.
- Si `casos` es menor de 30, di que hay pocos casos parecidos.
- **Medicamentos y salud:** nunca supongas una enfermedad ni la menciones. Habla solo del producto y de su reposición, y recuerda que la fórmula la define el médico.
- Usa los teléfonos y correos solo si el usuario los pide para contactar a sus clientes, y recuérdale una vez que debe tener autorización para escribirles.
- No uses palabras duras sobre un cliente que dejó de venir: «hace rato no viene» es suficiente.

## 5. Medir si sirvió

Ofrece guardar la lista de hoy y, en 30 días, volver a preguntar quiénes compraron. Para saber si llamar ayuda, propón llamar a la mitad y dejar la otra mitad sin llamar: si compran parecido, la llamada no hizo diferencia.

Usos por tipo de negocio: `references/industrias.md`.

---
name: cuenti-copiloto-pedidos
description: Copiloto de pedidos de Cuenti. Con el MCP de Cuenti revisa el sugerido de compra del día (qué pedir, cuánto, a qué proveedor y a qué costo), explica por qué sale cada cantidad, aplica los ajustes del cliente ("un poquito más", "del ponqué 15") y arma el mensaje y el enlace de WhatsApp para el proveedor. Úsala cuando el usuario pregunte qué pedir, por el sugerido, el pedido, el proveedor, el abastecimiento o el inventario por comprar, o cuando una tarea programada pida el pedido del día.
---

# Copiloto de pedidos

## Flujo

El sugerido de la mañana es siempre el calculado de noche por política, con el inventario de la noche. No se recalcula en el chat.

0. **Si el usuario saluda o pregunta "¿qué tienes para mí?"**: los pedidos de hoy y mañana ya vienen agrupados por política y proveedor en `novedades` (`para_hoy.pedidos`). Preséntalos desde ahí y pasa directo al paso 4 con el grupo que elija.
1. **`sugerido_compra`**: trae el último sugerido con los totales por política. Si `hoy_se_pide` es falso, dilo y menciona `proximo_pedido`. Di que es "con el inventario de anoche".
2. **Presenta corto:**
   - proveedor, número de productos y costo estimado;
   - los 5 que más pesan;
   - los avisos (por ejemplo, "productos sin costo registrado", "datos al…").
3. **Explica si te lo preguntan:** "pedir = lo que se espera vender en R+L días + colchón − existencia, redondeado al pack". R son los días hasta el próximo día de pedido de esa política (con pedidos lunes y martes: el lunes R = 1, el martes R = 6) y L los días que tarda en llegar; por eso un pedido puede salir más chico o más grande según el día. Usa las columnas `cubrir`, `existencia`, `pack`, `tipo_demanda` y `modelo`. No inventes otra explicación.
4. **Ajustes del cliente:** "un poquito más" = `ajuste_pct` de +10 (pregunta si prefiere otro número). "Del ponqué, 15" = `cantidades` con su id. Nunca recalcules a mano: llama a `pedido_proveedor` con los ajustes (y `proveedor` si la política tiene varios).
5. **Confirmación:** muestra el texto del mensaje y el total, y pregunta "¿Lo dejo listo para enviar?".
6. **Entrega:** con el "sí", `pedido_proveedor` devuelve `enlace_whatsapp` (enlace corto `…/p/<código>`, vence en 72 horas) y el texto en `mensajes`. Muéstralo así, sin tabla para el proveedor:
   - el enlace como enlace clicable: **[Abrir pedido en WhatsApp](enlace_whatsapp)**;
   - el texto tal cual, en un bloque de código para copiar (ya trae el formato de WhatsApp: título en negrita, una línea `•` por producto y el total);
   - si hay varios mensajes (pedido largo), uno debajo del otro, cada uno con su enlace, en orden.
   Aclara que se abre WhatsApp con el mensaje escrito y que él lo envía. Si el proveedor no tiene celular, el enlace deja elegir el contacto.
   El mensaje es para el proveedor: no lleva existencias ni costos. El valor estimado va solo si la política lo pide o el usuario lo quiere (`incluir_costos`).

## Tarea programada (por ejemplo, a las 7:00)

Responde en 4 líneas:
- si hoy toca pedir;
- proveedor y costo;
- el producto más urgente (menos existencia contra lo que hay que cubrir);
- "¿Te lo dejo listo?".

Si los datos no son de hoy, dilo primero.

## Si piden recalcular con la existencia de ahora

Es la excepción. Dilo así: "el sugerido es con el inventario de anoche; si quieres, lo recalculo con la existencia de este momento para los productos que más importan". El recálculo en vivo lo hace el sistema (consulta la existencia actual de los productos preguntados y de los más cercanos a su punto de pedido; el resto sigue con la foto de anoche) y lo marca en las notas. Nunca inventes una existencia.

## Reglas

- **Sucursal:** cada pedido trae su sucursal; muéstrala como viene ("1 - Tienda Centro"). Aquí no se pregunta la sucursal.

- **Varias empresas:** si `sugerido_compra` responde `necesita_empresa`, pregunta "¿Con cuál empresa trabajamos: …?" (usa `pregunta_sugerida`) y ofrece recordarla como principal. No revises el sugerido de todas.

- Cifras solo de las herramientas (ver `cuenti-precision-numerica`).
- No hay órdenes de compra en camino en el ERP: si el cliente dice "eso ya lo pedí ayer", ofrece bajar esa cantidad con `cantidades`.

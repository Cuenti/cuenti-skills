# Analista de Cuenti (plugin)

Este plugin reúne las skills oficiales del Analista de Cuenti y el conector de Cuenti en un solo paquete. Con él, Claude responde preguntas sobre las ventas, los pedidos a proveedores, las anomalías de precios, los cierres de caja, las comisiones, el plano de la tienda y la cartera de un negocio que usa Cuenti, con cifras calculadas por las herramientas del conector.

## Qué incluye

- **Conector:** `https://mcp-insights.cuenti.co/mcp` (inicio de sesión con tu usuario de Cuenti; solo ves las empresas y sucursales que tienes permitidas).
- **Skills:** asistente (habla claro), precisión en las cifras, análisis profundo, anomalías, copiloto de pedidos, perfil de clientes, cierre de caja, comisiones, plano de la tienda, Pareto de productos, recompra de clientes, asesor del negocio y crear tu propia skill.

## Cómo se instala

En Claude Code:

```
/plugin install cuenti-analista --marketplace Cuenti/cuenti-skills
```

En claude.ai, desde el directorio de plugins (cuando esté publicado).

## Cómo se usa

Instala el plugin, inicia sesión en el conector con tu usuario de Cuenti y pregunta, por ejemplo: «¿Cuánto vendí ayer?», «¿Qué le pido a mis proveedores esta semana?» o «Sé mi asesor: hazme un diagnóstico de mi negocio».

Más preguntas de ejemplo: https://mcp-insights.cuenti.co/preguntas

## Soporte y privacidad

Política de privacidad: https://cuenti.com/legal/politica_tratamiento_datos.pdf. Soporte: https://cuenti.co. Las skills no contienen datos de clientes ni credenciales; los datos llegan solo por el conector, con los permisos de tu usuario.

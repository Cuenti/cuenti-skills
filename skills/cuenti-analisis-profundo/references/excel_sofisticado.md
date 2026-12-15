# Estructura del Excel de análisis

`analisis_completo.py` genera un libro con estas hojas (las que no tengan datos se omiten):

1. **Portada**: indicadores grandes (venta, facturas, venta por factura, unidades, utilidad, margen), los mejores logros, oportunidades y alertas, y un índice con hipervínculos.
2. **Música para tus oídos**: todos los hallazgos con tipo (🌟 💡 ⚠️), detalle, acción, impacto y prioridad con escala de color.
3. **Plan de acción**: acciones por plazo (0-30, 30-60, 60-90 días) con responsable y estado (lista desplegable).
4. **Tendencia**: venta diaria, media móvil de 7 días y venta semanal con gráfico.
5. **Productos ABC**: ranking, participación, acumulado, clase A/B/C, margen con barras de datos y gráfico de Pareto.
6. **Estrellas y vacas**: cuadrantes de rentabilidad contra venta.
7. **Categorías y marcas, Zonas, Equipo, Pagos y clientes**: venta, participación y margen por grupo, con barras de datos y gráficos.
8. **Horarios**: mapa de calor día × hora.
9. **Combos (canasta)**, **Clientes**, **Generaciones**, **Crecimiento** (sube/baja con color), **Alertas**.
10. **Simulador de precios**: celdas amarillas (ajuste de precio % y efecto en unidades %) que recalculan venta, costo y utilidad con fórmulas vivas.
11. **Detalle**: todas las líneas con filtros, para tablas dinámicas propias. **Metodología**: definiciones y supuestos.

Si debes armar un Excel parecido por tu cuenta: encabezados azules (#265EAB) con texto blanco, formatos de moneda y porcentaje, primera fila congelada, filtros, barras de datos o escalas de color en las columnas clave, gráficos nativos de Excel y una portada que resuma lo más importante.

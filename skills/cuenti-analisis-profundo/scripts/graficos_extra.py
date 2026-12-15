"""Gráficos avanzados del Excel de Cuenti: Pareto, mapa de calor, tendencia con media móvil, rentabilidad vs venta, ticket, crecimiento, canasta,
clientes, generaciones, ticket por vendedor, acumulado, medios de pago por semana y ventas bajo costo.
Cada gráfico devuelve {ruta, titulo, lectura}: la lectura es una frase con cifras reales para el informe.
"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

import cuenti_lib as cl  # noqa: E402
from graficos_cuenti import AZUL, VERDE, ROJO, NARANJA, PALETA, VENTA, barras_h, corto, guardar, limpio  # noqa: E402


def _limpiar(ax):
    ax.spines[["top", "right"]].set_visible(False)


def generar_extra(A, salida):
    d, df, m, T = A["datos"], A["datos"].detalle, A["moneda"], A["tablas"]
    os.makedirs(salida, exist_ok=True)
    hechos = []
    top = A.get("top", 15)
    vd = d.vista
    mu = A.get("muestra") or vd.muestra()
    pocos = "Con pocos datos (%d documentos en %d días) esto es solo una primera pista, no un patrón." % (mu["documentos"], mu["dias"])

    # 1) Pareto de productos
    if "abc_producto" in T and len(T["abc_producto"]) >= 4:
        a = T["abc_producto"].head(25)
        fig, ax = plt.subplots(figsize=(11, 5.2))
        ax.bar(range(len(a)), a["Venta"].values, color=[VERDE if c == "A" else (AZUL if c == "B" else "#9aa5b1") for c in a["Clase"]])
        ax.set_xticks(range(len(a)))
        ax.set_xticklabels([str(i)[:16] for i in a.index], rotation=60, ha="right", fontsize=8)
        ax.yaxis.set_major_formatter(FuncFormatter(corto))
        ax2 = ax.twinx()
        ax2.plot(range(len(a)), a["Acumulado %"].values, color=ROJO, marker="o", markersize=3)
        ax2.axhline(80, color=ROJO, linestyle="--", linewidth=0.8)
        ax2.set_ylim(0, 105)
        ax2.set_ylabel("% acumulado")
        ax.set_title("Pareto de productos: verde = clase A (80 % de la venta), azul = B, gris = C", loc="left", fontweight="bold")
        _limpiar(ax)
        n80 = int((T["abc_producto"]["Acumulado %"] - T["abc_producto"]["Participación %"] < 80).sum())
        guardar(fig, salida, "60_pareto_productos.png", "Pareto de productos (curva ABC)", hechos,
                "%d de %d productos hacen el 80 %% de la venta: ahí debe estar tu atención." % (n80, len(T["abc_producto"])))

    # 2) Mapa de calor día x hora
    if "mapa_calor" in T and not T["mapa_calor"].empty and T["mapa_calor"].shape[1] >= 3:
        t = T["mapa_calor"]
        fig, ax = plt.subplots(figsize=(11, 4.2))
        im = ax.imshow(t.values, aspect="auto", cmap="YlGnBu")
        ax.set_xticks(range(t.shape[1]))
        ax.set_xticklabels(["%02d" % h for h in t.columns], fontsize=8)
        ax.set_yticks(range(t.shape[0]))
        ax.set_yticklabels(t.index)
        cb = fig.colorbar(im, ax=ax)
        cb.formatter = FuncFormatter(corto)
        cb.update_ticks()
        ax.set_title("Mapa de calor: cuándo vendes (día de la semana × hora)", loc="left", fontweight="bold")
        i, j = np.unravel_index(np.argmax(t.values), t.shape)
        guardar(fig, salida, "61_mapa_calor_dia_hora.png", "Mapa de calor día × hora", hechos,
                ("Tu momento más fuerte: %s a las %02d:00 (%s)." % (t.index[i].lower(), t.columns[j], cl.dinero(t.values[i, j], m)))
                if mu["dias_semana"] and mu["horas"] else pocos + " Lo más alto fue %s a las %02d:00 (%s)." % (t.index[i].lower(), t.columns[j], cl.dinero(t.values[i, j], m)))

    # 3) Tendencia con media móvil
    if "serie_dia" in T and len(T["serie_dia"]) >= 8:
        s = T["serie_dia"]
        fig, ax = plt.subplots(figsize=(11, 4.6))
        ax.bar(s.index, s["Venta"].values, color="#c8d6ea", width=0.9, label="Venta diaria")
        ax.plot(s.index, s["Media móvil 7 días"].values, color=AZUL, linewidth=2, label="Media móvil 7 días")
        ax.scatter([s["Venta"].idxmax()], [s["Venta"].max()], color=VERDE, zorder=5, label="Mejor día")
        ax.scatter([s["Venta"].idxmin()], [s["Venta"].min()], color=ROJO, zorder=5, label="Día más bajo")
        ax.yaxis.set_major_formatter(FuncFormatter(corto))
        ax.legend(frameon=False, fontsize=8, ncol=4, loc="upper left")
        ax.set_title("Tendencia de ventas diarias con media móvil", loc="left", fontweight="bold")
        _limpiar(ax)
        fig.autofmt_xdate()
        ini, fin = s["Media móvil 7 días"].iloc[6] if len(s) > 7 else s["Media móvil 7 días"].iloc[0], s["Media móvil 7 días"].iloc[-1]
        guardar(fig, salida, "62_tendencia_media_movil.png", "Tendencia diaria y media móvil", hechos,
                ("La media móvil de 7 días pasó de %s a %s (%s%s%%). Mejor día: %s." % (cl.dinero(ini, m), cl.dinero(fin, m), "+" if fin >= ini else "", cl.numero((fin / ini - 1) * 100 if ini else 0, 0), s["Venta"].idxmax().strftime("%d/%m/%Y")))
                if mu["tendencias"] else pocos + " Mejor día: %s." % s["Venta"].idxmax().strftime("%d/%m/%Y"))

    # 4) Rentabilidad vs venta (matriz estrellas)
    if "matriz" in T and not T["matriz"].empty:
        mx = T["matriz"]
        fig, ax = plt.subplots(figsize=(10, 6))
        colores = {"Estrella": VERDE, "Vaca": NARANJA, "Interrogante": AZUL, "Perro": ROJO}
        for cuad, g in mx.groupby("Cuadrante"):
            k = cuad.split(" ")[0]
            ax.scatter(g["Venta"], g["Margen %"], s=60 + (g["Venta"] / mx["Venta"].max()) * 400, alpha=0.7, color=colores.get(k, AZUL), label=cuad.split(" (")[0])
        ax.axvline(mx.attrs["mediana_venta"], color="#888", linestyle="--", linewidth=0.8)
        ax.axhline(mx.attrs["mediana_margen"], color="#888", linestyle="--", linewidth=0.8)
        for nombre, f in mx.head(10).iterrows():
            ax.annotate(str(nombre)[:18], (f["Venta"], f["Margen %"]), fontsize=7, xytext=(4, 4), textcoords="offset points")
        ax.xaxis.set_major_formatter(FuncFormatter(corto))
        ax.set_xlabel("Venta")
        ax.set_ylabel("Margen %")
        ax.legend(frameon=False, fontsize=8)
        ax.set_title("Qué vende y qué deja: estrellas, vacas, interrogantes y perros", loc="left", fontweight="bold")
        _limpiar(ax)
        est = mx[mx["Cuadrante"] == "Estrella"]
        guardar(fig, salida, "63_rentabilidad_vs_venta.png", "Rentabilidad vs venta por producto", hechos,
                "Estrellas (venden y dejan mucho): %s." % (", ".join(str(i)[:40] for i in est.head(4).index) or "ninguna con los datos disponibles"))

    # 5) Ticket: histograma
    tk = A.get("ticket")
    if tk and tk["documentos"] >= 10:
        fig, ax = plt.subplots(figsize=(10, 4.5))
        ax.hist(tk["serie"].values, bins=30, color=AZUL, alpha=0.85)
        ax.axvline(tk["media"], color=ROJO, linestyle="--", label="Promedio %s" % cl.dinero(tk["media"], m))
        ax.axvline(tk["mediana"], color=VERDE, linestyle="--", label="Mediana %s" % cl.dinero(tk["mediana"], m))
        ax.xaxis.set_major_formatter(FuncFormatter(corto))
        ax.legend(frameon=False)
        ax.set_title("Cómo se reparte el valor de tus facturas", loc="left", fontweight="bold")
        _limpiar(ax)
        guardar(fig, salida, "64_ticket_facturas.png", "Distribución del valor de las facturas", hechos,
                "El 10 %% de las facturas más grandes aporta el %s%% de la venta; el 90 %% de las facturas está por debajo de %s." % (cl.numero(tk["aporte_top10"], 0), cl.dinero(tk["p90"], m)))

    # 6) Crecimiento por producto y por zona/categoría (barras divergentes)
    for clave, nombre in (("crecimiento_Producto", "producto"), ("crecimiento_Categoría", "categoría"), ("crecimiento_Ciudad", "ciudad")):
        if clave in T and len(T[clave]) >= 3:
            c = T[clave]
            sel = pd.concat([c.head(6)[c.head(6)["Cambio"] > 0], c.tail(6)[c.tail(6)["Cambio"] < 0]])
            sel = sel[~sel.index.duplicated()]
            if len(sel) >= 2:
                sel = sel.iloc[::-1]
                fig, ax = plt.subplots(figsize=(10, max(3.5, 0.45 * len(sel) + 1.5)))
                ax.barh([str(i)[:40] for i in sel.index], sel["Cambio"].values, color=[VERDE if v > 0 else ROJO for v in sel["Cambio"].values])
                ax.axvline(0, color="#444", linewidth=0.8)
                ax.xaxis.set_major_formatter(FuncFormatter(corto))
                ax.set_title("Quién crece y quién cae (%s): 2.ª mitad frente a 1.ª mitad del período" % nombre, loc="left", fontweight="bold")
                _limpiar(ax)
                mejor, peor = c.iloc[0], c.iloc[-1]
                guardar(fig, salida, "65_crecimiento_%s.png" % limpio(nombre), "Crecimiento por %s" % nombre, hechos,
                        "Sube más: %s (%s)%s" % (c.index[0], cl.dinero(mejor["Cambio"], m),
                                                 ("; cae más: %s (%s)." % (c.index[-1], cl.dinero(peor["Cambio"], m))) if peor["Cambio"] < 0 else "; ninguno cae."))

    # 7) Canasta
    if "canasta" in T and not T["canasta"].empty:
        c = T["canasta"].head(12).copy()
        c["Par"] = c["Producto A"].str[:18] + " + " + c["Producto B"].str[:18]
        fig, ax = plt.subplots(figsize=(10, max(3.5, 0.45 * len(c) + 1.5)))
        ax.barh(c["Par"].iloc[::-1], c["Facturas juntas"].iloc[::-1], color=VERDE)
        for i, (v, l) in enumerate(zip(c["Facturas juntas"].iloc[::-1], c["Lift"].iloc[::-1])):
            ax.text(v, i, "  %d facturas · lift %.1f" % (v, l), va="center", fontsize=8)
        ax.margins(x=0.25)
        ax.set_title("Productos que se compran juntos (ideas de combos)", loc="left", fontweight="bold")
        _limpiar(ax)
        f = T["canasta"].iloc[0]
        guardar(fig, salida, "66_canasta_combos.png", "Productos que se compran juntos", hechos,
                "El par más frecuente es «%s» + «%s» (%d facturas). Un lift mayor que 1 indica que se compran juntos más de lo esperado por azar." % (f["Producto A"], f["Producto B"], f["Facturas juntas"]))

    # 8) Clientes
    if "clientes" in T and len(T["clientes"]) >= 5:
        c = T["clientes"].head(10)
        guardar(barras_h(c, "Venta", "Tus %d mejores clientes" % len(c), m), salida, "67_mejores_clientes.png", "Mejores clientes", hechos,
                "Tus %d mejores clientes aportan el %s%% de la venta total." % (len(c), cl.numero(c["Participación %"].sum(), 0)))

    # 9) Generaciones x categoría
    if "Generación" in df and df["Generación"].notna().any() and "Categoría" in df:
        t = df[df["Generación"].notna()].pivot_table(index="Generación", columns="Categoría", values=VENTA, aggfunc="sum", fill_value=0)
        t = t.reindex([x for x in cl.ORDEN_GENERACIONES if x in t.index])
        if t.shape[0] >= 2 and t.shape[1] >= 2:
            t = t[t.sum().sort_values(ascending=False).index[:6]]
            fig, ax = plt.subplots(figsize=(10, 5))
            base = np.zeros(len(t))
            for i, col in enumerate(t.columns):
                ax.bar(t.index, t[col].values, bottom=base, label=str(col)[:22], color=PALETA[i % len(PALETA)])
                base += t[col].values
            ax.yaxis.set_major_formatter(FuncFormatter(corto))
            ax.legend(frameon=False, fontsize=8)
            ax.set_title("Qué categorías compra cada generación", loc="left", fontweight="bold")
            _limpiar(ax)
            guardar(fig, salida, "68_generaciones_por_categoria.png", "Generaciones por categoría", hechos,
                    "Cada generación tiene su mezcla de categorías: úsala para segmentar tus ofertas.")

    # 10) Ticket por vendedor
    if "Vendedor" in vd.columnas and "Documento" in vd.columnas and vd.distintos("Vendedor") >= 2:
        g = vd.vendedores()
        g = g[g["Documentos"] >= 5]
        if len(g) >= 2:
            g["Ticket"] = g["Venta"] / g["Documentos"]
            g = g.sort_values("Ticket", ascending=False).head(10)
            guardar(barras_h(g, "Ticket", "Ticket promedio por vendedor", m), salida, "69_ticket_por_vendedor.png", "Ticket promedio por vendedor", hechos,
                    "%s logra el ticket más alto (%s por factura)." % (g.index[0], cl.dinero(g.iloc[0]["Ticket"], m)))

    # 11) Acumulado
    if "serie_dia" in T and len(T["serie_dia"]) >= 8:
        s = T["serie_dia"]["Venta"].cumsum()
        fig, ax = plt.subplots(figsize=(10, 4.3))
        ax.plot(s.index, s.values, color=AZUL, linewidth=2)
        ax.fill_between(s.index, s.values, color=AZUL, alpha=0.12)
        ax.yaxis.set_major_formatter(FuncFormatter(corto))
        ax.set_title("Venta acumulada del período", loc="left", fontweight="bold")
        _limpiar(ax)
        fig.autofmt_xdate()
        guardar(fig, salida, "70_venta_acumulada.png", "Venta acumulada", hechos, "En total acumulaste %s en el período." % cl.dinero(s.iloc[-1], m))

    # 12) Medios de pago por semana
    if "Medio de pago" in vd.columnas and "Fecha" in vd.columnas and vd.distintos("Medio de pago") >= 2:
        t = vd.pago_semana()
        if len(t) >= 3:
            fig, ax = plt.subplots(figsize=(10, 4.8))
            base = np.zeros(len(t))
            for i, col in enumerate(t.columns):
                ax.bar(t.index, t[col].values, bottom=base, width=5, label=str(col), color=PALETA[i % len(PALETA)])
                base += t[col].values
            ax.yaxis.set_major_formatter(FuncFormatter(corto))
            ax.legend(frameon=False, fontsize=8, ncol=4)
            ax.set_title("Cómo te pagan, semana a semana", loc="left", fontweight="bold")
            _limpiar(ax)
            fig.autofmt_xdate()
            guardar(fig, salida, "71_medios_de_pago_por_semana.png", "Medios de pago por semana", hechos, "Sirve para ver si el mix de cobro cambia en el tiempo (por ejemplo, más crédito).")

    # 13) Ventas bajo costo
    if "bajo_costo" in T and not T["bajo_costo"].empty:
        b = T["bajo_costo"].head(10).copy()
        b["Pérdida positiva"] = -b["Pérdida"]
        guardar(barras_h(b, "Pérdida positiva", "Dónde pierdes plata: ventas por debajo del costo", m, color=ROJO), salida, "72_ventas_bajo_costo.png", "Ventas bajo costo", hechos,
                "Pierdes %s por vender bajo el costo; empieza por «%s»." % (cl.dinero(b["Pérdida positiva"].sum(), m), b.index[0]))
    return hechos

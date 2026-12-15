"""Gráficos PNG del Excel de Cuenti (básicos): tiempo, rankings, participación, medio de pago, día de la semana, hora, margen y generación.

Uso suelto: python graficos_cuenti.py archivo.xlsx --salida salidas [--top 10] [--solo tiempo,ranking]
Los gráficos avanzados (Pareto, mapa de calor, canasta, crecimiento…) están en graficos_extra.py y los une analisis_completo.py.
"""
import argparse
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cuenti_lib as cl  # noqa: E402

AZUL = "#265eab"
VERDE = "#2a9d8f"
ROJO = "#c0392b"
NARANJA = "#e07b00"
PALETA = ["#265eab", "#e07b00", "#2a9d8f", "#c0392b", "#8e44ad", "#16a085", "#d4a017", "#5d6d7e", "#e84393", "#27ae60", "#2980b9", "#7f8c8d"]
RANKINGS = ["Departamento", "Ciudad", "Categoría", "Marca", "Producto", "Vendedor", "Cajero"]
VENTA = "T.Neto antes de impuestos"


def corto(v, _=None):
    """Abrevia los ejes: 1.2 M, 350 mil."""
    a = abs(v)
    if a >= 1e9:
        return "%.1f MM" % (v / 1e9)
    if a >= 1e6:
        return "%.1f M" % (v / 1e6)
    if a >= 1e3:
        return "%.0f mil" % (v / 1e3)
    return "%.0f" % v


def limpio(texto):
    return texto.lower().replace("í", "i").replace("é", "e").replace("ó", "o").replace("á", "a").replace(" ", "_")


def _devolver_memoria():
    """Devuelve al sistema la memoria que el dibujo ya liberó (Linux/glibc; en otros sistemas no hace nada): cada
    gráfico usa unos MB de imagen que, sin esto, quedan reservados y suman memoria pico al proceso."""
    import gc
    gc.collect()        # una figura cerrada queda en ciclos de referencias hasta que pasa el recolector
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


def guardar(fig, carpeta, nombre, titulo, lista, lectura=""):
    ruta = os.path.join(carpeta, nombre)
    fig.tight_layout()
    fig.savefig(ruta, dpi=140)
    plt.close(fig)
    _devolver_memoria()
    lista.append({"ruta": ruta, "titulo": titulo, "lectura": lectura})


def barras_h(g, columna_valor, titulo, m, porcentaje=False, color=AZUL):
    fig, ax = plt.subplots(figsize=(10, max(3.5, 0.45 * len(g) + 1.5)))
    datos = g[columna_valor].iloc[::-1]
    ax.barh([str(i)[:45] for i in datos.index], datos.values, color=color)
    ax.set_title(titulo, loc="left", fontweight="bold")
    ax.xaxis.set_major_formatter(FuncFormatter(corto))
    for i, v in enumerate(datos.values):
        ax.text(v, i, " " + (("%.1f%%" % v) if porcentaje else cl.dinero(v, m)), va="center", fontsize=8)
    ax.margins(x=0.18)
    ax.spines[["top", "right"]].set_visible(False)
    return fig


def generar(d, salida, top=10, solo=None):
    """Genera los gráficos básicos y devuelve una lista de dicts {ruta, titulo, lectura}."""
    quiere = set(solo or [])
    pedir = lambda k: not quiere or k in quiere  # noqa: E731
    df, m, vd = d.detalle, d.moneda, d.vista
    mu = vd.muestra()
    os.makedirs(salida, exist_ok=True)
    hechos = []
    if VENTA not in vd.columnas:
        raise SystemExit("El archivo no trae la columna «%s»; no hay con qué graficar." % VENTA)

    if pedir("tiempo") and vd.tiene("Fecha"):
        dias = (vd.fecha_max().normalize() - vd.fecha_min().normalize()).days + 1
        if dias > 62:
            s = vd.serie("Mes")
            s.index = s.index.to_timestamp()
            unidad = "mes"
        else:
            s = vd.serie("Día").asfreq("D", fill_value=0)
            unidad = "día"
        if len(s) > 1:
            fig, ax = plt.subplots(figsize=(10, 4.5))
            ax.plot(s.index, s.values, color=AZUL, marker="o" if len(s) < 40 else None)
            ax.fill_between(s.index, s.values, color=AZUL, alpha=0.15)
            ax.set_title("Ventas por %s" % unidad, loc="left", fontweight="bold")
            ax.yaxis.set_major_formatter(FuncFormatter(corto))
            ax.spines[["top", "right"]].set_visible(False)
            fig.autofmt_xdate()
            guardar(fig, salida, "01_ventas_en_el_tiempo.png", "Ventas por %s" % unidad, hechos)

    if pedir("ranking"):
        n = 2
        for dim in RANKINGS:
            g = vd.por_grupo(dim, top)
            if len(g) >= 2:
                guardar(barras_h(g, "Venta", "Los %d mayores por %s" % (len(g), dim.lower()), m), salida,
                        "%02d_ranking_%s.png" % (n, limpio(dim)), "Ranking por %s" % dim, hechos)
                n += 1

    if pedir("participacion"):
        for dim in ("Departamento", "Categoría", "Marca"):
            g = vd.por_grupo(dim)
            if len(g) >= 2:
                g = g[g["Venta"] > 0]
                v = g["Venta"].head(8)
                if len(g) > 8:
                    v = v.copy()
                    v["Otros"] = g["Venta"].iloc[8:].sum()
                fig, ax = plt.subplots(figsize=(8, 5.5))
                ax.pie(v.values, labels=[str(i)[:28] for i in v.index], autopct="%1.0f%%", startangle=90, colors=PALETA,
                       wedgeprops={"width": 0.45}, pctdistance=0.78, textprops={"fontsize": 8})
                ax.set_title("Participación en la venta por %s" % dim.lower(), fontweight="bold")
                guardar(fig, salida, "20_participacion_%s.png" % limpio(dim), "Participación por %s" % dim, hechos)
                break

    if pedir("medio_pago"):
        g = vd.por_grupo("Medio de pago", top)
        if len(g) >= 2:
            guardar(barras_h(g, "Venta", "Ventas por medio de pago", m), salida, "30_medio_de_pago.png", "Ventas por medio de pago", hechos)

    if pedir("dia_semana") and "Día de la semana" in vd.columnas:
        s = vd.serie("Día de la semana").reindex(cl.DIAS).dropna()
        if len(s) > 1:
            fig, ax = plt.subplots(figsize=(9, 4.5))
            ax.bar(s.index, s.values, color=[VERDE if v == s.max() else AZUL for v in s.values])
            ax.set_title("Ventas por día de la semana", loc="left", fontweight="bold")
            ax.yaxis.set_major_formatter(FuncFormatter(corto))
            ax.spines[["top", "right"]].set_visible(False)
            guardar(fig, salida, "31_dia_de_la_semana.png", "Ventas por día de la semana", hechos,
                    "" if mu["dias_semana"] else "Con pocos datos (%d documentos en %d días) cada día aparece una o dos veces: no es un patrón." % (mu["documentos"], mu["dias"]))

    if pedir("hora") and "Hora" in vd.columnas:
        s = vd.serie("Hora")
        if len(s) > 1:
            fig, ax = plt.subplots(figsize=(10, 4.5))
            ax.bar(["%02d:00" % h for h in s.index], s.values, color=[VERDE if v == s.max() else AZUL for v in s.values])
            ax.set_title("Ventas por hora del día", loc="left", fontweight="bold")
            ax.yaxis.set_major_formatter(FuncFormatter(corto))
            ax.tick_params(axis="x", rotation=60)
            ax.spines[["top", "right"]].set_visible(False)
            guardar(fig, salida, "32_hora_del_dia.png", "Ventas por hora del día", hechos,
                    "" if mu["horas"] else "Con pocos datos (%d documentos) las horas pico no son concluyentes." % mu["documentos"])

    if pedir("margen") and vd.tiene("T.Costo"):
        for dim in ("Categoría", "Marca", "Departamento"):
            g = vd.por_grupo(dim)
            if "Margen %" in g.columns:
                g = g[g["Venta"] > 0].dropna(subset=["Margen %"])  # sin venta no hay margen que graficar
            if len(g) >= 2 and "Margen %" in g.columns:
                g = g.head(top).sort_values("Margen %", ascending=False)
                sc = vd.sin_costo()
                guardar(barras_h(g, "Margen %", "Margen de utilidad por %s (los %d de mayor venta)" % (dim.lower(), len(g)), m, True), salida,
                        "40_margen_por_%s.png" % limpio(dim), "Margen de utilidad por %s" % dim, hechos,
                        ("Ojo: el %s%% de la venta no tiene costo registrado, así que estos márgenes salen inflados." % cl.numero(sc["pct_venta"], 0) if sc and sc["pct_venta"] >= 10 else
                         ("Ojo: hay costos en líneas facturadas en $ 0 (insumos de servicios u obsequios), así que el margen de cada grupo no es confiable." if vd.sin_cobro() else "")))
                break

    if pedir("generacion") and "Generación" in df and df["Generación"].notna().any():
        g = cl.por_grupo(df[df["Generación"].notna()], "Generación")
        g = g.reindex([x for x in cl.ORDEN_GENERACIONES if x in g.index])
        if len(g) >= 2:
            fig, ax = plt.subplots(figsize=(9, 4.5))
            ax.bar(g.index, g["Venta"].values, color=AZUL)
            ax.set_title("Ventas por generación del cliente", loc="left", fontweight="bold")
            ax.yaxis.set_major_formatter(FuncFormatter(corto))
            ax.spines[["top", "right"]].set_visible(False)
            guardar(fig, salida, "50_generaciones.png", "Ventas por generación", hechos)
    return hechos


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivo")
    ap.add_argument("--salida", default="salidas")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--solo", default="", help="tiempo,ranking,participacion,medio_pago,dia_semana,hora,margen,generacion")
    a = ap.parse_args()
    d = cl.cargar(a.archivo)
    hechos = generar(d, a.salida, a.top, [x.strip() for x in a.solo.split(",") if x.strip()])
    if not hechos:
        print("No se generó ningún gráfico (faltan columnas o datos para lo pedido).")
    for h in hechos:
        print("%s | %s" % (h["ruta"], h["titulo"]))


if __name__ == "__main__":
    main()

"""Tablero rápido: UNA imagen con KPIs, curva por hora, top productos, medios de pago, sucursales y categorías.

Uso: python tablero_rapido.py tablero.json --salida tablero.png
     (tablero.json = la respuesta completa de la herramienta MCP `tablero`, o solo su campo "datos")
Imprime 3 líneas de titular con las cifras del JSON (nada se calcula de cabeza: todo sale de los datos).
"""
import argparse
import json
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

INK, MUTED, GRID = "#1d2733", "#6b7785", "#e6e9ed"
BLUE, GREY, GREEN, RED, AMBER = "#1f6feb", "#c5ccd4", "#1a7f37", "#cf222e", "#d29922"


def pesos(v, corto=True):
    if v is None:
        return "—"
    v = float(v)
    if corto and abs(v) >= 1e6:
        return "$" + f"{v / 1e6:,.1f}".replace(",", "X").replace(".", ",").replace("X", ".") + " M"
    if corto and abs(v) >= 1e3:
        return "$" + f"{v / 1e3:,.0f}".replace(",", ".") + " mil"
    return "$" + f"{v:,.0f}".replace(",", ".")


def pct(v):
    return "—" if v is None else (f"{v:+.1f} %".replace(".", ","))


def flecha(v):
    if v is None:
        return "", MUTED
    return ("▲", GREEN) if v > 0 else ("▼", RED) if v < 0 else ("■", MUTED)


def corto(texto, n=28):
    texto = str(texto or "")
    return texto if len(texto) <= n else texto[: n - 1] + "…"


def ejes(ax, titulo):
    ax.set_title(titulo, loc="left", fontsize=11, color=INK, fontweight="bold", pad=8)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=8)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def venta(f):
    """La venta con impuestos de una fila; sin impuestos solo en una respuesta vieja que no la trae."""
    return f.get("venta_total") if f.get("venta_total") is not None else f.get("venta")


def barras(ax, filas, clave, titulo, color=BLUE, n=10):
    filas = [{**f, "venta": venta(f)} for f in filas if venta(f)][:n][::-1]
    ejes(ax, titulo)
    if not filas:
        ax.text(0.5, 0.5, "Sin datos", ha="center", va="center", color=MUTED, transform=ax.transAxes)
        ax.set_yticks([])
        return
    vals = [float(f["venta"]) for f in filas]
    ax.barh([corto(f[clave]) for f in filas], vals, color=color, height=0.62)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: pesos(v)))
    top = max(vals)
    for i, v in enumerate(vals):
        ax.text(v + top * 0.01, i, pesos(v), va="center", fontsize=7.5, color=INK)
    ax.set_xlim(0, top * 1.22)
    ax.tick_params(axis="y", labelsize=8, colors=INK)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("json")
    ap.add_argument("--salida", default="tablero.png")
    a = ap.parse_args()
    with open(a.json, encoding="utf-8") as f:
        raw = json.load(f)
    d = raw.get("datos", raw)
    k, var, per = d["kpis"], d.get("variacion_pct", {}), d["periodo"]
    titulo_periodo = per["desde"] if per["desde"] == per["hasta"] else f"{per['desde']} a {per['hasta']}"
    comp = "mismo día semana anterior" if per.get("dias") == 1 else "periodo anterior"

    razones = [c["en_palabras"] for c in (d.get("comparacion"), d.get("comparacion_ano_anterior")) if c and not c.get("comparable", True)]

    plt.rcParams.update({"font.family": "DejaVu Sans"})
    fig = plt.figure(figsize=(16, 10), dpi=110, facecolor="white")
    gs = fig.add_gridspec(3, 3, height_ratios=[0.55, 1.6, 1.6], hspace=0.55, wspace=0.42,
                          left=0.05, right=0.98, top=0.9 - 0.018 * max(len(razones) - 1, 0), bottom=0.05)
    fig.suptitle(f"Ventas · {titulo_periodo}", x=0.05, ha="left", fontsize=20, fontweight="bold", color=INK)
    full = k.get("venta_total") is not None              # an answer from before the taxes keeps working
    dz = k.get("desglose") or {}
    extras = " + ".join(x for x, key in (("domicilios", "domicilio"), ("propinas", "propina")) if dz.get(key))
    fig.text(0.05, 0.925, (f"Con impuestos (antes de impuestos {pesos(k['venta'])}, impuestos {pesos(k.get('impuestos'))})"
                           + (f"; total neto con {extras}: {pesos(dz['total_neto'])}" if extras else "") if full else "Sin impuestos")
             + f", netas de devoluciones · comparado con {comp} y con el año anterior", fontsize=10, color=MUTED)

    for i, razon in enumerate(razones):
        fig.text(0.05, 0.906 - 0.018 * i, razon, fontsize=9, color=AMBER)

    # KPI cards
    cards = [("Venta con impuestos" if full else "Venta sin impuestos", pesos(k["venta_total"] if full else k["venta"]), var.get("venta_total" if full else "venta")), ("Documentos", f"{k['documentos']:,}".replace(",", "."), var.get("documentos")),
             ("Ticket con impuestos" if full else "Ticket sin impuestos", pesos(k["ticket_total"] if full else k["ticket"], corto=False), var.get("ticket_total" if full else "ticket")),
             ("vs. año anterior", pct(var.get("venta_total_vs_ano_anterior" if full else "venta_vs_ano_anterior")), None)]
    if k.get("margen_pct") is not None:
        cards.insert(3, ("Margen", f"{k['margen_pct']:.1f} %".replace(".", ","), None))
    sub = gs[0, :].subgridspec(1, len(cards), wspace=0.15)
    for i, (nombre, valor, v) in enumerate(cards):
        ax = fig.add_subplot(sub[0, i])
        ax.axis("off")
        ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes, color="#f4f6f8", zorder=0))
        ax.text(0.06, 0.72, nombre, fontsize=10, color=MUTED, transform=ax.transAxes)
        ax.text(0.06, 0.28, valor, fontsize=19, fontweight="bold", color=INK, transform=ax.transAxes)
        sym, col = flecha(v)
        if v is not None:
            ax.text(0.94, 0.30, f"{sym} {pct(v)}", fontsize=11, color=col, ha="right", transform=ax.transAxes, fontweight="bold")

    # hourly curve
    ax = fig.add_subplot(gs[1, :2])
    ejes(ax, "Venta por hora")
    horas = d.get("por_hora") or []
    if horas:
        h = [x["hora"] for x in horas]
        ax.fill_between(h, [x["actual"] for x in horas], color=BLUE, alpha=0.12)
        ax.plot(h, [x["actual"] for x in horas], color=BLUE, linewidth=2.4, marker="o", markersize=4, label=titulo_periodo)
        ax.plot(h, [x["anterior"] for x in horas], color=GREY, linewidth=2, linestyle="--", label=comp)
        ax.set_xticks(range(min(h), max(h) + 1))
        ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: pesos(v)))
        ax.grid(axis="y", color=GRID)
        ax.grid(axis="x", visible=False)
        ax.legend(frameon=False, fontsize=9, loc="upper left")
        pico = max(horas, key=lambda x: x["actual"])
        ax.annotate(f"pico {pico['hora']}:00 · {pesos(pico['actual'])}", (pico["hora"], pico["actual"]),
                    xytext=(10, 10), textcoords="offset points", fontsize=9, color=INK)

    # payment methods (donut)
    ax = fig.add_subplot(gs[1, 2])
    pagos = [{**p, "venta": venta(p)} for p in (d.get("medios_pago") or []) if venta(p)][:6]
    ax.set_title("Medios de pago", loc="left", fontsize=11, color=INK, fontweight="bold", pad=8)
    if pagos:
        colores = [BLUE, "#54aeff", "#8250df", AMBER, GREEN, GREY]
        total = sum(float(p["venta"]) for p in pagos)
        ax.pie([float(p["venta"]) for p in pagos], colors=colores[: len(pagos)], startangle=90, counterclock=False,
               wedgeprops={"width": 0.38, "edgecolor": "white"})
        ax.text(0, 0, pesos(total), ha="center", va="center", fontsize=12, fontweight="bold", color=INK)
        ax.legend([f"{corto(p['medio'], 18)} {float(p['venta']) / total:.0%}" for p in pagos], loc="center left",
                  bbox_to_anchor=(0.92, 0.5), frameon=False, fontsize=8.5)
    else:
        ax.axis("off")

    barras(fig.add_subplot(gs[2, 0]), d.get("top_productos") or [], "producto", "Top 10 productos")
    sucs = d.get("sucursales") or []
    if len(sucs) > 1:
        barras(fig.add_subplot(gs[2, 1]), sucs, "sucursal", "Por sucursal", color="#8250df")
    else:
        barras(fig.add_subplot(gs[2, 1]), d.get("categorias") or [], "categoria", "Por categoría", color="#8250df")
    ax = fig.add_subplot(gs[2, 2])
    ax.axis("off")
    al = d.get("alertas") or {}
    ax.set_title("Ojo con esto", loc="left", fontsize=11, color=INK, fontweight="bold", pad=8)
    lineas = []
    if al.get("productos_bajo_costo"):
        lineas.append((RED, f"{al['productos_bajo_costo']} productos vendidos bajo costo", f"pérdida {pesos(al.get('perdida_bajo_costo'))}"))
    if al.get("devoluciones"):
        lineas.append((AMBER, "Devoluciones del periodo", pesos(al["devoluciones"])))
    if var.get("documentos") is not None and var["documentos"] < -10:
        lineas.append((AMBER, "Menos documentos que la comparación", pct(var["documentos"])))
    if not lineas:
        lineas.append((GREEN, "Sin alertas en el periodo", ""))
    for i, (col, t, v) in enumerate(lineas[:4]):
        y = 0.82 - i * 0.22
        ax.add_patch(plt.Circle((0.04, y + 0.03), 0.025, color=col, transform=ax.transAxes))
        ax.text(0.1, y + 0.05, t, fontsize=10, color=INK, transform=ax.transAxes)
        ax.text(0.1, y - 0.06, v, fontsize=9, color=MUTED, transform=ax.transAxes)

    os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
    fig.savefig(a.salida, facecolor="white")

    # 3 headline lines, straight from the data
    T = "venta_total" if full else "venta"
    sym, _ = flecha(var.get(T))
    top = (d.get("top_productos") or [{}])[0]
    pico = max(horas, key=lambda x: x["actual"]) if horas else None
    # a variation that did not come is not printed as an empty dash: the reason of the answer is said instead
    contra = [f"{s}{pct(v)} vs {n}" for s, v, n in ((f"{sym} " if sym else "", var.get(T), comp), ("", var.get(T + "_vs_ano_anterior"), "año anterior")) if v is not None]
    contra = f" ({'; '.join(contra)})" if contra else ""
    contra += "".join(f". {r.rstrip('.')}" for r in razones)
    print(f"TITULAR 1: Venta con impuestos {pesos(k[T])}, sin impuestos {pesos(k['venta'])}{contra}"
          + (f"; total neto con domicilios y propinas {pesos(dz['total_neto'])}" if extras else "") if full else
          f"TITULAR 1: Venta sin impuestos {pesos(k[T])}{contra}")
    docs = f"{k['documentos']:,}".replace(",", ".")
    tk = "ticket_total" if full else "ticket"
    print(f"TITULAR 2: {docs} documentos, ticket {pesos(k[tk], corto=False)}" + (f" ({pct(var[tk])})" if var.get(tk) is not None else ""))
    print("TITULAR 3: " + (f"Producto líder {top.get('producto')} ({pesos(top.get('venta'))})" if top else "Sin productos")
          + (f"; hora pico {pico['hora']}:00" if pico else ""))
    print(f"IMAGEN: {os.path.abspath(a.salida)}")


if __name__ == "__main__":
    sys.exit(main())

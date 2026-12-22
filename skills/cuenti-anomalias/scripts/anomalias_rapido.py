"""Tablero de anomalías en UNA imagen: casos e impacto, impacto por tipo, top 10 y dispersión observado vs. esperado.

Uso: python anomalias_rapido.py anomalias.json --salida anomalias.png
     (anomalias.json = la respuesta de la herramienta MCP `anomalias`, o su campo "datos")
Imprime 3 titulares con cifras del JSON (nada se calcula de cabeza).
"""
import argparse
import json
import math
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

INK, MUTED, GRID = "#1d2733", "#6b7785", "#e6e9ed"
SEV = {"critica": "#cf222e", "alta": "#d29922", "media": "#8c959f"}
SENTIDOS = (("cobrado_de_menos", "cobrado de menos"), ("cobrado_de_mas", "cobrado de más"), ("venta_bajo_costo", "vendido bajo el costo"),
            ("costos_y_cantidades", "costos y cantidades por revisar"))       # nunca se suman entre sí
NOMBRES = {"precio_venta": "Precio de venta", "precio_lista": "Precio de lista", "costo_compra": "Costo de compra",
           "costo_salto": "Salto de costo", "margen": "Venta bajo costo", "descuento": "Descuento", "cantidad": "Cantidad"}


def pesos(v):
    v = float(v or 0)
    if abs(v) >= 1e9:
        return "$" + f"{v / 1e9:,.1f}".replace(".", ",") + " mil M"
    if abs(v) >= 1e6:
        return "$" + f"{v / 1e6:,.1f}".replace(".", ",") + " M"
    if abs(v) >= 1e3:
        return "$" + f"{v / 1e3:,.0f}".replace(",", ".") + " mil"
    return "$" + f"{v:,.0f}".replace(",", ".")


def corto(t, n=30):
    t = str(t or "")
    return t if len(t) <= n else t[: n - 1] + "…"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("json")
    ap.add_argument("--salida", default="anomalias.png")
    a = ap.parse_args()
    raw = json.load(open(a.json, encoding="utf-8"))
    d = raw.get("datos", raw)
    per = raw.get("periodo", {})
    resumen, top = d.get("resumen") or [], d.get("principales") or []
    casos = sum(r["casos"] for r in resumen)
    criticas = sum(r["casos"] for r in resumen if r["severidad"] == "critica")
    sentidos = d.get("totales_por_sentido") or {}
    impacto = " · ".join(f"{n} {pesos(sentidos[k]['monto'])}" for k, n in SENTIDOS if (sentidos.get(k) or {}).get("monto")) or pesos(d.get("impacto_total"))

    fig = plt.figure(figsize=(16, 10), dpi=110, facecolor="white")
    gs = fig.add_gridspec(2, 2, height_ratios=[1, 1.35], hspace=0.38, wspace=0.28, left=0.06, right=0.98, top=0.88, bottom=0.06)
    titulo = f"Anomalías · {per.get('desde', '')} a {per.get('hasta', '')}" if per else "Anomalías"
    fig.suptitle(titulo, x=0.06, ha="left", fontsize=20, fontweight="bold", color=INK)
    fig.text(0.06, 0.905, f"{casos} casos · {criticas} críticos · {impacto} · ordenadas por puntaje",
             fontsize=11, color=MUTED)

    # impact by kind, stacked by severity
    ax = fig.add_subplot(gs[0, 0])
    kinds = sorted({r["tipo"] for r in resumen}, key=lambda k: -sum(float(r["impacto"] or 0) for r in resumen if r["tipo"] == k))
    left = [0.0] * len(kinds)
    for sev in ("critica", "alta", "media"):
        vals = [sum(float(r["impacto"] or 0) for r in resumen if r["tipo"] == k and r["severidad"] == sev) for k in kinds]
        ax.barh([NOMBRES.get(k, k) for k in kinds], vals, left=left, color=SEV[sev], label=sev.capitalize(), height=0.6)
        left = [x + y for x, y in zip(left, vals)]
    ax.invert_yaxis()
    ax.set_xscale("symlog", linthresh=1e4)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: pesos(v)))
    ax.set_title("Impacto por tipo (escala logarítmica)", loc="left", fontsize=11, fontweight="bold", color=INK)
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)

    # observed vs expected (log-log) with x10 and x0.1 lines
    ax = fig.add_subplot(gs[0, 1])
    pts = [t for t in top if t.get("observado") and t.get("esperado") and float(t["observado"]) > 0 and float(t["esperado"]) > 0]
    if pts:
        # venta bajo costo: lo cobrado es el precio (esperado) y se compara contra el costo (observado)
        pares = [(t["observado"], t["esperado"]) if t.get("tipo") == "margen" else (t["esperado"], t["observado"]) for t in pts]
        xs, ys = [float(x) for x, _ in pares], [float(y) for _, y in pares]
        lo, hi = min(xs + ys) / 3, max(xs + ys) * 3
        for k, ls in ((1, "-"), (10, ":"), (0.1, ":")):
            ax.plot([lo, hi], [lo * k, hi * k], ls, color=GRID if k != 1 else "#c5ccd4", linewidth=1.2)
        ax.scatter(xs, ys, c=[SEV.get(t["severidad"], "#8c959f") for t in pts], s=60, edgecolor="white", zorder=3)
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.text(hi / 1.5, hi / 1.5 * 10 if hi / 1.5 * 10 < hi else hi / 1.2, "×10", color=MUTED, fontsize=8)
        ax.set_xlabel("Esperado (el costo, si se vendió bajo el costo)", color=MUTED)
        ax.set_ylabel("Observado (lo cobrado o pagado)", color=MUTED)
    ax.set_title("Observado vs. esperado (la diagonal es 'normal')", loc="left", fontsize=11, fontweight="bold", color=INK)

    # top 10 table
    ax = fig.add_subplot(gs[1, :])
    ax.axis("off")
    ax.set_title("Casos principales", loc="left", fontsize=11, fontweight="bold", color=INK)
    filas = [[t["severidad"].capitalize(), NOMBRES.get(t["tipo"], t["tipo"]), corto(t.get("producto"), 34), t.get("fecha", ""),
              f"{float(t['veces']):.2f}×" if t.get("veces") is not None else "—", t.get("patron") or "", pesos(t.get("impacto"))]
             for t in top[:10]]
    if filas:
        tb = ax.table(cellText=filas, colLabels=["Severidad", "Tipo", "Producto", "Fecha", "Veces", "Patrón", "Impacto"],
                      loc="upper left", cellLoc="left", colLoc="left", colWidths=[0.09, 0.14, 0.33, 0.1, 0.1, 0.12, 0.12])
        tb.auto_set_font_size(False)
        tb.set_fontsize(10)
        tb.scale(1, 1.8)
        for (r, c), cell in tb.get_celld().items():
            cell.set_edgecolor(GRID)
            if r == 0:
                cell.set_text_props(fontweight="bold", color=INK)
                cell.set_facecolor("#f4f6f8")
            elif c == 0:
                cell.set_text_props(color=SEV.get(top[r - 1]["severidad"], INK), fontweight="bold")
    os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
    fig.savefig(a.salida, facecolor="white")

    print(f"TITULAR 1: {casos} anomalías ({criticas} críticas); impacto por sentido, sin sumar: {impacto}")
    if resumen:
        mayor = max({r['tipo'] for r in resumen}, key=lambda k: sum(float(r["impacto"] or 0) for r in resumen if r["tipo"] == k))
        print(f"TITULAR 2: lo que más pesa: {NOMBRES.get(mayor, mayor)}")
    if top:
        print(f"TITULAR 3: caso principal: {top[0].get('producto')} — {top[0].get('explicacion', '')[:160]}")
    print(f"IMAGEN: {os.path.abspath(a.salida)}")


if __name__ == "__main__":
    main()

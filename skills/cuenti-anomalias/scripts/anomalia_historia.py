"""Historia de un producto alrededor de una anomalía: precio vendido, precio de lista, costo y compras, con banda normal.

Uso: python anomalia_historia.py detalle.json --salida historia.png
     (detalle.json = la respuesta de la herramienta MCP `detalle_anomalia`)
"""
import argparse
import json
import os
from datetime import date

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

INK, MUTED = "#1d2733", "#6b7785"


def pesos(v):
    return "$" + f"{float(v):,.0f}".replace(",", ".")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("json")
    ap.add_argument("--salida", default="historia.png")
    a = ap.parse_args()
    raw = json.load(open(a.json, encoding="utf-8"))
    d = raw.get("datos", raw)
    an, ventas, compras = d["anomalia"], d.get("serie_ventas") or [], d.get("compras") or []
    fig, ax = plt.subplots(figsize=(14, 6.5), dpi=110)
    f = [date.fromisoformat(v["fecha"]) for v in ventas]
    if ventas:
        ax.plot(f, [v["precio"] for v in ventas], color="#1f6feb", linewidth=2, marker="o", markersize=3, label="Precio vendido (mediana del día)")
        if any(v.get("precio_lista") for v in ventas):
            ax.plot(f, [v["precio_lista"] for v in ventas], color="#8250df", linewidth=1.2, linestyle="--", label="Precio de lista")
        if any(v.get("costo") for v in ventas):
            ax.plot(f, [v["costo"] for v in ventas], color="#d29922", linewidth=1.5, label="Costo en la venta")
    if compras:
        ax.scatter([date.fromisoformat(c["fecha"]) for c in compras], [c["costo_unitario"] for c in compras], color="#1a7f37",
                   s=45, zorder=4, label="Compras (costo unitario)")
    if an.get("expected"):
        e = float(an["expected"])
        ax.axhspan(e * 0.7, e * 1.3, color="#1f6feb", alpha=0.07, label="Banda normal (esperado ± 30 %)")
        ax.axhline(e, color="#1f6feb", alpha=0.35, linewidth=1)
    fecha = date.fromisoformat(an["event_date"])
    ax.axvline(fecha, color="#cf222e", linestyle=":", linewidth=1.5)
    if an.get("observed"):
        ax.scatter([fecha], [float(an["observed"])], color="#cf222e", s=140, zorder=5, marker="X", label="Anomalía")
    vals = [float(x) for x in ([v["precio"] for v in ventas] + [c["costo_unitario"] for c in compras] + [an.get("observed") or 0, an.get("expected") or 0]) if x]
    if vals and max(vals) / max(min(vals), 1e-9) > 20:
        ax.set_yscale("log")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: pesos(v)))
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#e6e9ed")
    ax.set_title(f"{an.get('producto') or 'Producto ' + str(an.get('product_id'))} · sucursal {an.get('branch_id')}", loc="left",
                 fontsize=15, fontweight="bold", color=INK)
    fig.text(0.125, 0.905, (an.get("explanation") or "")[:170], fontsize=9.5, color=MUTED)
    ax.legend(frameon=False, fontsize=8.5, loc="best")
    os.makedirs(os.path.dirname(os.path.abspath(a.salida)), exist_ok=True)
    fig.savefig(a.salida, facecolor="white", bbox_inches="tight")
    print(f"IMAGEN: {os.path.abspath(a.salida)}")


if __name__ == "__main__":
    main()

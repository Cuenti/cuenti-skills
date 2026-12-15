"""Interactive dashboard (HTML) from the MCP's `tablero` answers: one file, period buttons, hover on every chart.

  python scripts/tablero_interactivo.py ayer.json 7dias.json mes.json [...] --salida tablero.html
         [--empresa "1234 (Tienda Ejemplo, ...)"] [--sucursal "todas"] [--inicial ayer]

Each JSON is the complete answer of `tablero` for one period (as returned by the MCP). No figure is computed here: the
page only shows what the MCP already calculated. The HTML loads Chart.js from cdnjs and works as a claude.ai artifact
or opened in a browser.
"""
import argparse
import datetime as dt
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def build(answers: list[dict], empresa: str | None, sucursal: str | None, inicial: str | None) -> str:
    periods = {}
    for a in answers:
        datos = a.get("datos", a)
        key = (datos.get("periodo") or {}).get("nombre") or f"periodo_{len(periods) + 1}"
        periods[key] = datos
    if not periods:
        raise SystemExit("no hay respuestas de tablero")
    last = max((p["periodo"]["hasta"] for p in periods.values() if p.get("periodo")), default=None)
    data = {"empresa": empresa or (f"Empresa {answers[0].get('empresa')}" if answers[0].get("empresa") else ""),
            "sucursal": sucursal, "inicial": inicial or next(iter(periods)), "generado": last,
            "nota": "Cifras del MCP de Cuenti: venta neta sin impuestos, sin anulados; la comparación es contra el periodo"
                    " anterior equivalente. Pasa el mouse por las barras para ver los valores.",
            "periodos": periods}
    template = open(os.path.join(HERE, "tablero_interactivo.html"), encoding="utf-8").read()
    payload = json.dumps(data, ensure_ascii=False, default=str).replace("</", "<\\/")      # safe inside <script>
    return template.replace("__DATOS__", payload)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archivos", nargs="+")
    ap.add_argument("--salida", default="tablero.html")
    ap.add_argument("--empresa")
    ap.add_argument("--sucursal")
    ap.add_argument("--inicial")
    a = ap.parse_args()
    answers = [json.load(open(f, encoding="utf-8")) for f in a.archivos]
    html = build(answers, a.empresa, a.sucursal, a.inicial)
    with open(a.salida, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"tablero interactivo: {a.salida} ({len(html) // 1024} KB, {len(answers)} periodo(s))")


if __name__ == "__main__":
    sys.exit(main())

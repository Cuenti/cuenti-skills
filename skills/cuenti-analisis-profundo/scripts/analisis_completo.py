"""Análisis completo del Excel de Cuenti: gráficos, hallazgos, informe detallado (Markdown y HTML) y un Excel de análisis sofisticado.

Uso: python analisis_completo.py archivo.xlsx [parte2.xlsx ...] --salida salidas [--top 15]
(varios archivos = las partes de un periodo largo; se unen en un solo análisis)
--bloques (solo el CSV del servidor): lee el detalle por bloques, con memoria fija sin importar el largo del periodo.
Genera en la carpeta de salida: graficos/*.png, Analisis_<empresa>_<fecha>.xlsx, informe_detallado.md, informe_detallado.html y hallazgos.json.
"""
import argparse
import datetime
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analisis_cuenti as an  # noqa: E402
import cuenti_lib as cl  # noqa: E402
import excel_cuenti as ex  # noqa: E402
import graficos_cuenti as gb  # noqa: E402
import graficos_extra as ge  # noqa: E402
import informe_cuenti as inf  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivo", nargs="+")
    ap.add_argument("--salida", default="salidas")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--bloques", action="store_true")
    a = ap.parse_args()
    if a.bloques:
        import vista
        d = vista.cargar_bloques(a.archivo[0])
    else:
        d = cl.cargar_varios(a.archivo)
    A = an.analizar(d, a.top)
    os.makedirs(a.salida, exist_ok=True)
    carpeta_g = os.path.join(a.salida, "graficos")
    graficos = gb.generar(d, carpeta_g, min(a.top, 10)) + ge.generar_extra(A, carpeta_g)
    empresa = re.sub(r"[^A-Za-z0-9]+", "_", d.contexto.get("Empresa", "") or "Cuenti").strip("_") or "Cuenti"
    ruta_xlsx = os.path.join(a.salida, "Analisis_%s_%s.xlsx" % (empresa, datetime.date.today().strftime("%Y%m%d")))
    hojas = ex.construir(A, ruta_xlsx, a.top)
    ruta_md, ruta_html = inf.escribir(A, graficos, a.salida)
    with open(os.path.join(a.salida, "hallazgos.json"), "w", encoding="utf-8") as f:
        json.dump(A["hallazgos"], f, ensure_ascii=False, indent=2, default=float)

    if A.get("avisos"):
        print("== AVISOS DE CALIDAD (díselos al usuario antes de las cifras) ==")
        for aviso in A["avisos"]:
            print("- " + aviso)
        print()
    print("== ARCHIVOS GENERADOS (entrégalos al usuario) ==")
    print("- Excel de análisis (%d hojas: %s): %s" % (len(hojas) + 1, ", ".join(["Portada"] + hojas), ruta_xlsx))
    print("- Informe detallado: %s y %s (con los gráficos incluidos)" % (ruta_md, ruta_html))
    print("- Gráficos (%d): carpeta %s" % (len(graficos), carpeta_g))
    for g in graficos:
        print("  · %s | %s%s" % (os.path.basename(g["ruta"]), g["titulo"], (" — " + g["lectura"]) if g.get("lectura") else ""))
    for tipo, etiqueta in (("logro", "MÚSICA PARA TUS OÍDOS (logros)"), ("oportunidad", "OPORTUNIDADES"), ("alerta", "ALERTAS")):
        hs = an.hallazgos_por_tipo(A, tipo)
        print("\n== %s (%d) ==" % (etiqueta, len(hs)))
        for i, h in enumerate(hs, 1):
            print("%d. %s — %s → %s" % (i, h["titulo"], h["detalle"], h["accion"]))


if __name__ == "__main__":
    main()

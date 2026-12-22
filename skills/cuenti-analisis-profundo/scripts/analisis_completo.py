"""Análisis completo del Excel de Cuenti: gráficos, hallazgos, informe detallado (Markdown y HTML) y un Excel de análisis sofisticado.

Uso: python analisis_completo.py archivo.xlsx [parte2.xlsx ...] --salida salidas [--top 15]
(varios archivos = las partes de un periodo largo; se unen en un solo análisis)
--bloques (solo el CSV del servidor): lee el detalle por bloques, con memoria fija sin importar el largo del periodo.
--paralelo MB (Linux): dibuja los gráficos en dos procesos hijos mientras arma el Excel, si caben bajo MB de memoria.
--esperar: lee primero la ruta del archivo por la entrada estándar (el servidor arranca el proceso mientras lo escribe).
Genera en la carpeta de salida: graficos/*.png, Analisis_<empresa>_<fecha>.xlsx, informe_detallado.md, informe_detallado.html y hallazgos.json.
"""
import argparse
import datetime
import gc
import json
import os
import re
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analisis_cuenti as an  # noqa: E402
import cuenti_lib as cl  # noqa: E402
import excel_cuenti as ex  # noqa: E402
import graficos_cuenti as gb  # noqa: E402
import graficos_extra as ge  # noqa: E402
import informe_cuenti as inf  # noqa: E402


# Memoria que suma cada proceso hijo de los gráficos (privada: el resto lo comparte con este) y lo que crece este
# proceso mientras arma el Excel. Medido el 2026-12-20 en AWS con 12 000 a 50 000 líneas: 48 a 52 MB por hijo y 26 MB.
MB_POR_HIJO = float(os.environ.get("CUBO_ANALYSIS_MB_HIJO", "55"))
MB_EXCEL = float(os.environ.get("CUBO_ANALYSIS_MB_EXCEL", "30"))


def _rss_mb():
    try:
        with open("/proc/self/status") as f:
            for linea in f:
                if linea.startswith("VmRSS:"):
                    return int(linea.split()[1]) / 1024
    except OSError:
        pass
    return None


def _en_hijo(trabajo, ruta):
    """Corre trabajo() en un proceso hijo (fork: comparte la memoria del padre sin copiarla) y guarda su resultado en ruta."""
    sys.stdout.flush()
    sys.stderr.flush()
    pid = os.fork()
    if pid:
        return pid
    codigo = 1
    try:
        try:
            resultado = trabajo()
        except BaseException as exc:  # noqa: BLE001  (el padre lo vuelve a lanzar con el mismo mensaje)
            resultado = {"error": str(exc) or type(exc).__name__}
            if not isinstance(exc, SystemExit):
                import traceback
                traceback.print_exc()
        with open(ruta, "w", encoding="utf-8") as f:
            json.dump(resultado, f, ensure_ascii=False)
        codigo = 0
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        os._exit(codigo)


def _esperar_hijo(pid, ruta):
    _, estado = os.waitpid(pid, 0)
    if os.waitstatus_to_exitcode(estado) != 0:
        raise SystemExit("Falló el dibujo de los gráficos (proceso hijo, código %s)." % os.waitstatus_to_exitcode(estado))
    with open(ruta, encoding="utf-8") as f:
        resultado = json.load(f)
    os.remove(ruta)
    if isinstance(resultado, dict):
        raise SystemExit(resultado["error"])
    return resultado


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivo", nargs="*")
    ap.add_argument("--salida", default="salidas")
    ap.add_argument("--top", type=int, default=15)
    ap.add_argument("--bloques", action="store_true")
    ap.add_argument("--paralelo", type=float, default=0)
    ap.add_argument("--esperar", action="store_true")
    a = ap.parse_args()
    if a.esperar:
        a.archivo = [sys.stdin.readline().strip()]
    if not a.archivo or not a.archivo[0]:
        ap.error("falta el archivo")
    if a.bloques:
        import vista
        d = vista.cargar_bloques(a.archivo[0])
    else:
        d = cl.cargar_varios(a.archivo)
    A = an.analizar(d, a.top)
    gc.freeze()      # los datos ya no cambian: el recolector que corre tras cada gráfico deja de recorrerlos (~20 % del dibujo)
    os.makedirs(a.salida, exist_ok=True)
    carpeta_g = os.path.join(a.salida, "graficos")
    basicos = lambda: gb.generar(d, carpeta_g, min(a.top, 10))  # noqa: E731
    extra = lambda: ge.generar_extra(A, carpeta_g)  # noqa: E731
    # Gráficos en procesos hijos mientras este arma el Excel, según quepan bajo el tope de memoria: con dos hijos, uno
    # dibuja los básicos y otro los avanzados; con uno, el hijo dibuja los básicos y este los avanzados antes del Excel.
    rss = _rss_mb() if a.paralelo and not a.bloques and hasattr(os, "fork") else None
    n_hijos = 0 if rss is None else 2 if MB_POR_HIJO <= 0 else max(0, min(2, int((a.paralelo - rss - MB_EXCEL) // MB_POR_HIJO)))
    hijos = []
    for i, trabajo in enumerate([basicos, extra][:n_hijos]):
        os.makedirs(carpeta_g, exist_ok=True)
        ruta = os.path.join(a.salida, ".graficos_%d.json" % i)
        hijos.append((_en_hijo(trabajo, ruta), ruta))
    propios = None if n_hijos == 2 else extra() if n_hijos == 1 else basicos() + extra()
    plain = unicodedata.normalize("NFD", d.contexto.get("Empresa", "") or "Cuenti").encode("ascii", "ignore").decode()   # PIÑATA -> PINATA
    empresa = re.sub(r"[^A-Za-z0-9]+", "_", plain).strip("_") or "Cuenti"
    ruta_xlsx = os.path.join(a.salida, "Analisis_%s_%s.xlsx" % (empresa, datetime.date.today().strftime("%Y%m%d")))
    hojas = ex.construir(A, ruta_xlsx, a.top)
    graficos = [g for pid, ruta in hijos for g in _esperar_hijo(pid, ruta)] + (propios or [])   # básicos, luego avanzados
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

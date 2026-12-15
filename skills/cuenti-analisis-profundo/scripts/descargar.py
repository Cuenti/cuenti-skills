"""Descarga el archivo de un enlace de un solo uso del MCP de Cuenti (herramientas exportar_ventas o informe_profundo).

Uso: python descargar.py "<url>" --salida ventas.xlsx
El enlace vence en 10 minutos y sirve UNA vez: si falla con 410, pide uno nuevo a la herramienta.
"""
import argparse
import sys
import urllib.error
import urllib.request


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("url")
    ap.add_argument("--salida", default="ventas_cuenti.xlsx")
    a = ap.parse_args()
    try:
        with urllib.request.urlopen(urllib.request.Request(a.url, headers={"User-Agent": "cuenti-skill"}), timeout=120) as r, \
                open(a.salida, "wb") as f:
            n = 0
            while chunk := r.read(1 << 20):
                f.write(chunk)
                n += len(chunk)
    except urllib.error.HTTPError as e:
        sys.exit(f"No se pudo descargar ({e.code}): {'enlace vencido o ya usado, pide uno nuevo' if e.code == 410 else e.reason}")
    except urllib.error.URLError as e:
        sys.exit(f"Sin acceso a la red ({e.reason}). Usa la herramienta informe_profundo, que hace el análisis en el servidor.")
    print(f"Descargado: {a.salida} ({n:,} bytes)")


if __name__ == "__main__":
    main()

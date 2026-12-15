"""Resumen y verificación del Excel de Cuenti: contexto, control de los datos, mayores por dimensión, calidad y generaciones.

Uso: python resumen_cuenti.py archivo.xlsx [--top 5]
"""
import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cuenti_lib as cl  # noqa: E402

DIMENSIONES = ["Departamento", "Ciudad", "Categoría", "Marca", "Producto", "Medio de pago", "Vendedor", "Cajero", "Tipo de cliente", "Sucursal", "Canal de venta",
               "Tipo de documento", "Estado del pago"]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivo")
    ap.add_argument("--top", type=int, default=5, help="cuántos mayores mostrar por dimensión")
    a = ap.parse_args()
    d = cl.cargar(a.archivo)
    df, m = d.detalle, d.moneda
    ind = cl.indicadores(df)

    print("== CONTEXTO (hoja «Léeme») ==")
    for k, v in d.contexto.items():
        print("- %s: %s" % (k, v))
    if not d.contexto:
        print("- El archivo no tiene hoja «Léeme»; se analiza solo «Detalle».")

    print("\n== ARCHIVO ==")
    print("- Tipo de archivo: %s" % ("una fila por documento (sin productos)" if d.es_documentos else "una fila por línea de factura (con productos)"))
    print("- Filas de «Detalle»: %s" % cl.numero(ind["filas"]))
    if "documentos" in ind:
        print("- Documentos distintos: %s" % cl.numero(ind["documentos"]))
    print("- Columnas: %s" % ", ".join(c for c in df.columns if c not in ("Día", "Mes", "Día de la semana", "Hora", "Generación")))
    if d.resumen is not None:
        print("- Hoja «Resumen»: %s filas" % len(d.resumen))

    print("\n== DATOS DE CONTROL (compárelos con los que dio el usuario) ==")
    print("- T.Neto antes de impuestos (venta): %s" % cl.dinero(ind["venta"], m))
    if "neto" in ind:
        print("- T.Neto (con impuestos): %s" % cl.dinero(ind["neto"], m))
    if "cantidad" in ind:
        print("- Cantidad: %s" % cl.numero(ind["cantidad"], 2))
    if "ticket" in ind:
        print("- Venta promedio por documento: %s" % cl.dinero(ind["ticket"], m))
    if "costo" in ind:
        print("- T.Costo: %s · T.Utilidad: %s (margen %s%%)" % (cl.dinero(ind["costo"], m), cl.dinero(ind["utilidad"], m), cl.numero(ind["margen"], 1)))
    else:
        print("- Sin columnas de costo/utilidad: no se pueden calcular márgenes.")

    if "Fecha" in df and df["Fecha"].notna().any():
        dias = (df["Fecha"].max().normalize() - df["Fecha"].min().normalize()).days + 1
        print("\n== FECHAS ==")
        print("- Primera venta: %s · Última venta: %s (%d días con datos)" % (df["Fecha"].min(), df["Fecha"].max(), dias))
        if dias <= 7:
            print("- Aviso: período corto; no hablar de tendencias ni crecimiento.")

    for dim in DIMENSIONES:
        g = cl.por_grupo(df, dim)
        if g.empty or len(g) < 2:
            continue
        print("\n== MAYORES POR %s (%d grupos) ==" % (dim.upper(), len(g)))
        for nombre, f in g.head(a.top).iterrows():
            extra = " · margen %s%%" % cl.numero(f["Margen %"], 1) if "Margen %" in g.columns and pd.notna(f["Margen %"]) else ""
            print("- %s: %s (%s%% del total)%s" % (nombre, cl.dinero(f["Venta"], m), cl.numero(f["Participación %"], 1), extra))
        if len(g) >= 10:
            print("  Los %d mayores concentran el %s%% de la venta." % (min(10, len(g)), cl.numero(g["Participación %"].head(10).sum(), 1)))

    print("\n== AVISOS DE CALIDAD (díselos al usuario antes de las cifras) ==")
    for aviso in cl.avisos(d):
        print("- " + aviso)
    print("\n== CALIDAD DE LOS DATOS ==")
    vacias = [c for c in df.columns if df[c].isna().all()]
    if vacias:
        print("- Columnas vacías: %s" % ", ".join(vacias))
    for c in ("Departamento", "Ciudad", "Medio de pago", "Categoría", "Marca"):
        if c in df and df[c].isna().any():
            print("- «%s» vacío en %s%% de las filas" % (c, cl.numero(df[c].isna().mean() * 100, 1)))
    if "T.Neto antes de impuestos" in df:
        negativas = int((df["T.Neto antes de impuestos"] < 0).sum())
        if negativas:
            print("- %d filas con venta negativa (devoluciones o ajustes)" % negativas)
    if "T.Utilidad" in df:
        bajo_costo = int(((df["T.Utilidad"] < 0) & (df["T.Neto antes de impuestos"] > 0)).sum()) if "T.Neto antes de impuestos" in df else int((df["T.Utilidad"] < 0).sum())
        if bajo_costo:
            print("- %d filas vendidas bajo el costo (utilidad negativa)" % bajo_costo)
    print("- Filas duplicadas exactas: %d" % int(df.duplicated().sum()))

    if "Generación" in df:
        con = df["Generación"].notna()
        print("\n== VENTAS POR GENERACIÓN (%s%% de las filas tiene fecha de nacimiento válida) ==" % cl.numero(con.mean() * 100, 1))
        g = cl.por_grupo(df[con], "Generación")
        for nombre in [x for x in cl.ORDEN_GENERACIONES if x in g.index]:
            f = g.loc[nombre]
            print("- %s: %s (%s%%)" % (nombre, cl.dinero(f["Venta"], m), cl.numero(f["Participación %"], 1)))
    elif "Fecha de nacimiento" not in df:
        print("\n(No hay «Fecha de nacimiento»: no se puede hacer el informe generacional.)")


if __name__ == "__main__":
    main()

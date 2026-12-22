"""Excel de anomalías: Resumen, una pestaña por tipo (con acción sugerida y columna para marcar) y Metodología.

Uso: python anomalias_excel.py anomalias.json --salida Anomalias.xlsx
     (anomalias.json = respuesta de `anomalias` con estado='todas' y limite alto, p. ej. 200)
"""
import argparse
import json

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

NOMBRES = {"precio_venta": "Precio venta", "precio_lista": "Precio lista", "costo_compra": "Costo compra",
           "costo_salto": "Saltos de costo", "margen": "Venta bajo costo", "descuento": "Descuentos", "cantidad": "Cantidades"}
ACCION = {"precio_venta": "Revisa el documento: ¿precio digitado mal o venta especial?",
          "precio_lista": "Corrige el precio de lista del producto en Cuenti",
          "costo_compra": "Revisa la compra y corrige el costo unitario si fue mal digitado",
          "costo_salto": "Confirma el nuevo costo o corrige la compra que lo cambió",
          "margen": "Revisa el costo del producto (suele venir de una compra mal digitada)",
          "descuento": "Revisa el descuento del documento con quien lo hizo",
          "cantidad": "Confirma la cantidad con el documento físico"}
SENTIDOS = (("cobrado_de_menos", "Cobrado de menos"), ("cobrado_de_mas", "Cobrado de más"), ("venta_bajo_costo", "Vendido bajo el costo"),
            ("costos_y_cantidades", "Costos y cantidades por revisar"))       # nunca se suman entre sí
FILL = {"critica": "FFD6D6", "alta": "FFF1C2", "media": "F2F4F6"}
HEAD = Font(bold=True, color="FFFFFF")
HEAD_FILL = PatternFill("solid", fgColor="1D2733")


def hoja(ws, filas, cols):
    ws.append([c[0] for c in cols])
    for c in ws[1]:
        c.font, c.fill = HEAD, HEAD_FILL
    for f in filas:
        ws.append([c[1](f) for c in cols])
        fill = PatternFill("solid", fgColor=FILL.get(f.get("severidad"), "FFFFFF"))
        ws.cell(ws.max_row, 1).fill = fill
    for i, c in enumerate(cols, 1):
        ws.column_dimensions[get_column_letter(i)].width = c[2]
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("json")
    ap.add_argument("--salida", default="Anomalias.xlsx")
    a = ap.parse_args()
    raw = json.load(open(a.json, encoding="utf-8"))
    d = raw.get("datos", raw)
    top = d.get("principales") or []
    wb = Workbook()
    ws = wb.active
    ws.title = "Resumen"
    ws.append(["Tipo", "Severidad", "Casos", "Impacto estimado ($)"])
    for c in ws[1]:
        c.font, c.fill = HEAD, HEAD_FILL
    for r in d.get("resumen") or []:
        ws.append([NOMBRES.get(r["tipo"], r["tipo"]), r["severidad"], r["casos"], r["impacto"]])
        ws.cell(ws.max_row, 4).number_format = '"$"#,##0'
    ws.append([])
    sentidos = d.get("totales_por_sentido")
    if isinstance(sentidos, dict):
        ws.append(["Impacto por sentido (no se suman)", "", "Casos", "Impacto estimado ($)"])
        for k, nombre in SENTIDOS:
            ws.append([nombre, "", (sentidos.get(k) or {}).get("casos"), (sentidos.get(k) or {}).get("monto")])
            ws.cell(ws.max_row, 4).number_format = '"$"#,##0'
    else:                                    # respuesta guardada de una versión anterior
        ws.append(["Impacto (suma para ordenar, no es pérdida)", "", "", d.get("impacto_total")])
        ws.cell(ws.max_row, 4).number_format = '"$"#,##0'
    for col, w in zip("ABCD", (34, 12, 10, 22)):
        ws.column_dimensions[col].width = w
    cols = [("Severidad", lambda f: f.get("severidad"), 11), ("Id", lambda f: f.get("id"), 8), ("Fecha", lambda f: f.get("fecha"), 11),
            ("Sucursal", lambda f: f.get("sucursal"), 9), ("Producto", lambda f: f.get("producto"), 34),
            ("Documento", lambda f: f.get("documento"), 11), ("Observado", lambda f: f.get("observado"), 13),
            ("Esperado", lambda f: f.get("esperado"), 13), ("Veces", lambda f: f.get("veces"), 8), ("z", lambda f: f.get("z"), 7),
            ("Patrón", lambda f: f.get("patron"), 13), ("Impacto ($)", lambda f: f.get("impacto"), 14),
            ("Explicación", lambda f: f.get("explicacion"), 70), ("Acción sugerida", lambda f: ACCION.get(f.get("tipo"), ""), 45),
            ("Tu decisión", lambda f: "", 16)]
    for tipo, nombre in NOMBRES.items():
        filas = [f for f in top if f.get("tipo") == tipo]
        if not filas:
            continue
        w = wb.create_sheet(nombre[:31])
        # en venta bajo costo lo observado es el costo y lo esperado, el precio: se dicen por su nombre
        nombres = {"Observado": "Costo unitario", "Esperado": "Precio cobrado (sin impuestos)", "Impacto ($)": "Pérdida ($)"} if tipo == "margen" else {}
        hoja(w, filas, [(nombres.get(t, t), f, a) for t, f, a in cols])
        dv = DataValidation(type="list", formula1='"Descartar,Confirmar,Corregido"', allow_blank=True)
        w.add_data_validation(dv)
        dv.add(f"O2:O{len(filas) + 1}")
        for row in w.iter_rows(min_row=2, min_col=13, max_col=14):
            for c in row:
                c.alignment = Alignment(wrap_text=True, vertical="top")
    m = wb.create_sheet("Metodología")
    for linea in (
        "Cálculo nocturno en el servidor de Cuenti (método anom-1.0); este Excel solo presenta los resultados.",
        "Precio y costo por unidad base, comparados con la mediana de las últimas 30 ventas o compras del producto en la sucursal.",
        "z robusto = 0,6745 × (ln observado − mediana) / MAD (mínimo 0,03). Se marca si |z| ≥ 3,5 y la diferencia es ≥ 30 %.",
        "Patrones de digitación: razón ≈ 10, 100, 0,1… (cero de más/menos, coma corrida) o ≈ equivalencia de la presentación.",
        "Un precio nuevo que se repite 3 veces en 2 días es un cambio de precio legítimo, salvo si es un patrón ×10.",
        "Impacto en pesos = diferencia × unidades (precio) o × (unidades + existencias) (costo). Puntaje = z × log(impacto).",
        "En 'Tu decisión' marca Descartar / Confirmar / Corregido y díselo al asistente para que lo guarde (marcar_anomalia)."):
        m.append([linea])
    m.column_dimensions["A"].width = 130
    wb.save(a.salida)
    print(f"EXCEL: {a.salida} ({len(top)} casos)")


if __name__ == "__main__":
    main()

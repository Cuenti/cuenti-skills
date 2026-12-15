"""Informe del cierre de caja en HTML (un solo archivo, se abre en el navegador) y en Excel.

Uso: python informe_cierre.py cierre.json --salida carpeta [--clientes]
Genera: Informe_cierre_caja_<N>_<fecha>.html y Informe_cierre_caja_<N>_<fecha>.xlsx. El Excel necesita openpyxl; si no está, se genera solo el HTML y se avisa.
Ambos abren con lo mismo: cuánto dinero se recibió, de dónde viene, qué salió y cómo quedan los descuadres. Los nombres de clientes solo salen con --clientes.
"""
import argparse
import datetime as dt
import html
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cierre_lib as cl  # noqa: E402
from cierre_lib import con_signo, dinero, fmt_fecha, numero  # noqa: E402

AZUL = "265EAB"


def nombre_base(c):
    ident = c.meta.get("id_conciliacio_pago") or c.c.get("id_conciliacio_pago")
    fecha = c.ventana()["fecha_conciliacion"] or dt.datetime.now()
    return "Informe_cierre_caja_%s_%s" % (ident if ident else "sin_numero", fecha.strftime("%Y%m%d"))


def tipo_pago(c, p):
    if p.get("es_base"):
        return "Base de caja"
    if p.get("id_transacion") is not None and p["id_transacion"] in c.facturas:
        return "Venta de este período"
    if c._es_abono(p):
        return "Abono de otro día"
    return "Sin factura" if p.get("id_transacion") is None else "Factura de otro período"


# ======================================================================================== HTML
def esc(x):
    return html.escape("" if x is None else str(x))


def tabla_html(cabeza, filas, clases=None, alinear=None):
    alinear = alinear or []
    h = ["<table><thead><tr>%s</tr></thead><tbody>" % "".join("<th%s>%s</th>" % (' class="der"' if i in alinear else "", esc(t)) for i, t in enumerate(cabeza))]
    for k, f in enumerate(filas):
        cl_ = (clases[k] if clases and k < len(clases) and clases[k] else "")
        h.append("<tr%s>%s</tr>" % (' class="%s"' % cl_ if cl_ else "", "".join("<td%s>%s</td>" % (' class="der"' if i in alinear else "", esc(v)) for i, v in enumerate(f))))
    if not filas:
        h.append('<tr><td colspan="%d" class="vacio">Sin registros</td></tr>' % len(cabeza))
    h.append("</tbody></table>")
    return "".join(h)


def construir_html(c, con_clientes=False):
    d = cl.datos_resumen(c)
    k = c.c
    v = c.ventana()
    ident = c.meta.get("id_conciliacio_pago") or k.get("id_conciliacio_pago")
    color = "aviso" if d["sin_conteo"] else ("ok" if d["cuadra"] and not d["descuadres"] else ("aviso" if d["cuadra"] else "mal"))
    kpis = [("Dinero recibido", dinero(d["recibido"]), "%d pago(s)" % d["n_pagos"], ""),
            ("Salidas de caja", dinero(d["salidas"] + d["recogidas"]), "efectivo %s · recogidas %s" % (dinero(d["salidas"]), dinero(d["recogidas"])), ""),
            ("Efectivo que debía haber", dinero(d["efectivo_esperado"]) if d["efectivo_esperado"] is not None else "—",
             ("contado %s" % dinero(d["efectivo_contado"])) if d["efectivo_contado"] is not None else "sin conteo", ""),
            ("Descuadre (suma neta)", con_signo(d["neto"]), "tolerancia ±%s" % dinero(d["tolerancia"]), "mal" if d["descuadre_general"] else ("aviso" if d["descuadres"] else "ok")),
            ("Por cobrar", dinero(d["por_cobrar"]), "%d factura(s) con saldo (no es dinero recibido)" % d["n_por_cobrar"], "aviso" if d["por_cobrar"] > 1 else "")]
    P = []
    P.append("<!doctype html><html lang='es'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>")
    P.append("<title>Informe del cierre de caja %s</title><style>" % esc(ident or ""))
    P.append("""
:root{--azul:#265eab;--gris:#5f6b7d;--borde:#dfe5ee;--ok:#1e7b4b;--mal:#b3261e;--aviso:#9a6a00}
*{box-sizing:border-box}body{font-family:Segoe UI,Roboto,Helvetica,Arial,sans-serif;margin:0;background:#f4f6fa;color:#1c2430;line-height:1.45}
.pagina{max-width:1100px;margin:0 auto;padding:24px 18px 60px}
header{background:var(--azul);color:#fff;border-radius:12px;padding:20px 24px;margin-bottom:18px}
header h1{margin:0 0 4px;font-size:24px}header p{margin:0;opacity:.9;font-size:14px}
.veredicto{border-radius:12px;padding:16px 20px;margin-bottom:18px;font-size:20px;font-weight:700;border:2px solid}
.veredicto.ok{background:#e8f5ee;color:var(--ok);border-color:var(--ok)}.veredicto.mal{background:#fdeceb;color:var(--mal);border-color:var(--mal)}.veredicto.aviso{background:#fff6e0;color:var(--aviso);border-color:var(--aviso)}
.veredicto small{display:block;font-weight:400;font-size:14px;color:#1c2430;margin-top:4px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px;margin-bottom:18px}
.kpi{background:#fff;border:1px solid var(--borde);border-radius:12px;padding:14px 16px}.kpi .t{font-size:12px;color:var(--gris);text-transform:uppercase;letter-spacing:.04em}
.kpi .v{font-size:24px;font-weight:700;color:var(--azul);margin:4px 0}.kpi .s{font-size:12px;color:var(--gris)}
.kpi.ok .v{color:var(--ok)}.kpi.mal .v{color:var(--mal)}.kpi.aviso .v{color:var(--aviso)}
section{background:#fff;border:1px solid var(--borde);border-radius:12px;padding:16px 20px;margin-bottom:16px}
section h2{margin:0 0 10px;font-size:17px;color:var(--azul)}section h3{margin:14px 0 6px;font-size:14px;color:var(--gris)}
table{border-collapse:collapse;width:100%;font-size:13px}th{background:#eef2f9;text-align:left;padding:7px 9px;border-bottom:1px solid var(--borde);white-space:nowrap}
td{padding:6px 9px;border-bottom:1px solid #eef1f6}.der{text-align:right;font-variant-numeric:tabular-nums}.vacio{color:var(--gris);text-align:center}
tr.mal td{background:#fdeceb}tr.ok td{background:#f1f9f4}tr.aviso td{background:#fff9ea}tr.total td{font-weight:700;border-top:2px solid var(--borde)}
.barra{height:10px;background:#e6ecf5;border-radius:6px;overflow:hidden;min-width:120px}.barra i{display:block;height:100%;background:var(--azul)}
ul{margin:6px 0 0 18px;padding:0}li{margin:3px 0}.nota{color:var(--gris);font-size:12px;margin-top:8px}
.aviso-caja{background:#fff6e0;border-left:4px solid var(--aviso);padding:8px 12px;margin:6px 0;border-radius:6px;font-size:13px}
.tabla-scroll{overflow-x:auto}
@media print{body{background:#fff}.pagina{padding:0}section,.kpi{break-inside:avoid}}
""")
    P.append("</style></head><body><div class='pagina'>")
    P.append("<header><h1>Informe del cierre de caja%s</h1><p>%s · Sucursal %s · Cajero: %s · País: %s</p><p>Pagos del %s al %s · Cerrado el %s (hora de %s)</p></header>" % (
        (" N.º %s" % esc(ident)) if ident else "", esc(k.get("empresa") or "—"), esc(k.get("nombreSucursal") or k.get("id_sucursal") or "—"), esc(c.cajero()), esc(c.pais or "colombia (supuesto)"),
        esc(fmt_fecha(v["fecha_i"])), esc(fmt_fecha(v["fecha_f"])), esc(fmt_fecha(v["fecha_conciliacion"])), esc(c.zona.nombre)))
    sub = ""
    if d["descuadres"]:
        sub = "<small>%s</small>" % esc("; ".join("%s en «%s»: %s" % (x["tipo"].lower(), x["nombre"], dinero(abs(x["diferencia"]))) for x in d["descuadres"]) + ". Suma neta: %s." % con_signo(d["neto"]))
    P.append("<div class='veredicto %s'>%s%s</div>" % (color, esc(d["veredicto"]), sub))
    P.append("<div class='kpis'>%s</div>" % "".join("<div class='kpi %s'><div class='t'>%s</div><div class='v'>%s</div><div class='s'>%s</div></div>" % (esc(cls), esc(t), esc(val), esc(s)) for t, val, s, cls in kpis))
    if c.avisos:
        P.append("<section><h2>Antes de leer las cifras</h2>%s</section>" % "".join("<div class='aviso-caja'>%s</div>" % esc(a) for a in c.avisos))
    # dinero recibido
    filas = [(m["nombre"], dinero(m["valor"]), "%d" % m["pagos"], numero(m["pct"], 0) + "%") for m in d["por_medio"]]
    barras = "".join("<tr><td>%s</td><td><div class='barra'><i style='width:%.0f%%'></i></div></td><td class='der'>%s</td></tr>" % (esc(m["nombre"]), min(100, m["pct"]), esc(dinero(m["valor"]))) for m in d["por_medio"])
    P.append("<section><h2>Dinero recibido: %s</h2><div class='tabla-scroll'><table><tbody>%s</tbody></table></div>" % (esc(dinero(d["recibido"])), barras))
    P.append("<h3>De dónde viene ese dinero</h3>%s" % tabla_html(("Concepto", "Valor"), [(t, dinero(val)) for t, val in d["origen"] if abs(val) > 0.005] + [("Total recibido", dinero(d["recibido"]))],
                                                                  clases=[""] * (len([1 for t, val in d["origen"] if abs(val) > 0.005])) + ["total"], alinear=[1]))
    if d["propina"] or d["domicilio"]:
        P.append("<p class='nota'>La propina (%s) y los domicilios (%s) ya vienen incluidos dentro de los pagos.</p>" % (esc(dinero(d["propina"])), esc(dinero(d["domicilio"]))))
    P.append("</section>")
    # cuadre
    filas, clases = [], []
    for m in c.medios:
        if not (m["sistema"] or m["egresos"] or m["contado"]):
            continue
        dif = m["diferencia"]
        filas.append((m["nombre"], dinero(m["sistema"]), dinero(m["egresos"]), dinero(m["avances"]), dinero(m["esperado"]), dinero(m["contado"]) if m["contado"] is not None else "sin conteo",
                      con_signo(dif) if dif is not None else "—", "—" if m["descuadre"] is None else ("SI" if m["descuadre"] else "NO")))
        clases.append("" if dif is None or abs(dif) < 0.005 else ("mal" if m["descuadre"] else "aviso"))
    P.append("<section><h2>Cuadre por medio de pago</h2><div class='tabla-scroll'>%s</div>" % tabla_html(("Medio de pago", "Sistema", "Salidas", "Recogidas", "Esperado", "Contado", "Diferencia", "¿Descuadre?"), filas, clases, alinear=[1, 2, 3, 4, 5, 6, 7]))
    P.append("<p class='nota'>Diferencia = contado − esperado (positivo sobrante, negativo faltante). En efectivo, esperado = ingresos − recogidas − salidas. Hay descuadre si la diferencia pasa de ±%s." % esc(dinero(d["tolerancia"])))
    if c.efectivo is not None:
        e = c.efectivo
        P.append(" Efectivo esperado: %s − recogidas %s − salidas %s = %s." % (esc(dinero(e["sistema"])), esc(dinero(e["avances"])), esc(dinero(e["egresos"])), esc(dinero(e["esperado"]))))
    P.append("</p></section>")
    # hipótesis
    # movimientos de caja
    if c.egresos or c.recogidas or c.anulaciones:
        P.append("<section><h2>Salidas, recogidas y anulaciones</h2>")
        if c.egresos:
            P.append("<h3>Salidas de efectivo: %s</h3>%s" % (esc(dinero(c.total_salidas)), tabla_html(("Fecha", "Comprobante", "Valor", "Nota"), [(fmt_fecha(p["fecha"]), p.get("n_caja") or "—", dinero(p["valor"]), p.get("nota") or "") for p in c.egresos], alinear=[2])))
        if c.recogidas:
            P.append("<h3>Recogidas: %s</h3>%s" % (esc(dinero(c.total_recogidas)), tabla_html(("Fecha", "Valor", "Nota", "Registró"), [(fmt_fecha(r["fecha"]), dinero(r["valor"]), r.get("nota") or "", r.get("empleado_registro") or r.get("empleado") or "—") for r in c.recogidas], alinear=[1])))
        if c.anulaciones:
            P.append("<h3>Pagos anulados (solo informativo, no restan del cierre): %s</h3>%s" % (esc(dinero(sum(p["valor"] for p in c.anulaciones))), tabla_html(("Fecha", "Factura", "Medio", "Valor"), [(fmt_fecha(p["fecha"]), p.get("nFactura") or "—", p.get("nombre_medio_pago") or "—", dinero(p["valor"])) for p in c.anulaciones], alinear=[3])))
        P.append("</section>")
    # ventas y créditos
    if c.tiene_detalle_ventas and (c.lineas or c.productos):
        pu = c.puente
        puente = [("Ventas del período", dinero(pu["ventas"])), ("− Por cobrar (facturas con saldo)", dinero(pu["por_cobrar"])), ("= Pagos de esas facturas recibidos en el cierre", dinero(pu["pagos_facturas_ventana"])),
                  ("+ Abonos de ventas de otros días", dinero(pu["abonos_otras_ventas"])), ("+ Base de caja", dinero(pu["base"])), ("+ Otros ingresos sin factura", dinero(pu["otros_sin_factura"])), ("= Total recibido", dinero(pu["ingresos"]))]
        P.append("<section><h2>Ventas y créditos</h2><h3>Por qué las ventas y el dinero recibido no coinciden</h3>%s" % tabla_html(("Concepto", "Valor"), puente, clases=["", "", "total", "", "", "", "total"], alinear=[1]))
        if c.creditos_calculados:
            P.append("<h3>Facturas con saldo por cobrar: %s (el cierre guardado dice %s)</h3>%s<p class='nota'>Saldo = valor de la factura − pagos recibidos en este cierre. No incluye pagos hechos en cierres anteriores ni dice quién debe.</p>" % (
                esc(dinero(c.total_creditos_calculado)), esc(dinero(c.total_creditos_guardado)),
                tabla_html(("Factura", "Valor", "Pagado en este cierre", "Saldo"), [(f["nFactura"], dinero(f["venta"]), dinero(f["pagado"]), dinero(f["saldo"])) for f in c.creditos_calculados], alinear=[1, 2, 3])))
        if c.abonos:
            P.append("<h3>Abonos de otros días: %s</h3>" % esc(dinero(c.total_abonos)))
        top = sorted(c.productos, key=lambda x: -float(x.get("tota_neto") or 0))[:10]
        if top:
            P.append("<h3>Productos con más venta</h3>%s" % tabla_html(("Producto", "Categoría", "Valor"), [(str(x.get("nombre_producto") or "—")[:60], x.get("nombre_categoria") or "—", dinero(x.get("tota_neto"))) for x in top], alinear=[2]))
        P.append("</section>")
    # pagos
    cab = ["Fecha", "Factura", "Medio", "Valor", "Tipo", "Banco", "Nota"] + (["Cliente"] if con_clientes else [])
    filas = []
    for p in sorted(c.ingresos, key=lambda x: x["fecha"].timestamp() if x["fecha"] else 0):
        f = [fmt_fecha(p["fecha"]), p.get("nFactura") if p.get("id_transacion") is not None else "—", p.get("nombre_medio_pago") or "—", dinero(p["valor"]), tipo_pago(c, p), p.get("nombre_banco") or "—", (p.get("nota") or "")[:50]]
        if con_clientes:
            f.append(p.get("nombre_cliente") or "—")
        filas.append(f)
    P.append("<section><h2>Pagos recibidos (%d)</h2><div class='tabla-scroll'>%s</div></section>" % (len(filas), tabla_html(cab, filas, alinear=[3])))
    ver = c.verificaciones()
    malas = [x for x in ver if not x["ok"]]
    P.append("<section><h2>Comprobaciones</h2><p>%d de %d datos guardados por el ERP coinciden con lo recalculado desde los pagos.%s</p></section>" % (
        len(ver) - len(malas), len(ver), (" No coinciden: " + esc("; ".join(x["nombre"] for x in malas)) + ".") if malas else ""))
    P.append("<p class='nota'>Informe generado el %s con la skill «Cuenti · Cierre de caja». Las causas de un descuadre son hipótesis: el archivo no trae el reporte del datáfono ni el extracto del banco.</p>" % esc(dt.datetime.now().strftime("%d/%m/%Y %H:%M")))
    P.append("</div></body></html>")
    return "".join(P)


# ======================================================================================== EXCEL
def construir_excel(c, ruta, con_clientes=False):
    from openpyxl import Workbook
    from openpyxl.chart import BarChart, Reference
    from openpyxl.formatting.rule import CellIsRule, FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter

    d = cl.datos_resumen(c)
    k = c.c
    v = c.ventana()
    ident = c.meta.get("id_conciliacio_pago") or k.get("id_conciliacio_pago")
    MONEDA = '"$" #,##0.00;[Red]-"$" #,##0.00'
    F = "Calibri"
    enc_fill = PatternFill("solid", fgColor=AZUL)
    gris = PatternFill("solid", fgColor="EEF2F9")
    fino = Side(style="thin", color="DFE5EE")
    borde = Border(bottom=fino)
    wb = Workbook()

    def titulo(ws, texto, sub=None):
        ws["A1"] = texto
        ws["A1"].font = Font(name=F, size=16, bold=True, color=AZUL)
        if sub:
            ws["A2"] = sub
            ws["A2"].font = Font(name=F, size=10, color="5F6B7D")
        ws.sheet_view.showGridLines = False

    def tabla(ws, fila, cabeza, filas, formatos=None, anchos=None):
        for j, t in enumerate(cabeza, 1):
            cel = ws.cell(row=fila, column=j, value=t)
            cel.font = Font(name=F, bold=True, color="FFFFFF")
            cel.fill = enc_fill
            cel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for i, f in enumerate(filas, fila + 1):
            for j, val in enumerate(f, 1):
                cel = ws.cell(row=i, column=j, value=val)
                cel.font = Font(name=F)
                cel.border = borde
                if formatos and formatos.get(j):
                    cel.number_format = formatos[j]
        if anchos:
            for j, a in enumerate(anchos, 1):
                ws.column_dimensions[get_column_letter(j)].width = a
        return fila + 1, fila + len(filas)

    # ---------------------------------------------------------------- Resumen
    ws = wb.active
    ws.title = "Resumen"
    titulo(ws, "Cierre de caja%s · %s" % ((" N.º %s" % ident) if ident else "", k.get("empresa") or ""),
           "Sucursal %s · Cajero: %s · Pagos del %s al %s · Cerrado el %s (hora de %s)" % (k.get("nombreSucursal") or k.get("id_sucursal") or "—", c.cajero(), fmt_fecha(v["fecha_i"]),
                                                                                       fmt_fecha(v["fecha_f"]), fmt_fecha(v["fecha_conciliacion"]), c.zona.nombre))
    ws.merge_cells("A4:F4")
    ws["A4"] = d["veredicto"]
    color = "9A6A00" if d["sin_conteo"] else ("1E7B4B" if (d["cuadra"] and not d["descuadres"]) else ("9A6A00" if d["cuadra"] else "B3261E"))
    fondo = {"1E7B4B": "E8F5EE", "9A6A00": "FFF6E0", "B3261E": "FDECEB"}[color]
    ws["A4"].font = Font(name=F, size=16, bold=True, color=color)
    ws["A4"].fill = PatternFill("solid", fgColor=fondo)
    ws["A4"].alignment = Alignment(horizontal="left", vertical="center", indent=1)
    ws.row_dimensions[4].height = 30
    kp = [("Dinero recibido", d["recibido"]), ("Salidas de caja (efectivo + recogidas)", d["salidas"] + d["recogidas"]), ("Efectivo que debía haber", d["efectivo_esperado"]),
          ("Efectivo contado", d["efectivo_contado"]), ("Descuadre (suma neta)", d["neto"]), ("Por cobrar (no es dinero recibido)", d["por_cobrar"])]
    for i, (t, val) in enumerate(kp):
        r = 6 + i
        ws.cell(row=r, column=1, value=t).font = Font(name=F, bold=True)
        cel = ws.cell(row=r, column=3, value=val if val is not None else "sin dato")
        cel.number_format = MONEDA
        cel.font = Font(name=F, size=12, bold=True, color=AZUL)
        cel.fill = gris
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
    r = 13
    ws.cell(row=r, column=1, value="Dinero recibido por medio de pago").font = Font(name=F, size=13, bold=True, color=AZUL)
    ini, fin = tabla(ws, r + 1, ("Medio de pago", "Valor", "Pagos", "% del total"), [(m["nombre"], m["valor"], m["pagos"], m["pct"] / 100) for m in d["por_medio"]], {2: MONEDA, 4: "0%"}, (44, 20, 12, 14, 22, 22))
    tr = fin + 1
    ws.cell(row=tr, column=1, value="Total recibido").font = Font(name=F, bold=True)
    ws.cell(row=tr, column=2, value="=SUM(B%d:B%d)" % (ini, fin) if fin >= ini else 0).number_format = MONEDA
    ws.cell(row=tr, column=2).font = Font(name=F, bold=True)
    if fin >= ini:
        graf = BarChart()
        graf.type = "bar"
        graf.title = "Dinero recibido por medio de pago"
        graf.height, graf.width = 7.5, 16
        graf.add_data(Reference(ws, min_col=2, min_row=ini - 1, max_row=fin), titles_from_data=True)
        graf.set_categories(Reference(ws, min_col=1, min_row=ini, max_row=fin))
        graf.legend = None
        ws.add_chart(graf, "H6")
    r = tr + 2
    ws.cell(row=r, column=1, value="De dónde viene ese dinero").font = Font(name=F, size=13, bold=True, color=AZUL)
    o_ini, o_fin = tabla(ws, r + 1, ("Concepto", "Valor"), [(t, val) for t, val in d["origen"]], {2: MONEDA})
    r = o_fin + 2
    ws.cell(row=r, column=1, value="Descuadres").font = Font(name=F, size=13, bold=True, color=AZUL)
    if d["descuadres"]:
        filas = [(x["nombre"], x["tipo"], abs(x["diferencia"]), "SI" if x["fuera"] else "NO (dentro de la tolerancia)") for x in d["descuadres"]]
        d_ini, d_fin = tabla(ws, r + 1, ("Medio de pago", "Tipo", "Valor", "¿Pasa la tolerancia?"), filas, {3: MONEDA})
        ws.conditional_formatting.add("D%d:D%d" % (d_ini, d_fin), FormulaRule(formula=['LEFT(D%d,2)="SI"' % d_ini], fill=PatternFill("solid", bgColor="FDECEB")))
        r = d_fin + 1
        ws.cell(row=r, column=1, value="Suma neta de las diferencias (tolerancia ±%s)" % dinero(d["tolerancia"])).font = Font(name=F, bold=True)
        ws.cell(row=r, column=3, value=d["neto"]).number_format = MONEDA
    else:
        ws.cell(row=r + 1, column=1, value="Ninguno: lo contado coincide con lo esperado en todos los medios.").font = Font(name=F, color="1E7B4B", bold=True)
        r += 1
    if c.avisos:
        r += 2
        ws.cell(row=r, column=1, value="Antes de leer las cifras").font = Font(name=F, size=13, bold=True, color="9A6A00")
        for a in c.avisos:
            r += 1
            ws.cell(row=r, column=1, value="ⓘ " + a).font = Font(name=F, color="5F6B7D")

    # ---------------------------------------------------------------- Cuadre por medio (con fórmulas)
    ws = wb.create_sheet("Cuadre por medio")
    titulo(ws, "Cuadre por medio de pago", "Esperado y diferencia son fórmulas: puedes cambiar el conteo (columna Contado) y se recalculan. Tolerancia: ±%s." % dinero(d["tolerancia"]))
    ws["H2"] = "Tolerancia"
    ws["I2"] = d["tolerancia"]
    ws["I2"].number_format = MONEDA
    cab = ("Medio de pago", "Sistema", "Salidas", "Recogidas", "Esperado", "Contado", "Diferencia", "¿Descuadre?", "Lo que dejó guardado el ERP")
    filas = []
    activos = [m for m in c.medios if m["sistema"] or m["egresos"] or m["contado"]]
    for m in activos:
        filas.append([m["nombre"], m["sistema"], m["egresos"], m["avances"], None, m["contado"], None, None, m["guardado"]["diferencia"]])
    ini, fin = tabla(ws, 4, cab, filas, {2: MONEDA, 3: MONEDA, 4: MONEDA, 5: MONEDA, 6: MONEDA, 7: MONEDA, 9: MONEDA}, (36, 18, 16, 16, 18, 18, 16, 14, 24))
    for i in range(ini, fin + 1):
        ws.cell(row=i, column=5, value="=B%d-C%d-D%d" % (i, i, i)).number_format = MONEDA
        ws.cell(row=i, column=7, value='=IF(ISNUMBER(F%d),F%d-E%d,"")' % (i, i, i)).number_format = MONEDA
        ws.cell(row=i, column=8, value='=IF(ISNUMBER(G%d),IF(ABS(G%d)>$I$2,"SI","NO"),"—")' % (i, i))
        for j in (5, 7, 8):
            ws.cell(row=i, column=j).border = borde
            ws.cell(row=i, column=j).font = Font(name=F)
    if fin >= ini:
        t = fin + 1
        ws.cell(row=t, column=1, value="Total / suma neta").font = Font(name=F, bold=True)
        for j in (2, 3, 4, 5, 6, 7):
            col = get_column_letter(j)
            cel = ws.cell(row=t, column=j, value="=SUM(%s%d:%s%d)" % (col, ini, col, fin))
            cel.number_format = MONEDA
            cel.font = Font(name=F, bold=True)
        ws.cell(row=t, column=8, value='=IF(ABS(G%d)>$I$2,"SI","NO")' % t).font = Font(name=F, bold=True)
        ws.conditional_formatting.add("H%d:H%d" % (ini, t), CellIsRule(operator="equal", formula=['"SI"'], fill=PatternFill("solid", bgColor="FDECEB")))
        ws.conditional_formatting.add("G%d:G%d" % (ini, t), CellIsRule(operator="lessThan", formula=["0"], font=Font(color="B3261E", bold=True)))
        ws.cell(row=t + 2, column=1, value="Diferencia = contado − esperado (positivo sobrante, negativo faltante). En efectivo, esperado = ingresos − recogidas − salidas. La suma neta puede ocultar faltantes y sobrantes que se compensan.").font = Font(name=F, color="5F6B7D")
    ws.freeze_panes = "A5"

    # ---------------------------------------------------------------- Pagos recibidos
    ws = wb.create_sheet("Pagos recibidos")
    titulo(ws, "Pagos recibidos", "%d pago(s) por %s. «Tipo» separa ventas del período, abonos de otros días, base de caja y pagos sin factura." % (len(c.ingresos), dinero(sum(p["valor"] for p in c.ingresos))))
    cab = ["Fecha", "Factura", "Medio de pago", "Valor", "Tipo", "Banco", "Nota"] + (["Cliente"] if con_clientes else [])
    filas = []
    for p in sorted(c.ingresos, key=lambda x: x["fecha"].timestamp() if x["fecha"] else 0):
        f = [p["fecha"].replace(tzinfo=None) if p["fecha"] else None, p.get("nFactura") if p.get("id_transacion") is not None else None, p.get("nombre_medio_pago"), p["valor"], tipo_pago(c, p), p.get("nombre_banco"), p.get("nota")]
        if con_clientes:
            f.append(p.get("nombre_cliente"))
        filas.append(f)
    ini, fin = tabla(ws, 4, cab, filas, {1: "dd/mm/yyyy hh:mm", 4: MONEDA}, (18, 12, 34, 18, 26, 26, 40, 30))
    if fin >= ini:
        ws.auto_filter.ref = "A4:%s%d" % (get_column_letter(len(cab)), fin)
        ws.cell(row=fin + 1, column=3, value="Total").font = Font(name=F, bold=True)
        ws.cell(row=fin + 1, column=4, value="=SUM(D%d:D%d)" % (ini, fin)).number_format = MONEDA
        ws.cell(row=fin + 1, column=4).font = Font(name=F, bold=True)
    ws.freeze_panes = "A5"

    # ---------------------------------------------------------------- Salidas y recogidas
    ws = wb.create_sheet("Salidas y recogidas")
    titulo(ws, "Salidas de efectivo, recogidas y anulaciones", "Las anulaciones son informativas: no restan de ningún total del cierre.")
    r = 4
    for nombre, filas, cab in (("Salidas de efectivo", [(p["fecha"].replace(tzinfo=None) if p["fecha"] else None, p.get("n_caja"), p["valor"], p.get("nota")) for p in c.egresos], ("Fecha", "Comprobante", "Valor", "Nota")),
                               ("Recogidas (efectivo retirado del cajón)", [(x["fecha"].replace(tzinfo=None) if x["fecha"] else None, x["valor"], x.get("nota"), x.get("empleado_registro") or x.get("empleado")) for x in c.recogidas], ("Fecha", "Valor", "Nota", "Registró")),
                               ("Pagos anulados", [(p["fecha"].replace(tzinfo=None) if p["fecha"] else None, p.get("nFactura"), p.get("nombre_medio_pago"), p["valor"]) for p in c.anulaciones], ("Fecha", "Factura", "Medio", "Valor"))):
        ws.cell(row=r, column=1, value=nombre).font = Font(name=F, size=13, bold=True, color=AZUL)
        if filas:
            col_valor = 3 if nombre.startswith("Salidas") else (2 if nombre.startswith("Recogidas") else 4)
            ini, fin = tabla(ws, r + 1, cab, filas, {1: "dd/mm/yyyy hh:mm", col_valor: MONEDA}, (20, 26, 30, 44))
            r = fin + 3
        else:
            ws.cell(row=r + 1, column=1, value="Sin registros").font = Font(name=F, color="5F6B7D")
            r += 3

    # ---------------------------------------------------------------- Ventas y créditos
    ws = wb.create_sheet("Ventas y créditos")
    titulo(ws, "Ventas, créditos y puente hacia el dinero recibido", "Por qué las ventas y el dinero recibido no coinciden.")
    if c.tiene_detalle_ventas and (c.lineas or c.productos):
        pu = c.puente
        ws.cell(row=4, column=1, value="Del total de ventas al dinero recibido").font = Font(name=F, size=13, bold=True, color=AZUL)
        ws["A5"], ws["B5"] = "Ventas del período", pu["ventas"]
        ws["A6"], ws["B6"] = "(−) Por cobrar (facturas con saldo)", pu["por_cobrar"]
        ws["A7"], ws["B7"] = "(=) Pagos de esas facturas recibidos en el cierre", "=B5-B6"
        ws["A8"], ws["B8"] = "(+) Abonos de ventas de otros días", pu["abonos_otras_ventas"]
        ws["A9"], ws["B9"] = "(+) Base de caja", pu["base"]
        ws["A10"], ws["B10"] = "(+) Otros ingresos sin factura", pu["otros_sin_factura"]
        ws["A11"], ws["B11"] = "(=) Total recibido", "=B7+B8+B9+B10"
        for rr in range(5, 12):
            ws.cell(row=rr, column=2).number_format = MONEDA
            ws.cell(row=rr, column=1).font = Font(name=F, bold=rr in (7, 11))
            ws.cell(row=rr, column=2).font = Font(name=F, bold=rr in (7, 11))
        ws["C11"] = "Total recibido según el ERP:"
        ws["D11"] = pu["ingresos"]
        ws["D11"].number_format = MONEDA
        ws.column_dimensions["A"].width = 52
        ws.column_dimensions["B"].width = 20
        ws.column_dimensions["C"].width = 28
        ws.column_dimensions["D"].width = 20
        r = 14
        ws.cell(row=r, column=1, value="Facturas con saldo por cobrar (el cierre guardado dice %s)" % dinero(c.total_creditos_guardado)).font = Font(name=F, size=13, bold=True, color=AZUL)
        ini, fin = tabla(ws, r + 1, ("Factura", "Valor", "Pagado en este cierre", "Saldo"), [(f["nFactura"], f["venta"], f["pagado"], None) for f in c.creditos_calculados], {2: MONEDA, 3: MONEDA, 4: MONEDA})
        for i in range(ini, fin + 1):
            ws.cell(row=i, column=4, value="=B%d-C%d" % (i, i)).number_format = MONEDA
        if fin >= ini:
            ws.cell(row=fin + 1, column=1, value="Total por cobrar").font = Font(name=F, bold=True)
            ws.cell(row=fin + 1, column=4, value="=SUM(D%d:D%d)" % (ini, fin)).number_format = MONEDA
            ws.cell(row=fin + 2, column=1, value="No incluye pagos hechos en cierres anteriores ni dice quién debe.").font = Font(name=F, color="5F6B7D")
        else:
            ws.cell(row=r + 1, column=1, value="Ninguna factura quedó con saldo en este cierre.").font = Font(name=F, color="5F6B7D")
    else:
        ws["A4"] = "Este cierre no trae detalle de ventas."

    # ---------------------------------------------------------------- Productos
    if c.productos:
        ws = wb.create_sheet("Productos")
        titulo(ws, "Productos vendidos en el período", "Total %s" % dinero(c.total_ventas))
        filas = [(str(x.get("nombre_producto") or ""), x.get("nombre_categoria"), x.get("nombre_marca"), float(x.get("cantidad_real") or 0), float(x.get("cantidad") or 0) - float(x.get("cantidad_real") or 0), float(x.get("tota_neto") or 0))
                 for x in sorted(c.productos, key=lambda x: -float(x.get("tota_neto") or 0))]
        ini, fin = tabla(ws, 4, ("Producto", "Categoría", "Marca", "Cantidad", "Devuelto", "Valor"), filas, {4: "#,##0.00", 5: "#,##0.00", 6: MONEDA}, (50, 22, 22, 14, 14, 20))
        if fin >= ini:
            ws.auto_filter.ref = "A4:F%d" % fin
            ws.cell(row=fin + 1, column=5, value="Total").font = Font(name=F, bold=True)
            ws.cell(row=fin + 1, column=6, value="=SUM(F%d:F%d)" % (ini, fin)).number_format = MONEDA
        ws.freeze_panes = "A5"

    # ---------------------------------------------------------------- Comprobaciones
    ws = wb.create_sheet("Avisos y comprobaciones")
    titulo(ws, "Avisos y comprobaciones", "Lo recalculado desde los pagos contra lo que dejó guardado el ERP.")
    r = 4
    ws.cell(row=r, column=1, value="Avisos").font = Font(name=F, size=13, bold=True, color="9A6A00")
    for a in (c.avisos or ["Sin avisos."]):
        r += 1
        ws.cell(row=r, column=1, value="ⓘ " + a).font = Font(name=F)
    r += 2
    ver = c.verificaciones()
    filas = [("✔" if x["ok"] else "✘", x["nombre"], x["recalculado"] if isinstance(x["recalculado"], str) else float(x["recalculado"]), x["guardado"] if isinstance(x["guardado"], str) else float(x["guardado"])) for x in ver]
    ini, fin = tabla(ws, r, ("", "Dato", "Recalculado", "Guardado por el ERP"), filas, {3: MONEDA, 4: MONEDA}, (70, 46, 20, 24))
    if fin >= ini:
        ws.conditional_formatting.add("A%d:A%d" % (ini, fin), CellIsRule(operator="equal", formula=['"✘"'], font=Font(color="B3261E", bold=True)))
    wb.save(ruta)
    return [h.title for h in wb.worksheets]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivo")
    ap.add_argument("--salida", default="salidas")
    ap.add_argument("--clientes", action="store_true", help="incluye los nombres de los clientes de cada pago (datos personales)")
    a = ap.parse_args()
    c = cl.cargar(a.archivo)
    os.makedirs(a.salida, exist_ok=True)
    base = os.path.join(a.salida, nombre_base(c))
    with open(base + ".html", "w", encoding="utf-8") as f:
        f.write(construir_html(c, a.clientes))
    print("== ARCHIVOS GENERADOS (entrégalos al usuario) ==")
    print("- Informe en HTML (se abre en el navegador): %s.html" % base)
    try:
        hojas = construir_excel(c, base + ".xlsx", a.clientes)
        print("- Informe en Excel (%d hojas: %s): %s.xlsx" % (len(hojas), ", ".join(hojas), base))
    except ImportError:
        print("- No se generó el Excel: falta openpyxl (pip install openpyxl). El HTML sí quedó listo.")
    print("\n== RESUMEN CLARO ==")
    for x in cl.resumen_corto(c):
        print(x)


if __name__ == "__main__":
    main()

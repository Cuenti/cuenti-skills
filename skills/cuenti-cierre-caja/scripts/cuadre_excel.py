"""Cuadre de caja en Excel (una hoja «Cuadre») a partir del JSON del cierre de Cuenti.

Uso: python cuadre_excel.py "<archivo.json>" "<salida.xlsx>" [--sin-clientes]

La planilla tiene una columna por cada medio de pago con movimiento, una fila por pago (con el saldo acumulado), las salidas de caja,
el cuadre por medio (contado editable en azul sobre amarillo) y las facturas con saldo por cobrar. Todo son fórmulas de Excel: si el
usuario cambia un contado o un valor, la hoja se recalcula sola. Necesita openpyxl (pip install openpyxl).
Los nombres de empresa, bancos y personas salen únicamente del JSON; el código no trae ninguno.
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cierre_lib as cl  # noqa: E402
from cierre_lib import fmt_fecha  # noqa: E402

ID_CREDITO = 5
NOMBRE_CREDITO = "Credito"
FUENTE = "Arial"
PALETA = ["A8E6B4", "B4C7E7", "FFE699", "B4E0E8", "F4B183", "D5B8EA", "F8CBAD", "C9E4A5", "FFD1DC", "BDD7EE", "E2D1B3", "CFE8E1"]
MONEDA = '$#,##0;-$#,##0;""'
MONEDA_TOTAL = '$#,##0;-$#,##0;"-"'
MONEDA_CENT = '$#,##0.00;-$#,##0.00;"-"'


def _openpyxl():
    try:
        import openpyxl  # noqa: F401
        return openpyxl
    except ImportError:
        raise SystemExit("Falta la biblioteca openpyxl para crear el Excel. Instálala con: pip install openpyxl")


def _num(v):
    return cl._num(v)


def _partes(*xs):
    return " ".join(str(x).strip() for x in xs if x is not None and str(x).strip())


def _lista_formula(valores):
    """'=a+b+c' con los valores dados (entradas del JSON); '=0' si no hay."""
    xs = []
    for v in valores:
        v = round(float(v), 2)
        t = str(int(v)) if v == int(v) else repr(v)
        xs.append("(%s)" % t if v < 0 else t)
    return ("=" + "+".join(xs)) if xs else "=0"


# ------------------------------------------------------------------------------------------------ qué columnas salen
def columnas(c, tiene_credito):
    """Un medio por columna, en el orden de medios_pago, solo si tuvo movimiento. Credito (id 5) sale si hay ventas a crédito."""
    cols = []
    for m in c.medios:
        g = m["guardado"]
        valores = [m["sistema"], m["egresos"], m["avances"], m["contado"], g.get("sistema"), g.get("contado")]
        movimiento = any(abs(_num(v)) > 0.005 for v in valores)
        if movimiento or (m["id"] == ID_CREDITO and tiene_credito):
            cols.append({"id": m["id"], "nombre": m["nombre"], "medio": m})
    if tiene_credito and not any(k["id"] == ID_CREDITO for k in cols):
        pos = next((i for i, k in enumerate(cols) if _num(k["id"]) > ID_CREDITO), len(cols))
        cols.insert(pos, {"id": ID_CREDITO, "nombre": NOMBRE_CREDITO, "medio": None})
    ids = {k["id"] for k in cols}
    nombres = {}
    for p in c.ingresos + c.egresos:
        if p.get("id_medio_pago") not in ids and abs(p["valor"]) > 0.005:
            nombres.setdefault(p.get("id_medio_pago"), p.get("nombre_medio_pago") or "Medio %s" % p.get("id_medio_pago"))
    extras = [i for i in nombres if i not in {m["id"] for m in c.medios}]
    for i in sorted(extras, key=lambda t: (t is None, t)):
        cols.append({"id": i, "nombre": nombres[i], "medio": None, "fuera_de_lista": True})
    for n, k in enumerate(cols):
        k["color"] = PALETA[n % len(PALETA)]
    return cols


# ------------------------------------------------------------------------------------------------ hoja
def generar(c, salida, con_clientes=True):
    """Crea el Excel en `salida`. Devuelve {'salida', 'columnas', 'avisos', 'creditos', 'facturas_con_saldo'}."""
    openpyxl = _openpyxl()
    from openpyxl.comments import Comment
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter as gl
    from openpyxl.worksheet.properties import PageSetupProperties

    avisos = []
    datos = c.c
    creditos = [x for x in (datos.get("detalle_ventas_credito") or []) if isinstance(x, dict)]
    tiene_credito = bool(creditos)
    if not creditos:
        avisos.append("El cierre no trae «detalle_ventas_credito»: no se muestran filas de crédito.")
    if not c.lineas:
        avisos.append("El cierre no trae «ventasAgrupadasDetalle»: no se muestran los productos de los créditos ni las facturas con saldo por cobrar.")
    cols = columnas(c, tiene_credito)
    if any(k.get("fuera_de_lista") for k in cols):
        avisos.append("Hay pagos de medios que no están en la lista de medios del cierre; salen en su columna pero Cuenti no los suma en sus totales.")
    if c.antiguo:
        avisos.append("Cierre antiguo sin «medios_pago»: no trae lo contado por el cajero, así que CONTADO queda vacío.")

    n = len(cols)
    L = 2 + n                      # columna del saldo (A = artículos, B... medios)
    SAL = gl(L)
    ULT = gl(L - 1)                # última columna de medio
    col_de = {k["id"]: i for i, k in enumerate(cols)}

    thin = Side(style="thin", color="999999")
    caja = Border(left=thin, right=thin, top=thin, bottom=thin)
    rojo = PatternFill("solid", fgColor="FF0000")
    gris = PatternFill("solid", fgColor="BFBFBF")
    verde_claro = PatternFill("solid", fgColor="E2EFDA")
    amarillo = PatternFill("solid", fgColor="FFFF00")
    negro = PatternFill("solid", fgColor="262626")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Cuadre"

    def poner(r, j, valor=None, bold=False, size=10, color="000000", italic=False, fill=None, fmt=None, borde=False, align=None, wrap=False, encoger=False):
        cell = ws.cell(r, j)
        if valor is not None:
            cell.value = valor
        cell.font = Font(name=FUENTE, size=size, bold=bold, italic=italic, color=color)
        if fill is not None:
            cell.fill = fill
        if fmt:
            cell.number_format = fmt
        if borde:
            cell.border = caja
        if align or wrap or encoger:
            cell.alignment = Alignment(horizontal=align, vertical="center", wrap_text=wrap, shrink_to_fit=encoger)
        return cell

    def comentario(cell, texto):
        cm = Comment(texto, "Cuadre")
        cm.width, cm.height = 280, 70
        cell.comment = cm

    # --- filas de la tabla principal
    lineas_por_factura = {}
    for l in c.lineas:
        lineas_por_factura.setdefault(str(l.get("nFactura")), []).append(l)

    def nombre_cliente(p):
        return p.get("nombre_cliente") if con_clientes else None

    items = []   # (clave de orden, etiqueta, columna, valor, es_credito, comentario, pago o None)
    for orden, p in enumerate(c.ingresos):
        if p.get("id_medio_pago") not in col_de:
            continue
        nota = (p.get("nota") or "").strip()
        if nota == (p.get("nombre_medio_pago") or "").strip():
            nota = ""
        rc = ("RC#%s" % p["n_caja"]) if p.get("n_caja") else ""
        if p.get("nFactura") is None:
            etiqueta = _partes("ABONO", rc, nombre_cliente(p), ("· " + nota) if nota else "")
        elif c._es_abono(p):
            etiqueta = _partes("ABONO FV #%s" % p["nFactura"], nombre_cliente(p), rc, ("· " + nota) if nota else "")
        else:
            etiqueta = _partes("FV #%s" % p["nFactura"], nombre_cliente(p), rc)
        quien = _partes(p.get("nombre_medio_pago"), "·", fmt_fecha(p["fecha"]))
        items.append(((0, p["fecha"].timestamp()) if p["fecha"] else (1, 0), orden, etiqueta, col_de[p["id_medio_pago"]], round(p["valor"], 2),
                      p.get("id_medio_pago") == ID_CREDITO, quien, p))
    for orden, cr in enumerate(creditos):
        nf = str(cr.get("nFactura"))
        ls = lineas_por_factura.get(nf, [])
        nombres = []
        for l in ls:
            if l.get("nombre_producto") and l["nombre_producto"] not in nombres:
                nombres.append(l["nombre_producto"])
        prod = ", ".join(nombres[:5]) + (" (+%d más)" % (len(nombres) - 5) if len(nombres) > 5 else "")
        f0 = next((l["fecha"] for l in ls if l["fecha"]), None)
        valor = cr.get("total_credito", cr.get("total_deuda", 0))
        items.append(((0, f0.timestamp()) if f0 else (1, 0), 1000 + orden, _partes("FV #%s (CRÉDITO)" % nf, ("· " + prod) if prod else ""),
                      col_de[ID_CREDITO], round(_num(valor), 2), True,
                      "Venta a crédito: no es dinero recibido. El JSON no trae el cliente del crédito; ábrela en Cuenti. " + _partes("Fecha:", fmt_fecha(f0)), None))
    items.sort(key=lambda t: (t[0], t[1]))

    # --- cabecera: se calcula primero para saber dónde empieza la tabla
    H = max(8, n + 3)
    ws.merge_cells("A1:A2")
    poner(1, 1, "TOTAL INGRESO", size=14, color="FFFFFF", fill=negro, align="center")
    ws.merge_cells("A3:A4")
    poner(3, 1, None, size=16, bold=True, fmt='$#,##0', borde=True, align="center")
    ident = datos.get("id_conciliacio_pago") or c.meta.get("id_conciliacio_pago") or ""
    cierre_en = fmt_fecha(c.ventana()["fecha_conciliacion"]) if c.ventana()["fecha_conciliacion"] else ""
    info = _partes(datos.get("empresa"), ("· Cierre N.º %s" % ident) if ident else "", ("· Cajero: %s" % c.cajero()) if c.cajero() != "—" else "",
                   ("· Cerrado %s" % cierre_en) if cierre_en else "")
    poner(5, 1, info, size=9, italic=True, color="595959")

    poner(H, 1, "ARTICULOS", bold=True, color="FFFFFF", fill=PatternFill("solid", fgColor="000000"), borde=True, align="center", wrap=True)
    for i, k in enumerate(cols):
        poner(H, 2 + i, k["nombre"], bold=True, fill=PatternFill("solid", fgColor=k["color"]), borde=True, align="center", wrap=True)
    poner(H, L, "INGRESOS / SALDOS", bold=True, fill=PatternFill("solid", fgColor="70AD47"), borde=True, align="center", wrap=True)
    ancho_max = max([len(k["nombre"]) for k in cols] + [10])
    ws.row_dimensions[H].height = max(30, 15 * math.ceil(ancho_max / 14))

    r = H + 1
    poner(r, 1, "INGRESOS DEL CIERRE", bold=True)
    r += 1
    primera_ing = r
    saldo_prev = None
    celda_pago = {}    # id(pago) -> "C12"

    def fila(etiqueta, i_col, valor, es_rojo, nota, pago=None):
        nonlocal r, saldo_prev
        suma = "SUM(B%d:%s%d)" % (r, ULT, r)
        poner(r, 1, etiqueta, borde=True, fill=rojo if es_rojo else None)
        for j in range(2, L):
            poner(r, j, None, fmt=MONEDA, borde=True, fill=rojo if es_rojo else None)
        v = ws.cell(r, 2 + i_col)
        v.value = valor
        if not es_rojo:
            v.fill = gris
        poner(r, L, ("=%s%d+%s" % (SAL, saldo_prev, suma)) if saldo_prev else "=" + suma, fmt=MONEDA, borde=True, fill=verde_claro)
        comentario(ws.cell(r, 1), nota)
        if pago is not None:
            celda_pago[id(pago)] = "%s%d" % (gl(2 + i_col), r)
        saldo_prev = r
        r += 1

    for _, _, etiqueta, i_col, valor, es_rojo, nota, pago in items:
        fila(etiqueta, i_col, valor, es_rojo, nota, pago)
    if not items:
        poner(r, 1, "Sin ingresos registrados en este cierre", italic=True, color="7F7F7F")
        r += 1
    ultima_ing = r - 1

    # --- salidas de caja
    poner(r, 1, "SALIDAS DE CAJA (EGRESOS)", bold=True, color="C00000")
    if saldo_prev:
        poner(r, L, "=%s%d" % (SAL, saldo_prev), fmt=MONEDA)
        saldo_prev = r
    r += 1
    primera_eg = r
    egresos = [p for p in c.egresos if p.get("id_medio_pago") in col_de]
    for p in sorted(egresos, key=lambda x: (x["fecha"] is None, x["fecha"].timestamp() if x["fecha"] else 0)):
        nota = (p.get("nota") or "").strip()
        etiqueta = _partes("EGRESO", p.get("n_caja"), nombre_cliente(p), ("· paga FC #%s" % p["nFactura"]) if p.get("nFactura") is not None else "",
                           ("· " + nota) if nota else "")
        detalle = _partes(fmt_fecha(p["fecha"]), "·", p.get("nombre_medio_pago"), ("· " + p["nombre_banco"]) if p.get("nombre_banco") else "")
        fila(etiqueta, col_de[p["id_medio_pago"]], -round(p["valor"], 2), False, detalle)
    if not egresos:
        poner(r, 1, "Sin salidas de caja", italic=True, color="7F7F7F")
        r += 1
    ultima_eg = r - 1

    # --- totales por columna
    r += 1
    totales = r
    poner(totales, 1, "TOTALES", bold=True)
    for j in range(2, L):
        col = gl(j)
        poner(totales, j, "=SUM(%s%d:%s%d)+SUM(%s%d:%s%d)" % (col, primera_ing, col, ultima_ing, col, primera_eg, col, ultima_eg),
              bold=True, fmt=MONEDA_TOTAL, borde=True)
    poner(totales, L, ("=%s%d" % (SAL, saldo_prev)) if saldo_prev else 0, bold=True, size=14, fmt=MONEDA_TOTAL, borde=True)

    # --- arriba: total ingreso y mini tabla por medio
    ws["A3"].value = "=SUM(B%d:%s%d)" % (primera_ing, ULT, ultima_ing)
    et, va = max(L - 2, 2), max(L - 2, 2) + 1
    for i, k in enumerate(cols):
        poner(1 + i, et, k["nombre"], bold=True, fill=PatternFill("solid", fgColor=k["color"]), borde=True, encoger=True)
        poner(1 + i, va, "=SUM(%s%d:%s%d)" % (gl(2 + i), primera_ing, gl(2 + i), ultima_ing), fmt='$#,##0', borde=True)
    poner(1 + n, va, "=SUM(%s1:%s%d)" % (gl(va), gl(va), n), bold=True, size=9, fmt='$#,##0', align="right")

    # --- cuadre por medio de pago
    hay_recogidas = abs(c.total_recogidas) > 0.005
    r = totales + 3
    poner(r, 1, "CUADRE POR MEDIO DE PAGO", bold=True, size=12)
    r += 1
    poner(r, 1, "Tolerancia para marcar descuadre (±)", size=9, italic=True, color="404040")
    poner(r, 2, c.tolerancia, color="0000FF", fill=amarillo, fmt='$#,##0.00', borde=True)
    comentario(ws.cell(r, 2), "±$ 500 en Colombia y ±0,5 en otros países. Puedes cambiarla.")
    tolerancia = "$B$%d" % r
    r += 1
    cabecera = ["MEDIO", "INGRESOS", "SALIDAS"] + (["RECOGIDAS"] if hay_recogidas else []) + ["ESPERADO", "CONTADO", "DIFERENCIA"]
    for j, h in enumerate(cabecera):
        poner(r, 1 + j, h, bold=True, color="FFFFFF", fill=negro, borde=True, align="center")
    r += 1
    c_ing, c_sal = 2, 3
    c_rec = 4 if hay_recogidas else None
    c_esp = 5 if hay_recogidas else 4
    c_con, c_dif = c_esp + 1, c_esp + 2
    primera_cuadre = r
    total_creditos = round(sum(_num(x.get("total_credito", x.get("total_deuda", 0))) for x in creditos), 2)
    recogidas_valores = [x["valor"] for x in c.recogidas]
    for i, k in enumerate(cols):
        col = gl(2 + i)
        m = k["medio"]
        poner(r, 1, k["nombre"], bold=True, fill=PatternFill("solid", fgColor=k["color"]), borde=True)
        poner(r, c_ing, "=SUM(%s%d:%s%d)" % (col, primera_ing, col, ultima_ing), fmt=MONEDA_TOTAL, borde=True)
        poner(r, c_sal, '=-SUMIF(%s%d:%s%d,"<0")' % (col, primera_eg, col, ultima_eg), fmt=MONEDA_TOTAL, borde=True)
        if hay_recogidas:
            es_efectivo = k["id"] == cl.ID_EFECTIVO
            cr = poner(r, c_rec, _lista_formula(recogidas_valores) if es_efectivo else 0, fmt=MONEDA_TOTAL, borde=True)
            if es_efectivo:
                comentario(cr, "Efectivo retirado del cajón durante el turno (recogidas). Reduce el efectivo esperado.")
        resta = "-%s%d" % (gl(c_rec), r) if hay_recogidas else ""
        poner(r, c_esp, "=%s%d-%s%d%s" % (gl(c_ing), r, gl(c_sal), r, resta), fmt=MONEDA_TOTAL, borde=True)
        if k["id"] == ID_CREDITO:
            contado, nota = total_creditos, "Los créditos no se cuentan: se toma el total de las ventas a crédito."
        elif m is not None and m["contado"] is not None:
            contado, nota = m["contado"], "Lo que digitó el cajero en Cuenti. Puedes cambiarlo."
        else:
            contado, nota = None, "El cierre no trae lo contado de este medio: escríbelo para ver la diferencia."
        cc = poner(r, c_con, contado, color="0000FF", fill=amarillo, fmt=MONEDA_TOTAL, borde=True)
        comentario(cc, nota)
        if contado is None:
            poner(r, c_dif, '=IF(ISNUMBER(%s%d),%s%d-%s%d,"")' % (gl(c_con), r, gl(c_con), r, gl(c_esp), r), fmt=MONEDA_CENT, borde=True)
        else:
            poner(r, c_dif, "=%s%d-%s%d" % (gl(c_con), r, gl(c_esp), r), fmt=MONEDA_CENT, borde=True)
        r += 1
    ultima_cuadre = r - 1
    poner(r, 1, "TOTAL", bold=True, borde=True)
    for j in range(2, c_dif + 1):
        poner(r, j, "=SUM(%s%d:%s%d)" % (gl(j), primera_cuadre, gl(j), ultima_cuadre), bold=True,
              fmt=MONEDA_CENT if j == c_dif else MONEDA_TOTAL, borde=True)
    rango_dif = "%s%d:%s%d" % (gl(c_dif), primera_cuadre, gl(c_dif), r)
    ws.conditional_formatting.add(rango_dif, FormulaRule(formula=['AND(ISNUMBER(%s%d),ABS(%s%d)>%s)' % (gl(c_dif), primera_cuadre, gl(c_dif), primera_cuadre, tolerancia)],
                                                         fill=PatternFill("solid", bgColor="FF0000", fgColor="FF0000"), font=Font(name=FUENTE, bold=True, color="FFFFFF")))
    r += 2

    # --- facturas con saldo por cobrar
    pendientes = 0
    if c.lineas:
        poner(r, 1, "FACTURAS CON SALDO POR COBRAR", bold=True, size=12)
        r += 1
        for j, h in enumerate(["FACTURA", "VALOR VENTA", "PAGADO AQUÍ", "SALDO", "¿CRÉDITO EN CUENTI?"]):
            poner(r, 1 + j, h, bold=True, color="FFFFFF", fill=negro, borde=True, align="center", wrap=True)
        r += 1
        en_credito = {str(x.get("nFactura")) for x in creditos}
        facts = sorted([f for f in c.facturas.values() if f["saldo"] > 1], key=lambda f: _num(f.get("nFactura")))
        for f in facts:
            nf = str(f.get("nFactura"))
            nombres = []
            for l in f["lineas"]:
                if l.get("nombre_producto") and l["nombre_producto"] not in nombres:
                    nombres.append(l["nombre_producto"])
            es_cr = nf in en_credito
            pagos = [celda_pago[id(p)] for p in f["pagos"] if id(p) in celda_pago]
            poner(r, 1, _partes("FV #%s" % nf, ("· " + ", ".join(nombres[:5])) if nombres else ""), borde=True)
            poner(r, 2, _lista_formula([l["tota_neto"] for l in f["lineas"]]), fmt='$#,##0', borde=True)
            poner(r, 3, ("=" + "+".join(pagos)) if pagos else 0, fmt='$#,##0', borde=True)
            poner(r, 4, "=B%d-C%d" % (r, r), fmt=MONEDA_CENT, borde=True, bold=True)
            poner(r, 5, "SÍ" if es_cr else "NO — revisar", bold=not es_cr, color="000000" if es_cr else "C00000", borde=True, align="center")
            pendientes += 1
            r += 1
        if not pendientes:
            poner(r, 1, "Ninguna factura de este cierre quedó con saldo por cobrar.", italic=True, color="7F7F7F")
            r += 1
        r += 1

    # --- notas al pie
    origen = os.path.basename(c.ruta) if c.ruta else "el JSON del cierre"
    notas = [
        "Cómo leerlo:",
        "• Celdas amarillas (CONTADO): escribe lo que contaste de cada medio. DIFERENCIA = contado − esperado: negativo = faltante, positivo = sobrante.",
        "• La diferencia se marca en rojo cuando pasa la tolerancia (celda amarilla de arriba).",
        "• ESPERADO = ingresos − salidas%s. Si el efectivo esperado da negativo, se registraron salidas sin ingresos que las respalden en este cierre."
        % (" − recogidas en el efectivo" if hay_recogidas else ""),
        "• Fechas en la zona horaria %s. Pasa el mouse sobre cada fila para ver fecha y medio de pago." % c.zona.nombre,
        "• Datos tomados de %s." % origen,
    ]
    if tiene_credito:
        notas.insert(1, "• Credito = ventas a crédito (medio «%s» en Cuenti). Las filas en rojo son créditos: no es dinero recibido." % NOMBRE_CREDITO)
    if c.lineas:
        notas.insert(len(notas) - 2, "• ¿CRÉDITO EN CUENTI? «NO — revisar»: la factura quedó con saldo pero Cuenti no la tiene como crédito en este cierre.")
    notas += ["• Aviso: " + a for a in avisos]
    for t in notas:
        poner(r, 1, t, size=9, bold=t.endswith(":"), color="404040")
        r += 1

    ws.column_dimensions["A"].width = 62
    for j in range(2, L):
        ws.column_dimensions[gl(j)].width = 16
    ws.column_dimensions[SAL].width = 20
    ws.freeze_panes = ws.cell(H + 1, 2)
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    wb.save(salida)
    return {"salida": salida, "columnas": [k["nombre"] for k in cols], "avisos": avisos, "creditos": len(creditos), "facturas_con_saldo": pendientes,
            "total_creditos": total_creditos, "egresos": len(egresos), "ingresos": len([i for i in items if i[7] is not None])}


def ruta_salida(c, salida):
    if os.path.isdir(salida) or not os.path.splitext(salida)[1]:   # una carpeta (o un nombre sin extensión): se crea con el nombre estándar adentro
        os.makedirs(salida, exist_ok=True)
        ident = c.meta.get("id_conciliacio_pago") or c.c.get("id_conciliacio_pago")
        fecha = c.ventana()["fecha_conciliacion"]
        salida = os.path.join(salida, "Cuadre_caja_%s_%s.xlsx" % (ident if ident else "sin_numero", fecha.strftime("%Y%m%d") if fecha else "sin_fecha"))
    elif not salida.lower().endswith(".xlsx"):
        salida = os.path.splitext(salida)[0] + ".xlsx"
    carpeta = os.path.dirname(os.path.abspath(salida))
    os.makedirs(carpeta, exist_ok=True)
    return salida


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("archivo")
    ap.add_argument("salida")
    ap.add_argument("--sin-clientes", action="store_true", help="no escribir nombres de clientes en las etiquetas de las filas")
    a = ap.parse_args()
    _openpyxl()
    c = cl.cargar(a.archivo)
    res = generar(c, ruta_salida(c, a.salida), con_clientes=not a.sin_clientes)
    print("Cuadre de caja creado: %s" % res["salida"])
    print("Columnas: %s" % ", ".join(res["columnas"]))
    print("Filas: %d ingresos (+ %d créditos), %d egresos, %d facturas con saldo por cobrar" % (res["ingresos"], res["creditos"], res["egresos"], res["facturas_con_saldo"]))
    for aviso in res["avisos"]:
        print("AVISO: " + aviso)


if __name__ == "__main__":
    main()

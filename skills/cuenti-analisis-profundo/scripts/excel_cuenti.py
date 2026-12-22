"""Libro de Excel de análisis (sofisticado) a partir del análisis de Cuenti: portada con indicadores, hallazgos, plan de acción, tablas con barras de datos
y mapas de calor, gráficos nativos de Excel, simulador de precios con fórmulas y el detalle. Solo usa openpyxl.
"""
import datetime
from copy import copy
from xml.etree.ElementTree import _escape_cdata

import pandas as pd
from openpyxl import Workbook
from openpyxl.cell._writer import write_cell as _write_cell
from openpyxl.cell.cell import ERROR_CODES, ILLEGAL_CHARACTERS_RE, Cell
from openpyxl.utils.datetime import to_excel
from openpyxl.worksheet import _writer as _ws_writer
from openpyxl.writer import excel as _excel_writer
from openpyxl.chart import BarChart, LineChart, PieChart, Reference
from openpyxl.formatting.rule import CellIsRule, ColorScaleRule, DataBarRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

import analisis_cuenti as an
import cuenti_lib as cl

AZUL, AZUL_CLARO, GRIS = "265EAB", "DCE6F4", "F3F5F8"
COLOR_TIPO = {"logro": ("E3F4EA", "1E7B4B", "🌟 Logro"), "oportunidad": ("FFF4D6", "9A6A00", "💡 Oportunidad"), "alerta": ("FBE3E0", "A12B1E", "⚠️ Alerta")}
FINO = Side(style="thin", color="D5DAE1")
BORDE = Border(left=FINO, right=FINO, top=FINO, bottom=FINO)
FUENTE = "Calibri"


def _fmt(col):
    c = str(col)
    if "%" in c:
        return '0.0"%"'
    if c in ("Líneas", "Documentos", "Facturas juntas", "Hora") or c.startswith("# "):
        return "#,##0"
    if c in ("Lift",):
        return "0.00"
    if c in ("Cantidad",):
        return "#,##0.##"
    if c == "Fecha" or c.startswith("Última"):
        return "dd/mm/yyyy hh:mm"
    return "#,##0"


def _tit(ws, texto, sub=None, ancho=8):
    ws["A1"] = texto
    ws["A1"].font = Font(name=FUENTE, size=18, bold=True, color=AZUL)
    ws.row_dimensions[1].height = 28
    if sub:
        ws["A2"] = sub
        ws["A2"].font = Font(name=FUENTE, size=10, italic=True, color="5F6B7D")
    ws.sheet_view.showGridLines = False


# Escritura rápida de la hoja diferida: el XML de cada celda común (vacía, número, fecha o texto) se arma como texto, en
# vez de un objeto Cell y un elemento XML por celda (el detalle de 41 000 líneas tardaba 25 s en el servidor). Escribe
# exactamente los mismos bytes que openpyxl (lo prueba tests/test_informe_profundo.py); cualquier otro valor (fórmula,
# código de error, booleano, texto largo o con caracteres no válidos) pasa por el camino normal de openpyxl.
ESCRITURA_RAPIDA = True
_INF = float("inf")


class _EscritorDiferido(_ws_writer.WorksheetWriter):
    """Escribe las filas de una hoja «diferida» mientras se guarda el libro, sin guardarlas antes en memoria: openpyxl
    guarda cada celda como un objeto (unos 350 bytes), y el detalle de 60 000 líneas ocupaba unos 500 MB."""

    def rows(self):
        yield from super().rows()
        yield from self.ws._filas_diferidas()

    def write_rows(self):
        if not ESCRITURA_RAPIDA:
            return super().write_rows()
        xf = self.xf.send(True)
        with xf.element("sheetData"):
            for row_idx, row in super().rows():
                self.write_row(xf, row, row_idx)
            self._escribir_diferidas(xf)
        self.xf.send(None)

    def _escribir_diferidas(self, xf):
        ws = self.ws
        wb = ws.parent
        dif = ws._diferida
        letras = [get_column_letter(dif["col"] + j) for j in range(len(dif["cols"]))]
        sid = {}                     # (columna, tipo) -> número de estilo, en el mismo orden en que openpyxl los agrega
        escribir = xf._file
        epoch, iso = wb.epoch, wb.iso_dates
        memo = [{} for _ in letras]  # por columna: texto o fecha -> (tipo, XML, valor); nombres y fechas se repiten mucho
        for i, valores in dif["valores"]():
            if i in ws.row_dimensions:          # fila con alto o formato propio: camino normal
                self.write_row(xf, [c for c, _ in dif["celdas"](i, valores)], i)
                continue
            fila = '%d" s="' % i
            partes = ['<row r="%d">' % i]
            for j, v in enumerate(valores):
                t = type(v)
                if t is str or t is datetime.datetime:
                    m = memo[j]
                    hecho = m.get(v)
                    if hecho is None or type(hecho[2]) is not t:
                        if len(m) >= 4096:          # memoria acotada: los valores casi únicos no la hacen crecer
                            m.clear()
                        hecho = m[v] = (*_celda_xml(v, epoch, iso), v)
                    tipo, xml = hecho[0], hecho[1]
                else:
                    tipo, xml = _celda_xml(v, epoch, iso)
                if xml is not None:
                    s = sid.get((j, tipo), -1)
                    if s == -1:
                        if (j, tipo) not in dif["plantillas"]:
                            dif["celda"](i, j, v)       # arma el estilo de la columna como lo hace el camino normal
                        estilo = dif["plantillas"][(j, tipo)]
                        s = sid[(j, tipo)] = wb._cell_styles.add(estilo) if any(estilo) else None
                    if s is not None:
                        partes.append('<c r="' + letras[j] + fila + str(s) + '" ' + xml)
                        continue
                escribir("".join(partes))
                partes = []
                c = dif["celda"](i, j, v)
                if c._value is not None or c.has_style or c._comment:
                    _write_cell(xf, ws, c, c.has_style)
            partes.append("</row>")
            escribir("".join(partes))

    def write_dimensions(self):
        from openpyxl.worksheet.dimensions import SheetDimension
        self.xf.send(SheetDimension(self.ws._dimension_diferida).to_tree())


def _tipo(v):
    return "n" if isinstance(v, (int, float)) and not isinstance(v, bool) else ("f" if hasattr(v, "year") else "t")


def _celda_xml(v, epoch, iso):
    """(tipo de valor, resto del XML de la celda después de r y s) igual al que escribe openpyxl; el XML es None si el
    valor no es común (entonces lo escribe openpyxl)."""
    t = type(v)
    if t is str:
        if len(v) > 32767 or (len(v) > 1 and v[0] == "=") or v in ERROR_CODES or ILLEGAL_CHARACTERS_RE.search(v):
            return "t", None
        if v == "":
            return "t", 't="inlineStr" />'
        quieto = v.strip()
        if quieto and v != quieto:
            return "t", 't="inlineStr"><is><t xml:space="preserve">' + _escape_cdata(v) + "</t></is></c>"
        return "t", 't="inlineStr"><is><t>' + _escape_cdata(v) + "</t></is></c>"
    if t is float:
        if v != v or v == _INF or v == -_INF:
            return "n", None
        return "n", 't="n"><v>%.16g</v></c>' % v
    if v is None:
        return "t", 't="n" />'
    if t is datetime.datetime:
        if v.tzinfo is not None or iso:
            return "f", None
        return "f", 't="n"><v>%.16g</v></c>' % to_excel(v, epoch)
    if t is int:
        return "n", 't="n"><v>%.16g</v></c>' % v
    return _tipo(v), None


def _escritor(ws):
    return (_EscritorDiferido if getattr(ws, "_filas_diferidas", None) else _ws_writer.WorksheetWriter)(ws)


_excel_writer.WorksheetWriter = _escritor   # solo cambia las hojas que tienen _filas_diferidas


def _tabla(ws, df, fila, col=1, indice=None, formatos=None, ancho=None, diferida=False):
    """Escribe un DataFrame con encabezado azul. Devuelve (primera_fila_datos, ultima_fila, {columna: numero}).
    diferida=True: las filas de datos se escriben al guardar el libro (memoria fija, mismo contenido y formato); debe ser
    lo último que se escribe en la hoja."""
    d = df.reset_index() if indice else df
    if indice:
        d = d.rename(columns={d.columns[0]: indice})
    cols = list(d.columns)
    for j, c in enumerate(cols):
        x = ws.cell(row=fila, column=col + j, value=str(c))
        x.font = Font(name=FUENTE, bold=True, color="FFFFFF")
        x.fill = PatternFill("solid", fgColor=AZUL)
        x.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        x.border = BORDE
    ws.row_dimensions[fila].height = 30

    plantillas = {}  # (columna, tipo de valor) -> estilo ya armado: copiarlo es mucho más rápido que crear Font/Border en cada celda (20 000 filas)

    def valores():
        for i, fila_d in enumerate(d.itertuples(index=False), start=fila + 1):
            hechos = []
            for v in fila_d:
                if isinstance(v, float):
                    if v != v:          # NaN: lo mismo que pd.isna para un número
                        v = None
                elif isinstance(v, pd.Timestamp):
                    v = v.to_pydatetime()
                hechos.append(v)
            yield i, hechos

    def poner(x, j, v):
        tipo = _tipo(v)
        if (j, tipo) not in plantillas:
            x.font = Font(name=FUENTE)
            x.border = BORDE
            if tipo == "n":
                x.number_format = (formatos or {}).get(cols[j]) or _fmt(cols[j])
            elif tipo == "f":
                x.number_format = _fmt("Fecha")
            plantillas[(j, tipo)] = copy(x._style)
        else:
            x._style = copy(plantillas[(j, tipo)])
        return x

    def celdas(celda, i, fila_v):
        return [(poner(celda(i, col + j, v), j, v), v) for j, v in enumerate(fila_v)]

    def filas(celda):
        for i, fila_v in valores():
            yield i, [x for x, _ in celdas(celda, i, fila_v)]
    if diferida:
        nueva = lambda i, j, v: Cell(ws, row=i, column=j, value=v)  # noqa: E731
        ws._filas_diferidas = lambda: filas(nueva)          # camino de openpyxl (ESCRITURA_RAPIDA = False)
        ws._diferida = {"col": col, "cols": cols, "valores": valores, "plantillas": plantillas,
                        "celdas": lambda i, fila_v: celdas(nueva, i, fila_v),
                        "celda": lambda i, j, v: poner(nueva(i, col + j, v), j, v)}
        ultima_col = get_column_letter(max([col + len(cols) - 1] + [c for _, c in ws._cells]))
        ws._dimension_diferida = "A1:%s%d" % (ultima_col, max(fila + len(d), max(r for r, _ in ws._cells)))
    else:
        for _ in filas(lambda i, j, v: ws.cell(row=i, column=j, value=v)):
            pass
    for j, c in enumerate(cols):
        w = max(len(str(c)), *(len(str(v)) for v in d[c].head(200))) + 2 if len(d) else len(str(c)) + 2
        ws.column_dimensions[get_column_letter(col + j)].width = min(max(w, 11), (ancho or 46))
    return fila + 1, fila + len(d), {c: col + j for j, c in enumerate(cols)}


def _barras_datos(ws, rango, color="5B9BD5"):
    ws.conditional_formatting.add(rango, DataBarRule(start_type="min", end_type="max", color=color, showValue=True))


def _escala(ws, rango, rev=False):
    a, b = ("2A9D8F", "FFFFFF") if rev else ("FFFFFF", "2A9D8F")
    ws.conditional_formatting.add(rango, ColorScaleRule(start_type="min", start_color=a, end_type="max", end_color=b))


def _grafico_barras(ws, titulo, c_cat, c_val, f1, f2, ancla, horizontal=True, ancho=18, alto=9, fila_enc=None):
    ch = BarChart()
    ch.type = "bar" if horizontal else "col"
    ch.title = titulo
    ch.style = 10
    ch.height, ch.width = alto, ancho
    ch.add_data(Reference(ws, min_col=c_val, min_row=(fila_enc or f1 - 1), max_row=f2), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=c_cat, min_row=f1, max_row=f2))
    ch.legend = None
    if horizontal:
        ch.y_axis.majorGridlines = None
        ch.x_axis.scaling.orientation = "maxMin"
    ws.add_chart(ch, ancla)


def construir(A, ruta, top=20):
    d, df, m, T, H = A["datos"], A["datos"].detalle, A["moneda"], A["tablas"], A["hallazgos"]
    ind, ctx = A["ind"], A["datos"].contexto
    wb = Workbook()

    # ------------------------------------------------------------------ Portada
    ws = wb.active
    ws.title = "Portada"
    _tit(ws, "Análisis de ventas · %s" % (ctx.get("Empresa") or "Cuenti"), " · ".join(x for x in (ctx.get("Sucursal", ""), "Período: %s" % ctx["Período"] if ctx.get("Período") else "", "Moneda %s" % m) if x))
    dz, money = ind.get("desglose"), '"%s" #,##0' % m
    kpis = ([(label, dz[key], money) for label, key in (("Total con impuestos", "total_con_impuestos"), ("Subtotal (sin impuestos)", "subtotal"),
                                                         ("Impuestos", "impuestos"), ("Domicilios", "domicilio"), ("Propinas", "propina"))
             if key in dz] + ([("Total neto (con domicilios y propinas)", dz["total_neto"], money)] if "domicilio" in dz or "propina" in dz else [])
            if dz else [("Venta (antes de impuestos)", ind["venta"], money)])
    kpis += [("Facturas", ind.get("documentos", 0), "#,##0"), ("Venta por factura (antes de impuestos)" if dz else "Venta por factura", ind.get("ticket", 0), money)]
    if "cantidad" in ind:
        kpis.append(("Unidades", ind["cantidad"], "#,##0"))
    if "margen" in ind:
        falta = (A.get("sin_costo") or {}).get("pct_venta", 0) >= 10  # parte de la venta sin costo: el margen sale inflado
        kpis += [("Utilidad%s" % (" (ver avisos)" if falta else ""), ind["utilidad"], '"%s" #,##0' % m), ("Margen de utilidad%s" % (" (ver avisos)" if falta else ""), ind["margen"] / 100, "0.0%")]
    for i, (nombre, valor, formato) in enumerate(kpis):
        c0 = 1 + (i % 3) * 3
        r0 = 4 + (i // 3) * 4
        ws.merge_cells(start_row=r0, start_column=c0, end_row=r0, end_column=c0 + 1)
        ws.merge_cells(start_row=r0 + 1, start_column=c0, end_row=r0 + 2, end_column=c0 + 1)
        a = ws.cell(row=r0, column=c0, value=nombre)
        a.font = Font(name=FUENTE, size=10, bold=True, color="5F6B7D")
        b = ws.cell(row=r0 + 1, column=c0, value=valor)
        b.font = Font(name=FUENTE, size=20, bold=True, color=AZUL)
        b.number_format = formato
        b.alignment = Alignment(horizontal="left", vertical="center")
        for r in range(r0, r0 + 3):
            for c in (c0, c0 + 1):
                ws.cell(row=r, column=c).fill = PatternFill("solid", fgColor=GRIS)
    for c, w in zip("ABCDEFGHI", (18, 18, 3, 18, 18, 3, 18, 18, 3)):
        ws.column_dimensions[c].width = w
    fila = 4 + ((len(kpis) - 1) // 3 + 1) * 4 + 1
    if A.get("avisos"):
        ws.cell(row=fila, column=1, value="Antes de leer estos números").font = Font(name=FUENTE, size=13, bold=True, color="9A6A00")
        fila += 1
        for aviso in A["avisos"]:
            ws.cell(row=fila, column=1, value="ⓘ " + aviso).font = Font(name=FUENTE, color="5F6B7D")
            fila += 1
        fila += 1
    ws.cell(row=fila, column=1, value="Lo mejor que dicen tus datos").font = Font(name=FUENTE, size=13, bold=True, color="1E7B4B")
    fila += 1
    for h in an.hallazgos_por_tipo(A, "logro", 5):
        ws.cell(row=fila, column=1, value="🌟 " + h["titulo"]).font = Font(name=FUENTE, bold=True)
        ws.cell(row=fila + 1, column=1, value="    " + h["detalle"]).font = Font(name=FUENTE, color="5F6B7D")
        fila += 2
    ws.cell(row=fila + 1, column=1, value="Dónde está el dinero (oportunidades)").font = Font(name=FUENTE, size=13, bold=True, color="9A6A00")
    fila += 2
    if not an.hallazgos_por_tipo(A, "oportunidad"):
        ws.cell(row=fila, column=1, value="Con los datos de este archivo no se detectaron oportunidades claras.").font = Font(name=FUENTE, color="5F6B7D")
        fila += 2
    for h in an.hallazgos_por_tipo(A, "oportunidad", 4):
        ws.cell(row=fila, column=1, value="💡 " + h["titulo"]).font = Font(name=FUENTE, bold=True)
        ws.cell(row=fila + 1, column=1, value="    " + h["accion"]).font = Font(name=FUENTE, color="5F6B7D")
        fila += 2
    al = an.hallazgos_por_tipo(A, "alerta", 3)
    if al:
        ws.cell(row=fila + 1, column=1, value="Ojo con esto (alertas)").font = Font(name=FUENTE, size=13, bold=True, color="A12B1E")
        fila += 2
        for h in al:
            ws.cell(row=fila, column=1, value="⚠️ " + h["titulo"]).font = Font(name=FUENTE, bold=True)
            ws.cell(row=fila + 1, column=1, value="    " + h["accion"]).font = Font(name=FUENTE, color="5F6B7D")
            fila += 2
    fila += 1
    ws.cell(row=fila, column=1, value="Índice (clic para ir)").font = Font(name=FUENTE, size=13, bold=True, color=AZUL)
    indice_fila = fila + 1

    hojas = []

    # ------------------------------------------------------------------ Música para tus oídos
    ws = wb.create_sheet("Música para tus oídos")
    _tit(ws, "Música para tus oídos: lo que dicen tus datos", "Logros que celebrar, oportunidades de dinero y alertas, ordenados por importancia")
    filas = [{"Tipo": COLOR_TIPO[h["tipo"]][2], "Hallazgo": h["titulo"], "Detalle": h["detalle"], "Acción sugerida": h["accion"],
              "Impacto estimado": h["impacto"], "Prioridad (1-5)": max(1, min(5, int(round(h["puntaje"] / 20.0))))} for h in H]
    if filas:
        ini, fin, cmap = _tabla(ws, pd.DataFrame(filas), 4, ancho=70)
        for i, h in enumerate(H):
            fondo, texto, _ = COLOR_TIPO[h["tipo"]]
            for c in range(1, 7):
                x = ws.cell(row=ini + i, column=c)
                x.alignment = Alignment(wrap_text=True, vertical="top")
                if c == 1:
                    x.fill = PatternFill("solid", fgColor=fondo)
                    x.font = Font(name=FUENTE, bold=True, color=texto)
            ws.cell(row=ini + i, column=5).number_format = '"%s" #,##0' % m
        ws.column_dimensions["A"].width, ws.column_dimensions["B"].width = 18, 42
        ws.column_dimensions["C"].width, ws.column_dimensions["D"].width = 60, 52
        _escala(ws, "F%d:F%d" % (ini, fin))
        ws.freeze_panes = "A5"
        ws.auto_filter.ref = "A4:F%d" % fin
    hojas.append(("Música para tus oídos", "Hallazgos ordenados por importancia"))

    # ------------------------------------------------------------------ Plan de acción
    ws = wb.create_sheet("Plan de acción")
    _tit(ws, "Plan de acción", "Acciones priorizadas: complete responsable y estado; el estado tiene lista desplegable")
    acciones = [h for h in H if h["tipo"] in ("oportunidad", "alerta")][:12]
    plan = [{"Acción": h["accion"], "Por qué (hallazgo)": h["titulo"], "Impacto estimado": h["impacto"],
             "Plazo": "0-30 días" if h["puntaje"] >= 85 else ("30-60 días" if h["puntaje"] >= 70 else "60-90 días"), "Responsable": "", "Estado": "Pendiente"} for h in acciones]
    if plan:
        ini, fin, _ = _tabla(ws, pd.DataFrame(plan), 4, ancho=64)
        dv = DataValidation(type="list", formula1='"Pendiente,En curso,Hecho"', allow_blank=False)
        ws.add_data_validation(dv)
        dv.add("F%d:F%d" % (ini, fin))
        for r in range(ini, fin + 1):
            for c in range(1, 7):
                ws.cell(row=r, column=c).alignment = Alignment(wrap_text=True, vertical="top")
            ws.cell(row=r, column=3).number_format = '"%s" #,##0' % m
            ws.cell(row=r, column=5).fill = PatternFill("solid", fgColor="FFF9DB")
        ws.conditional_formatting.add("F%d:F%d" % (ini, fin), CellIsRule(operator="equal", formula=['"Hecho"'], fill=PatternFill("solid", bgColor="CDEED8")))
        ws.conditional_formatting.add("F%d:F%d" % (ini, fin), CellIsRule(operator="equal", formula=['"En curso"'], fill=PatternFill("solid", bgColor="FFE9A8")))
        ws.freeze_panes = "A5"
    hojas.append(("Plan de acción", "Acciones por plazo con responsable y estado"))

    # ------------------------------------------------------------------ Tendencia
    if "serie_dia" in T:
        ws = wb.create_sheet("Tendencia")
        _tit(ws, "Tendencia de ventas", "Venta diaria y media móvil de 7 días; venta semanal")
        s = T["serie_dia"].copy()
        s.index = s.index.date
        s = s.round(2)
        ini, fin, cm = _tabla(ws, s, 4, indice="Día")
        ws.cell(row=4, column=1).number_format = "dd/mm/yyyy"
        for r in range(ini, fin + 1):
            ws.cell(row=r, column=1).number_format = "dd/mm/yyyy"
        _barras_datos(ws, "B%d:B%d" % (ini, fin), "9DC3E6")
        ch = LineChart()
        ch.title = "Venta diaria y media móvil"
        ch.height, ch.width = 9.5, 24
        ch.add_data(Reference(ws, min_col=2, max_col=3, min_row=4, max_row=fin), titles_from_data=True)
        ch.set_categories(Reference(ws, min_col=1, min_row=ini, max_row=fin))
        ch.y_axis.numFmt = "#,##0"
        ws.add_chart(ch, "E4")
        if "serie_semana" in T:
            sw = T["serie_semana"].copy()
            sw.index = sw.index.date
            i2, f2, _ = _tabla(ws, sw.round(2), 24, col=5, indice="Semana que inicia")
            for r in range(i2, f2 + 1):
                ws.cell(row=r, column=5).number_format = "dd/mm/yyyy"
            _barras_datos(ws, "F%d:F%d" % (i2, f2))
        ws.freeze_panes = "A5"
        hojas.append(("Tendencia", "Venta diaria, media móvil y semanal"))

    # ------------------------------------------------------------------ Productos ABC
    if "abc_producto" in T:
        ws = wb.create_sheet("Productos ABC")
        _tit(ws, "Productos: ranking, Pareto y clase ABC", "A = 80 % de la venta · B = hasta 95 % · C = el resto (cola larga)")
        a = T["abc_producto"].copy()
        a = a.drop(columns=[c for c in ("Costo",) if c in a.columns])
        ini, fin, cm = _tabla(ws, a.round(2), 4, indice="Producto")
        _barras_datos(ws, "B%d:B%d" % (ini, fin))
        if "Margen %" in cm:
            col = get_column_letter(cm["Margen %"])
            _escala(ws, "%s%d:%s%d" % (col, ini, col, fin))
        col = get_column_letter(cm["Clase"])
        for letra, color in (("A", "CDEED8"), ("B", "DCE6F4"), ("C", "EEEEEE")):
            ws.conditional_formatting.add("%s%d:%s%d" % (col, ini, col, fin), CellIsRule(operator="equal", formula=['"%s"' % letra], fill=PatternFill("solid", bgColor=color)))
        n = min(len(a), 20)
        bar = BarChart()
        bar.title = "Pareto: los 20 productos de mayor venta"
        bar.height, bar.width = 10, 24
        bar.add_data(Reference(ws, min_col=2, min_row=4, max_row=3 + n), titles_from_data=True)
        bar.set_categories(Reference(ws, min_col=1, min_row=ini, max_row=3 + n))
        lin = LineChart()
        lin.add_data(Reference(ws, min_col=cm["Acumulado %"], min_row=4, max_row=3 + n), titles_from_data=True)
        lin.y_axis.axId = 200
        lin.y_axis.title = "% acumulado"
        lin.y_axis.crosses = "max"
        bar += lin
        ws.add_chart(bar, "%s4" % get_column_letter(len(cm) + 2))
        ws.freeze_panes = "B5"
        ws.auto_filter.ref = "A4:%s%d" % (get_column_letter(len(cm)), fin)
        hojas.append(("Productos ABC", "Pareto y clase ABC de cada producto"))

    if "matriz" in T and not T["matriz"].empty:
        ws = wb.create_sheet("Estrellas y vacas")
        _tit(ws, "Qué vende y qué deja", "Estrella = vende y deja mucho · Vaca = vende mucho pero deja poco · Interrogante = deja mucho, vende poco · Perro = ambos bajos")
        mx = T["matriz"][["Venta", "Margen %", "Participación %", "Cuadrante"]].round(2)
        ini, fin, cm = _tabla(ws, mx, 4, indice="Producto")
        col = get_column_letter(cm["Cuadrante"])
        for pref, color in (("Estrella", "CDEED8"), ("Vaca", "FFE9A8"), ("Interrogante", "DCE6F4"), ("Perro", "F8D5D0")):
            ws.conditional_formatting.add("%s%d:%s%d" % (col, ini, col, fin), CellIsRule(operator="beginsWith" if False else "equal", formula=['"%s"' % next((q for q in mx["Cuadrante"] if q.startswith(pref)), pref)], fill=PatternFill("solid", bgColor=color)))
        ws.column_dimensions[col].width = 38
        hojas.append(("Estrellas y vacas", "Cuadrantes de rentabilidad vs venta"))

    # ------------------------------------------------------------------ Dimensiones
    for hoja, dims in (("Categorías y marcas", ("Categoría", "Marca")), ("Zonas", ("Departamento", "Ciudad")), ("Equipo", ("Vendedor", "Cajero")), ("Pagos y clientes", ("Medio de pago", "Tipo de cliente", "Clase de cliente", "Centro de costo")),
                        ("Canales y sucursales", ("Sucursal", "Canal de venta", "Tipo de documento", "Flujo del documento", "Origen de la venta", "Tipo de documento anterior", "Estado del pago", "Ruta", "Concepto"))):
        presentes = [x for x in dims if x in T and len(T[x]) >= (2 if hoja == "Canales y sucursales" else 1)]
        if not presentes:
            continue
        ws = wb.create_sheet(hoja)
        _tit(ws, hoja, "Venta, participación y margen por cada grupo")
        fila = 4
        for x in presentes:
            t = T[x].head(top * 2).round(2)
            ws.cell(row=fila, column=1, value=x).font = Font(name=FUENTE, size=13, bold=True, color=AZUL)
            ini, fin, cm = _tabla(ws, t, fila + 1, indice=x)
            _barras_datos(ws, "B%d:B%d" % (ini, fin))
            if "Margen %" in cm:
                col = get_column_letter(cm["Margen %"])
                _escala(ws, "%s%d:%s%d" % (col, ini, col, fin))
            if len(t) >= 2:
                if x == "Medio de pago":
                    pie = PieChart()
                    pie.title = "Venta por medio de pago"
                    pie.height, pie.width = 8.5, 12
                    pie.add_data(Reference(ws, min_col=2, min_row=fila + 1, max_row=fin), titles_from_data=True)
                    pie.set_categories(Reference(ws, min_col=1, min_row=ini, max_row=fin))
                    ws.add_chart(pie, "%s%d" % (get_column_letter(len(cm) + 2), fila))
                else:
                    _grafico_barras(ws, "Venta por %s" % x.lower(), 1, 2, ini, min(fin, ini + 9), "%s%d" % (get_column_letter(len(cm) + 2), fila), fila_enc=fila + 1, ancho=15, alto=7.5)
            fila = max(fin + 3, fila + 17)
        hojas.append((hoja, "Venta y margen por " + " / ".join(x.lower() for x in presentes)))

    # ------------------------------------------------------------------ Horarios
    if "mapa_calor" in T and not T["mapa_calor"].empty:
        ws = wb.create_sheet("Horarios")
        _tit(ws, "Cuándo vendes", "Mapa de calor: cuanto más oscuro el verde, más venta (día de la semana × hora)")
        t = T["mapa_calor"].round(0)
        t.columns = ["%02d:00" % h for h in t.columns]
        ini, fin, cm = _tabla(ws, t, 4, indice="Día")
        rango = "B%d:%s%d" % (ini, get_column_letter(len(cm)), fin)
        _escala(ws, rango)
        for r in range(ini, fin + 1):
            for c in range(2, len(cm) + 1):
                ws.cell(row=r, column=c).number_format = "#,##0"
        for c in range(2, len(cm) + 1):
            ws.column_dimensions[get_column_letter(c)].width = 11
        hojas.append(("Horarios", "Mapa de calor día × hora"))

    # ------------------------------------------------------------------ Canasta
    if "canasta" in T and not T["canasta"].empty:
        ws = wb.create_sheet("Combos (canasta)")
        _tit(ws, "Productos que se compran juntos", "Lift > 1: se compran juntos más de lo esperado por azar. Úsalo para combos y ventas sugeridas en caja")
        c = T["canasta"].head(60).round(2)
        ini, fin, cm = _tabla(ws, c, 4)
        _barras_datos(ws, "C%d:C%d" % (ini, fin), "70AD47")
        _escala(ws, "F%d:F%d" % (ini, fin))
        ws.freeze_panes = "A5"
        hojas.append(("Combos (canasta)", "Pares de productos y lift"))

    for clave, hoja, tit in (("clientes", "Clientes", "Tus mejores clientes"), ("Generación", "Generaciones", "Compras por generación")):
        if clave in T and len(T[clave]) >= 2:
            ws = wb.create_sheet(hoja)
            _tit(ws, tit, "Venta, facturas y participación")
            t = T[clave].head(60).round(2)
            if clave == "Generación":
                t = t.reindex([x for x in cl.ORDEN_GENERACIONES if x in t.index])
            ini, fin, cm = _tabla(ws, t, 4, indice=T[clave].index.name or hoja)
            _barras_datos(ws, "B%d:B%d" % (ini, fin))
            if clave == "Generación":
                _grafico_barras(ws, "Venta por generación", 1, 2, ini, fin, "%s4" % get_column_letter(len(cm) + 2), horizontal=False, ancho=14, alto=8)
            hojas.append((hoja, tit))

    # ------------------------------------------------------------------ Crecimiento
    cr = [(k, T[k]) for k in ("crecimiento_Producto", "crecimiento_Categoría", "crecimiento_Ciudad") if k in T]
    if cr:
        ws = wb.create_sheet("Crecimiento")
        _tit(ws, "Quién crece y quién cae", "Segunda mitad del período frente a la primera. Verde sube, rojo baja")
        fila = 4
        for k, t in cr:
            nombre = k.split("_")[1]
            ws.cell(row=fila, column=1, value="Por " + nombre.lower()).font = Font(name=FUENTE, size=13, bold=True, color=AZUL)
            ini, fin, cm = _tabla(ws, t.head(top * 2).round(2), fila + 1, indice=nombre)
            col = get_column_letter(cm["Cambio"])
            ws.conditional_formatting.add("%s%d:%s%d" % (col, ini, col, fin), CellIsRule(operator="greaterThan", formula=["0"], font=Font(color="1E7B4B", bold=True)))
            ws.conditional_formatting.add("%s%d:%s%d" % (col, ini, col, fin), CellIsRule(operator="lessThan", formula=["0"], font=Font(color="A12B1E", bold=True)))
            fila = fin + 3
        hojas.append(("Crecimiento", "Productos, categorías y zonas que suben o bajan"))

    # ------------------------------------------------------------------ Alertas
    if "bajo_costo" in T and not T["bajo_costo"].empty or "devoluciones" in T:
        ws = wb.create_sheet("Alertas")
        _tit(ws, "Alertas", "Ventas por debajo del costo y devoluciones: dinero que se recupera ajustando")
        fila = 4
        if "bajo_costo" in T and not T["bajo_costo"].empty:
            ws.cell(row=fila, column=1, value="Productos vendidos bajo su costo").font = Font(name=FUENTE, size=13, bold=True, color="A12B1E")
            ini, fin, _ = _tabla(ws, T["bajo_costo"].round(2), fila + 1, indice="Producto")
            _barras_datos(ws, "D%d:D%d" % (ini, fin), "E57373")
            fila = fin + 3
        if "devoluciones" in T:
            ws.cell(row=fila, column=1, value="Líneas con valor negativo (devoluciones o ajustes)").font = Font(name=FUENTE, size=13, bold=True, color="A12B1E")
            dv = T["devoluciones"][[c for c in ("Fecha", "Documento", "Producto", "T.Neto antes de impuestos") if c in T["devoluciones"].columns]].head(200)
            _tabla(ws, dv, fila + 1)
        hojas.append(("Alertas", "Ventas bajo costo y devoluciones"))

    # ------------------------------------------------------------------ Simulador (fórmulas vivas)
    if "abc_producto" in T and "Costo" in T["abc_producto"].columns:
        ws = wb.create_sheet("Simulador de precios")
        _tit(ws, "Simulador: ¿qué pasa si ajusto el precio?", "Cambie las celdas amarillas (ajuste de precio y efecto en unidades). Las demás se recalculan solas con fórmulas")
        a = T["abc_producto"].head(15)
        enc = ["Producto", "Venta actual", "Costo actual", "Utilidad actual", "Ajuste de precio %", "Efecto en unidades %", "Venta nueva", "Costo nuevo", "Utilidad nueva", "Cambio en utilidad"]
        for j, e in enumerate(enc, start=1):
            x = ws.cell(row=4, column=j, value=e)
            x.font = Font(name=FUENTE, bold=True, color="FFFFFF")
            x.fill = PatternFill("solid", fgColor=AZUL)
            x.alignment = Alignment(horizontal="center", wrap_text=True)
            ws.column_dimensions[get_column_letter(j)].width = 20 if j > 1 else 34
        ws.row_dimensions[4].height = 32
        for i, (nombre, f) in enumerate(a.iterrows(), start=5):
            ws.cell(row=i, column=1, value=str(nombre))
            ws.cell(row=i, column=2, value=round(float(f["Venta"]), 2))
            ws.cell(row=i, column=3, value=round(float(f["Costo"]), 2))
            ws.cell(row=i, column=4, value="=B%d-C%d" % (i, i))
            for c in (5, 6):
                x = ws.cell(row=i, column=c, value=0)
                x.fill = PatternFill("solid", fgColor="FFF2A8")
                x.number_format = "0.0%"
            ws.cell(row=i, column=7, value="=B%d*(1+E%d)*(1+F%d)" % (i, i, i))
            ws.cell(row=i, column=8, value="=C%d*(1+F%d)" % (i, i))
            ws.cell(row=i, column=9, value="=G%d-H%d" % (i, i))
            ws.cell(row=i, column=10, value="=I%d-D%d" % (i, i))
            for c in (2, 3, 4, 7, 8, 9, 10):
                ws.cell(row=i, column=c).number_format = '"%s" #,##0' % m
            for c in range(1, 11):
                ws.cell(row=i, column=c).border = BORDE
        ult = 4 + len(a)
        ws.cell(row=ult + 1, column=1, value="TOTAL").font = Font(name=FUENTE, bold=True)
        for c in (2, 3, 4, 7, 8, 9, 10):
            L = get_column_letter(c)
            x = ws.cell(row=ult + 1, column=c, value="=SUM(%s5:%s%d)" % (L, L, ult))
            x.font = Font(name=FUENTE, bold=True)
            x.number_format = '"%s" #,##0' % m
        ws.conditional_formatting.add("J5:J%d" % (ult + 1), CellIsRule(operator="greaterThan", formula=["0"], font=Font(color="1E7B4B", bold=True)))
        ws.conditional_formatting.add("J5:J%d" % (ult + 1), CellIsRule(operator="lessThan", formula=["0"], font=Font(color="A12B1E", bold=True)))
        ws.cell(row=ult + 3, column=1, value="Ejemplo: ajuste de precio +5 % y efecto en unidades -2 % (se venden 2 % menos). Es un cálculo simple, no una predicción: pruebe con cambios pequeños.").font = Font(name=FUENTE, italic=True, color="5F6B7D")
        ws.freeze_panes = "B5"
        hojas.append(("Simulador de precios", "Calculadora con fórmulas: precio y unidades → utilidad"))

    # ------------------------------------------------------------------ Detalle y metodología
    ws = wb.create_sheet("Detalle")
    cols = [c for c in df.columns if c not in ("Día", "Mes", "Día de la semana", "Hora", "Generación", "Nota")]  # la nota es texto libre (puede traer datos personales)
    _tit(ws, "Detalle de ventas (una fila por %s)" % ("documento" if d.es_documentos else "línea de factura"))
    ini, fin, cm = _tabla(ws, d.vista.primeras(60000)[cols], 4, ancho=30, diferida=True)   # head primero: no copia todas las filas
    ws.freeze_panes = "A5"
    ws.auto_filter.ref = "A4:%s%d" % (get_column_letter(len(cm)), fin)
    hojas.append(("Detalle", "Todas las líneas para filtrar o crear tablas dinámicas"))
    ws = wb.create_sheet("Metodología")
    _tit(ws, "Cómo se calculó")
    notas = ["Origen: Excel exportado de Cuenti (Informes > Ventas por producto > Vista dinámica).", "Venta = T.Neto antes de impuestos. T.Neto incluye impuestos.",
             "ABC: A hasta el 80 % acumulado de la venta, B hasta el 95 %, C el resto.", "Estrella/vaca/interrogante/perro: sobre los 40 productos de mayor venta, usando la mediana de venta y de margen.",
             "Crecimiento: compara la segunda mitad del período con la primera (solo si el período tiene 14 días o más).", "Canasta: facturas con 2 a 15 productos; lift = frecuencia conjunta / (frecuencia de A × frecuencia de B).",
             "Potencial de margen: lleva los productos grandes con margen bajo a la mediana, sin cambiar volumen (estimación, no promesa).", "Las generaciones usan el año de nacimiento: Z 1997-2012, Millennials 1981-1996, X 1965-1980, Boomers 1946-1964.",
             "Todo se calcula únicamente con los datos del archivo."]
    for i, n in enumerate(notas, start=3):
        ws.cell(row=i, column=1, value="• " + n)
    ws.column_dimensions["A"].width = 130
    hojas.append(("Metodología", "Definiciones y supuestos"))

    # índice con hipervínculos en la portada
    p = wb["Portada"]
    for i, (nombre, desc) in enumerate(hojas):
        c = p.cell(row=indice_fila + i, column=1, value=nombre)
        c.hyperlink = "#'%s'!A1" % nombre
        c.font = Font(name=FUENTE, color="0563C1", underline="single")
        p.cell(row=indice_fila + i, column=4, value=desc).font = Font(name=FUENTE, color="5F6B7D")
    for hoja in wb.worksheets:   # impresión: horizontal y ajustada al ancho de la página
        hoja.page_setup.orientation = "landscape"
        hoja.page_setup.fitToWidth = 1
        hoja.page_setup.fitToHeight = 0
        hoja.sheet_properties.pageSetUpPr.fitToPage = True
    wb.save(ruta)
    return [h[0] for h in hojas]

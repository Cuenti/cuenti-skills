"""Lectura de los Excel que exporta Cuenti ERP. Reconoce tres archivos:

- Ventas por producto (Informes > Ventas por producto > Vista dinámica > Descargar Excel): hojas «Léeme», «Detalle» (una fila por línea de
  factura, con la columna «Producto») y «Resumen». Modo «productos».
- Historial de Ventas > Vista dinámica > Analizar con IA > Descargar Excel: hojas «Léeme», «Detalle» (una fila por documento, sin «Producto») y
  «Resumen». Modo «documentos».
- Export clásico del Historial de Ventas (botón de Excel de la tabla): una sola hoja, una fila por documento, con columnas como
  id_transacion, fecha_factura, total_sin_impuestos y costo_total. Modo «documentos»; se renombran las columnas y se descartan los datos personales.
- Export clásico de Ventas por producto (una sola hoja, una fila por línea de factura, columnas como Producto, T. Costo y T.Neto Antes de Impuestos,
  sin hoja «Detalle»). Modo «productos»; solo se conservan las columnas conocidas (lista blanca), así los datos personales nunca entran.
Los valores inválidos que escribe el ERP en las celdas numéricas («-Infinity», «NaN») se limpian en una copia temporal antes de leer.
Solo usa pandas y openpyxl.
"""
import os
import re
import sys
import tempfile
import unicodedata
import zipfile
from pathlib import Path

import openpyxl
import pandas as pd

NUMERICAS = ["Cantidad", "T.Neto antes de impuestos", "T.Costo", "T.Utilidad", "T.Utilidad %", "T.Neto", "Devoluciones", "Impuestos", "Propina",
             "Domicilio", "Pendiente por pagar", "Abonos", "Días pendiente"]
# Export clásico del Historial de Ventas (una fila por documento): nombre de la columna en el archivo -> nombre que usa el resto de la skill
EXPORT_DOCUMENTOS = {
    "fecha_factura": "Fecha", "nFactura": "Documento", "documento": "Tipo de documento", "Cliente": "Cliente", "Clase": "Clase de cliente",
    "Tipo": "Tipo de cliente", "Ruta": "Ruta", "departamento": "Departamento", "ciudad": "Ciudad", "zona": "Zona", "Sucursal": "Sucursal",
    "Vendedor": "Vendedor", "Empleado": "Cajero", "nombre_canal": "Canal de venta", "nombre_mesa": "Mesa", "medio_pago": "Medio de pago",
    "estado_pago": "Estado del pago", "estado_documento": "Estado del documento", "total_sin_impuestos": "T.Neto antes de impuestos",
    "total_neto": "T.Neto", "costo_total": "T.Costo", "utilidad": "T.Utilidad", "utilidad%": "T.Utilidad %", "total_impuestos": "Impuestos",
    "propina": "Propina", "domicilio": "Domicilio", "total_pendiente_pago": "Pendiente por pagar", "total_Abono": "Abonos",
    "total_devoluciones": "Devoluciones", "dias_pendiente": "Días pendiente", "fecha_vencimiento": "Fecha de vencimiento", "nota": "Nota",
    "id_transacion": "Id transacción", "tipo_documento_anterior": "Tipo de documento anterior", "n_transacion_anterior": "N° documento anterior"}
# Export clásico de Ventas por producto (una fila por línea): clave normalizada de la columna (minúsculas, sin espacios ni puntos) -> nombre de la skill.
# Lista BLANCA: todo lo que no esté aquí (identificación, móvil, dirección, alias, códigos internos…) se descarta.
EXPORT_PRODUCTOS = {
    "cajero": "Cajero", "vendedor": "Vendedor", "referencia": "Referencia", "producto": "Producto", "#fact": "Documento", "cliente": "Cliente",
    "tipocliente": "Tipo de cliente", "clasecliente": "Clase de cliente", "estadocivil": "Estado civil", "estrato": "Estrato",
    "fechanacimiento": "Fecha de nacimiento", "categoria": "Categoría", "marca": "Marca", "nombre_centro_costo": "Centro de costo", "cantidad": "Cantidad",
    "tipounidad": "Unidad", "tcosto": "T.Costo", "tnetoantesdeimpuestos": "T.Neto antes de impuestos", "tutilidad": "T.Utilidad",
    "tutilidad%": "T.Utilidad %", "tneto": "T.Neto", "fecharegistro": "Fecha", "pais": "País", "departamento": "Departamento", "ciudad": "Ciudad",
    "zona": "Zona", "medio_pago": "Medio de pago", "id_transacion": "Id transacción"}
# Del export clásico se descartan los datos personales y los identificadores que no sirven para analizar (nunca se copian al informe ni al Excel de salida)
EXPORT_PRIVADAS = ["identificacion", "digito_verificacion", "id_tipo_identificacion_codigo", "id_tipo_identificacion_abreviatura", "telefono1",
                   "telefono2", "email1", "direccion", "Contacto", "Alias", "n_transacion", "n_documento", "orden_compra", "Fecha Generación", "hora",
                   "T.Devoluciones", "Estampilla + IBUA", "Impoconsumo + ICUI", "total_retencion", "Credito_pendiente", "es_nula"]
# Clientes que no son una persona o empresa concreta (venta de mostrador): no cuentan como «cliente» ni como recurrentes
CLIENTES_GENERICOS = ("CONSUMIDOR FINAL", "CLIENTE GENERAL", "CLIENTES VARIOS", "CLIENTE VARIOS", "CLIENTE MOSTRADOR", "MOSTRADOR", "VENTAS DE CONTADO",
                      "CLIENTE OCASIONAL", "CLIENTE CONTADO", "SIN NOMBRE", "ANONIMO")
# Columnas de texto cuyas variantes de escritura se unifican («BOGOTA D.C.» = «BOGOTA, D.C.» = «Bogotá»). El nombre del cliente NO se unifica.
COLUMNAS_UNIFICAR = ["Departamento", "Ciudad", "Zona", "Sucursal", "Vendedor", "Cajero", "Canal de venta", "Medio de pago", "Tipo de cliente",
                     "Clase de cliente", "Ruta", "Tipo de documento", "Tipo de documento anterior", "Origen de la venta", "Estado del pago", "Estado del documento", "Categoría", "Marca", "Centro de costo", "Unidad"]
COLUMNAS_DOCUMENTO = ["Fecha", "Documento", "Tipo de documento", "Cliente", "Clase de cliente", "Tipo de cliente", "Ruta", "Departamento", "Ciudad",
                      "Zona", "Sucursal", "Vendedor", "Cajero", "Canal de venta", "Mesa", "Medio de pago", "Estado del pago", "Estado del documento",
                      "Origen de la venta", "Tipo de documento anterior", "N° documento anterior"]
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
# (nombre, año inicial, año final) por año de nacimiento
GENERACIONES = [("Generación Alfa", 2013, 2100), ("Generación Z", 1997, 2012), ("Millennials", 1981, 1996),
                ("Generación X", 1965, 1980), ("Baby Boomers", 1946, 1964), ("Generación Silenciosa", 1900, 1945)]
ORDEN_GENERACIONES = [g[0] for g in GENERACIONES[::-1]]


class Datos:
    """Contenido del Excel: contexto (dict), columnas (dict título -> significado), detalle y resumen (DataFrame)."""

    def __init__(self, contexto, columnas, detalle, resumen, modo="productos"):
        self.contexto = contexto
        self.columnas = columnas
        self.detalle = detalle
        self.resumen = resumen
        # «productos»: una fila por línea de factura (trae «Producto»); «documentos»: una fila por factura o documento
        self.modo = modo
        self.unificadas = []  # (columna, variantes, elegido) de las escrituras que se unificaron
        self._vista = None    # vista.VistaBloques cuando el detalle se lee por bloques (periodos largos del servidor)

    @property
    def vista(self):
        """Lo que el análisis le pregunta al detalle (vista.py): la tabla en memoria o la lectura por bloques."""
        if self._vista is not None:
            return self._vista
        import vista
        return vista.VistaPlana(self.detalle)

    @vista.setter
    def vista(self, v):
        self._vista = v

    @property
    def es_documentos(self):
        return self.modo == "documentos"

    @property
    def moneda(self):
        return str(self.contexto.get("Moneda", "$") or "$")

    def tiene(self, columna):
        return columna in self.detalle.columns and self.detalle[columna].notna().any()


def _texto(v):
    return "" if pd.isna(v) else str(v).strip()


VENTA = "T.Neto antes de impuestos"


def muestra(df):
    """Cuántos datos hay y si alcanzan para hablar de tendencias, días de la semana y horas (con pocos datos esas lecturas engañan)."""
    docs = int(df["Documento"].nunique()) if "Documento" in df.columns else int(len(df))
    dias = 0
    if "Fecha" in df.columns and df["Fecha"].notna().any():
        dias = (df["Fecha"].max().normalize() - df["Fecha"].min().normalize()).days + 1
    return {"documentos": docs, "dias": int(dias), "tendencias": dias >= 14 and docs >= 30, "dias_semana": dias >= 21 and docs >= 30, "horas": docs >= 30}


def sin_cobro(df):
    """Líneas con venta 0 pero con costo (insumos incluidos en un servicio, obsequios, muestras): no son «ventas bajo el costo», el costo no tiene venta propia."""
    if "T.Costo" not in df.columns or VENTA not in df.columns:
        return None
    marca = (df[VENTA].fillna(0) == 0) & (df["T.Costo"].fillna(0) > 0)
    if not marca.any():
        return None
    venta_total = float(df[VENTA].sum())
    costo = float(df.loc[marca, "T.Costo"].sum())
    return {"filas": int(marca.sum()), "costo": costo, "pct_venta": costo / venta_total * 100 if venta_total > 0 else None,
            "productos": int(df.loc[marca, "Producto"].nunique()) if "Producto" in df.columns else None, "por_linea": "Producto" in df.columns}


def _juzgar_por_documento(df):
    """True si hay líneas sin cobro con costo: entonces el costo y la venta de un mismo servicio están en líneas distintas y hay que juzgar por documento."""
    return sin_cobro(df) is not None and "Documento" in df.columns


def sin_costo(df):
    """Líneas (o documentos) con venta pero sin costo (servicios o costo no registrado): su margen sale 100 % y infla el margen global.
    Si hay líneas sin cobro con costo (insumos de un servicio), se juzga por documento, porque el costo está en otra línea del mismo documento."""
    if "T.Costo" not in df.columns or not df["T.Costo"].notna().any() or VENTA not in df.columns:
        return None
    unidad = "documentos" if "Producto" not in df.columns else "líneas de factura"
    if _juzgar_por_documento(df):
        df = df.groupby("Documento").agg(**{VENTA: (VENTA, "sum"), "T.Costo": ("T.Costo", "sum")})
        unidad = "documentos"
    marca = (df["T.Costo"].fillna(0) <= 0) & (df[VENTA] > 0)
    venta_total = float(df.loc[df[VENTA] > 0, VENTA].sum())  # solo ventas positivas: con devoluciones el neto puede ser menor que lo que no tiene costo
    con = df[~marca]
    venta_con = float(con[VENTA].sum())
    return {"filas": int(marca.sum()), "total": int(len(df)), "unidad": unidad, "venta": float(df.loc[marca, VENTA].sum()),
            "pct_venta": float(df.loc[marca, VENTA].sum() / venta_total * 100) if venta_total else 0.0,
            "margen_con_costo": float((venta_con - con["T.Costo"].sum()) / venta_con * 100) if venta_con > 0 else None}


def avisos(d):
    """Lo que hay que decirle al usuario antes de interpretar los números: pocos datos, costos faltantes, clientes genéricos, nombres unificados…"""
    df, res, m, vd = d.detalle, [], d.moneda, d.vista
    mu = vd.muestra()
    if VENTA in vd.columnas and float(vd.suma(VENTA)) <= 0:
        res.append("La venta total del archivo es %s: no hay ventas que analizar (¿período sin ventas o archivo equivocado?)." % dinero(0, m))
    if not vd.tiene("Fecha"):
        res.append("El archivo no trae fechas válidas: no se pueden analizar tendencias, días ni horas.")
    else:
        flojos = [t for t, ok in (("las tendencias", mu["tendencias"]), ("los mejores días", mu["dias_semana"]), ("las horas pico", mu["horas"])) if not ok]
        if flojos:
            res.append("Hay pocos datos: %d %s en %d %s. %s no son concluyentes; úsalos solo como una primera pista." %
                       (mu["documentos"], "documento" if mu["documentos"] == 1 else "documentos", mu["dias"], "día" if mu["dias"] == 1 else "días",
                        (", ".join(flojos[:-1]) + " y " + flojos[-1] if len(flojos) > 1 else flojos[0]).capitalize()))
    for col, nombre in ((VENTA, "venta"), ("T.Costo", "costo")):
        vacias = vd.nulos(col) if vd.tiene(col) else 0
        if vacias:
            res.append("%s de %s filas no tienen valor de %s (celda vacía o con texto): no suman en las cifras." % (formato_miles(vacias), formato_miles(vd.filas()), nombre))
    if not vd.tiene("T.Costo"):
        res.append("El archivo no trae costos: no se calculan márgenes ni utilidad.")
    sc = vd.sin_costo()
    if sc and sc["pct_venta"] >= 10:
        extra = " El margen sobre lo que sí tiene costo es %s%%." % numero(sc["margen_con_costo"], 1) if sc["margen_con_costo"] is not None else ""
        res.append("%s de %s %s (%s%% de la venta) no tienen costo registrado (¿servicios o costo sin cargar?): su margen figura como 100 %% y el margen global queda inflado.%s" %
                   (formato_miles(sc["filas"]), formato_miles(sc["total"]), sc["unidad"], numero(sc["pct_venta"], 0), extra))
    sg = vd.sin_cobro()
    if sg:
        uno = sg["filas"] == 1
        unidad = ("línea" if uno else "líneas") if sg["por_linea"] else ("documento" if uno else "documentos")
        quees = ("parece un insumo incluido en un servicio u obsequio" if uno else "parecen insumos incluidos en un servicio u obsequios") if sg["por_linea"] else \
                ("parece un obsequio o un ajuste" if uno else "parecen obsequios o ajustes")
        res.append("%s %s %s en %s 0 pero %s costo (%s en total%s): %s. %s bajo el costo; su costo ya está descontado del margen global." %
                   (formato_miles(sg["filas"]), unidad, "se facturó" if uno else "se facturaron", m, "tiene" if uno else "tienen", dinero(sg["costo"], m),
                    (", el %s%% de la venta" % numero(sg["pct_venta"], 1)) if sg["pct_venta"] is not None else "", quees, "No es una venta" if uno else "No son ventas"))
    if "Cliente" in df.columns and VENTA in df.columns and df["Cliente"].notna().any():
        gen = df["Cliente"].map(es_cliente_generico)
        total = float(df[VENTA].sum())
        if total and gen.any() and df.loc[gen, VENTA].sum() / total * 100 >= 30:
            res.append("El %s%% de la venta es de «consumidor final» u otro cliente genérico: no se puede saber quién compra ni cuántos son recurrentes." %
                       numero(df.loc[gen, VENTA].sum() / total * 100, 0))
    if d.unificadas:
        res.append("Se unificaron nombres escritos distinto: %s." % "; ".join("%s: %s → «%s»" % (c, " / ".join("«%s»" % v for v in vs), el) for c, vs, el in d.unificadas[:4]))
    anuladas = d.contexto.get("Anuladas excluidas", "0")
    if str(anuladas) not in ("0", ""):
        res.append("Se excluyeron %s documentos anulados." % anuladas)
    if d.es_documentos:
        res.append("El archivo trae un documento por fila (sin productos): no hay análisis de productos, marcas, categorías ni combos.")
    return res


def es_cliente_generico(nombre):
    """True para «CONSUMIDOR FINAL» y similares: ventas de mostrador, no un cliente identificable."""
    t = _clave_texto(nombre)
    return any(t == g or t.startswith(g + " ") for g in CLIENTES_GENERICOS)


def _clave_texto(valor):
    """Clave para comparar escrituras distintas de lo mismo: sin tildes, mayúsculas, sin puntuación ni espacios repetidos."""
    t = unicodedata.normalize("NFKD", str(valor)).encode("ascii", "ignore").decode("ascii").upper()
    t = re.sub(r"[^A-Z0-9]+", " ", t)
    # «Bogotá D.C.», «Bogotá, D.C.» y «Bogotá» son la misma ciudad
    t = re.sub(r"\b(D C|DC|DISTRITO CAPITAL)\b", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def _memo(f):
    """f aplicada una vez por valor distinto: el mismo resultado y un solo objeto por texto (no uno por fila)."""
    hechos = {}

    def g(v):
        if not isinstance(v, str):
            return f(v)
        r = hechos.get(v, hechos)
        if r is hechos:
            r = hechos[v] = f(v)
        return r
    return g


def unificar_texto(detalle):
    """Limpia espacios y une las variantes de escritura de las columnas de COLUMNAS_UNIFICAR. Devuelve la lista de lo unificado."""
    cambios = []
    for col in ("Producto", "Cliente", "Referencia"):  # solo espacios sobrantes («MALLA NYLON » = «MALLA NYLON»); no se unifican las escrituras
        if col in detalle.columns and detalle[col].dtype == object:
            detalle[col] = detalle[col].map(_memo(lambda v: re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v))
    for col in COLUMNAS_UNIFICAR:
        if col not in detalle.columns:
            continue
        serie = detalle[col]
        if serie.dtype != object:
            continue
        limpia = serie.map(_memo(lambda v: re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v))
        limpia = limpia.where(limpia != "", None)
        claves = limpia.map(_memo(lambda v: _clave_texto(v) if isinstance(v, str) else None))
        elegido = {}
        for clave, grupo in limpia.groupby(claves):
            variantes = grupo.value_counts()
            elegido[clave] = variantes.index[0]
            if len(variantes) > 1:
                cambios.append((col, list(variantes.index), variantes.index[0]))
        detalle[col] = [elegido.get(c) if c is not None else v for c, v in zip(claves, limpia)]
    return cambios


def _leer_leeme(archivo):
    """Devuelve (contexto, columnas) de la hoja «Léeme»; vacíos si no existe."""
    try:
        bruto = pd.read_excel(archivo, sheet_name="Léeme", header=None)
    except ValueError:
        return {}, {}
    return _interpretar_leeme(bruto)


def _interpretar_leeme(bruto):
    contexto, columnas, en_columnas, en_contexto = {}, {}, False, True
    for _, fila in bruto.iterrows():
        a, b = _texto(fila.iloc[0]), _texto(fila.iloc[1]) if len(fila) > 1 else ""
        if not a and not b:
            en_contexto = False
            continue
        if a.startswith("Columna de"):
            en_columnas = True
            continue
        if en_columnas:
            columnas[a] = b
        elif en_contexto:
            contexto[a] = b
    return contexto, columnas


# Celda numérica (sin atributo t=) cuyo valor es «Infinity», «-Infinity» o «NaN»: el ERP lo escribe cuando divide entre cero (p. ej. T. Utilidad % con venta 0)
# y openpyxl/pandas no pueden abrir el archivo. Las celdas de texto (t="s", "str") no se tocan.
_CELDA_INVALIDA = re.compile(rb'(<c\b(?![^>]*\bt=)[^>]*>)\s*<v>\s*[-+]?(?:Infinity|INF|NaN)\s*</v>', re.I)


def _hay_invalidas(z, nombre):
    """True si la hoja tiene celdas numéricas inválidas; la lee por trozos (una hoja grande no entra entera en memoria)."""
    with z.open(nombre) as f:
        resto = b""
        while True:
            trozo = f.read(1 << 20)
            if not trozo:
                return bool(_CELDA_INVALIDA.search(resto))
            buf = resto + trozo
            corte = buf.rfind(b"</c>")
            if corte < 0:
                resto = buf
                continue
            if _CELDA_INVALIDA.search(buf, 0, corte + 4):
                return True
            resto = buf[corte + 4:]


def _limpiar_hoja(z, nombre, out, info):
    """Copia la hoja quitando los valores inválidos, por trozos que terminan en «</c>» (una celda nunca queda partida)."""
    with z.open(nombre) as f, out.open(info, "w") as dst:
        resto = b""
        while True:
            trozo = f.read(1 << 20)
            if not trozo:
                dst.write(_CELDA_INVALIDA.sub(rb"\1", resto))
                return
            buf = resto + trozo
            corte = buf.rfind(b"</c>")
            if corte < 0:
                resto = buf
                continue
            dst.write(_CELDA_INVALIDA.sub(rb"\1", buf[:corte + 4]))
            resto = buf[corte + 4:]


def _archivo_legible(archivo):
    """Devuelve (ruta, temporal): el mismo archivo, o una copia temporal sin los valores numéricos inválidos (el original no se modifica)."""
    try:
        with zipfile.ZipFile(archivo) as z:
            sucias = {n for n in z.namelist() if n.startswith("xl/worksheets/") and n.endswith(".xml") and _hay_invalidas(z, n)}
            if not sucias:
                return archivo, None
            fd, tmp = tempfile.mkstemp(suffix=".xlsx", prefix="cuenti_")
            os.close(fd)
            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out:
                for it in z.infolist():
                    if it.filename in sucias:
                        _limpiar_hoja(z, it.filename, out, it)
                    else:
                        out.writestr(it, z.read(it.filename))
            return Path(tmp), Path(tmp)
    except zipfile.BadZipFile:
        raise SystemExit("El archivo no es un Excel .xlsx válido (o está dañado): %s" % archivo)


def _celda(c):
    """Valor de una celda tal como lo entrega pandas.read_excel (motor openpyxl): vacía -> "", error -> NaN, número entero -> int."""
    v = c.value
    if v is None:
        return ""
    if c.data_type == "e":
        return float("nan")
    if c.data_type == "n":
        i = int(v)
        return i if i == v else float(v)
    return v


def leer_hoja(archivo, hoja):
    """El mismo DataFrame que pd.read_excel(archivo, sheet_name=hoja), con mucha menos memoria: lee la hoja fila por fila,
    guarda cada columna aparte con los textos repetidos compartidos (Sucursal, Producto, Vendedor…) y deja que pandas
    deduzca el tipo de cada columna con el mismo lector que usa read_excel. pd.read_excel arma primero una lista con
    todas las celdas como objetos de Python: con 230 000 líneas eran varios cientos de MB."""
    from pandas.io.parsers import TextParser
    wb = openpyxl.load_workbook(archivo, read_only=True, data_only=True, keep_links=False)
    try:
        ws = wb[hoja]
        ws.reset_dimensions()
        filas = iter(ws.rows)
        cab = [_celda(c) for c in next(filas, ())]
        while cab and cab[-1] == "":
            cab.pop()
        if not cab:
            return pd.read_excel(archivo, sheet_name=hoja)       # hoja sin encabezado: caso raro, lo resuelve pandas
        columnas = [[] for _ in cab]
        vistos = [{} for _ in cab]
        n, ultima = 0, -1
        for fila in filas:
            vals = [_celda(c) for c in fila]
            while vals and vals[-1] == "":
                vals.pop()
            if len(vals) > len(cab):
                return pd.read_excel(archivo, sheet_name=hoja)   # filas más anchas que el encabezado: caso raro
            if vals:
                ultima = n
            for j, v in enumerate(vals):
                columnas[j].append(vistos[j].setdefault(v, v) if isinstance(v, str) else v)
            for j in range(len(vals), len(cab)):
                columnas[j].append("")
            n += 1
    finally:
        wb.close()
    del vistos
    nombres = TextParser([cab], header=0, skip_blank_lines=False).read().columns
    partes = []
    for j, nombre in enumerate(cab):
        valores, columnas[j] = columnas[j][:ultima + 1], None
        datos = [[nombre]]
        datos.extend([v] for v in valores)
        del valores
        partes.append(TextParser(datos, header=0, skip_blank_lines=False).read().iloc[:, 0].rename(j))
        del datos
    detalle = pd.concat(partes, axis=1)
    detalle.columns = nombres
    return detalle


def _numericas(detalle):
    """Convierte a número las columnas NUMERICAS; texto o infinitos (división entre cero del ERP) quedan vacíos."""
    for c in NUMERICAS:
        if c in detalle.columns:
            detalle[c] = pd.to_numeric(detalle[c], errors="coerce").replace([float("inf"), float("-inf")], float("nan"))


def _cabecera(archivo, hoja):
    """Títulos de la primera fila de una hoja, leyendo solo esa fila (pandas lee la hoja completa aunque se pida nrows=0)."""
    try:
        wb = openpyxl.load_workbook(archivo, read_only=True)
        try:
            fila = next(wb[hoja].iter_rows(min_row=1, max_row=1, values_only=True), ())
        finally:
            wb.close()
        return [c for c in fila if c is not None]
    except Exception:
        return []


def _inferir(nombre, valores):
    """Tipo y valores que pandas.read_excel daría a una columna con estos valores de celda (mismo lector de texto)."""
    from pandas.io.parsers import TextParser
    datos = [[nombre]]
    datos.extend([v] for v in valores)
    return TextParser(datos, header=0, skip_blank_lines=False).read().iloc[:, 0]


def _cargar_csv(archivo):
    """Formato del servidor (exports.build_sales_csv): «Detalle» en CSV y «Léeme» en <nombre>.leeme.json. Da la misma
    tabla que leer el Excel con pd.read_excel, sin crear un objeto de Python por celda: los textos se leen como
    categorías (cada texto distinto una sola vez) y los números y fechas van directo a arreglos de numpy."""
    import json
    import numpy as np
    meta = json.loads(Path(archivo).with_suffix(".leeme.json").read_text(encoding="utf-8"))
    from pandas.io.parsers import TextParser
    filas = [list(f) + [""] * (2 - len(f)) for f in meta["leeme"]]
    contexto, columnas = _interpretar_leeme(TextParser(filas, header=None, skip_blank_lines=False).read())
    fechas, numeros = set(meta["fechas"]), set(meta["numeros"])
    nombres = list(pd.read_csv(archivo, nrows=0).columns)
    tipos = {c: "float64" if c in numeros else "category" for c in nombres}   # fechas: texto, una vez por valor distinto
    crudo = pd.read_csv(archivo, dtype=tipos, keep_default_na=False, na_values=[""], float_precision="round_trip")
    detalle = {}
    for c in nombres:
        s = crudo.pop(c)
        if s.isna().all():                                   # columna vacía: el tipo que pandas le da a celdas vacías
            r = _inferir(c, [""])
            detalle[c] = pd.Series(np.full(len(s), r.iloc[0], dtype=r.dtype), name=c)
        elif c in numeros:
            v = s.to_numpy()
            entera = not s.isna().any() and bool(np.all(np.floor(v) == v)) and bool(np.all(np.abs(v) < 2 ** 53))
            detalle[c] = pd.Series(v.astype("int64") if entera else v, name=c)
        elif c in fechas:
            cats = pd.to_datetime(s.cat.categories, format="%Y-%m-%d %H:%M:%S.%f").to_numpy()
            codigos = s.cat.codes.to_numpy()
            valores = np.append(cats, np.datetime64("NaT", "ns"))[codigos]
            detalle[c] = pd.Series(valores.astype("datetime64[ns]"), name=c)
        else:
            cats = list(s.cat.categories)
            codigos = s.cat.codes.to_numpy()
            vacia = bool((codigos < 0).any())
            r = _inferir(c, cats + ([""] if vacia else []))
            tabla = np.empty(len(cats) + 1, dtype=object if r.dtype == object else r.dtype)
            tabla[:len(r)] = r.to_numpy()
            detalle[c] = pd.Series(tabla[codigos], name=c)   # código -1 (vacía) = último valor (el de "")
        del s
    detalle = pd.DataFrame(detalle, copy=False)   # sin copiar: con copia, el pico de memoria era el doble
    detalle.columns = TextParser([nombres], header=0, skip_blank_lines=False).read().columns
    return contexto, columnas, detalle


def _clave_columna(c):
    """Clave para reconocer una columna sin importar mayúsculas, espacios ni puntos: «T. Utilidad %» -> «tutilidad%»."""
    return re.sub(r"[\s\.]+", "", str(c).strip().lower())


def _es_export_productos(archivo, hojas):
    """True si alguna hoja parece el export clásico de Ventas por producto (columnas Producto y T.Neto Antes de Impuestos, una fila por línea)."""
    for hoja in hojas:
        cab = set(_clave_columna(c) for c in _cabecera(archivo, hoja))
        if {"producto", "tnetoantesdeimpuestos"} <= cab:
            return True
    return False


def cargar(ruta):
    """Lee el archivo y prepara el detalle: tipos correctos y columnas derivadas (Día, Mes, Día de la semana, Hora, Generación)."""
    archivo = Path(ruta)
    if not archivo.exists():
        raise SystemExit("No encuentro el archivo: %s" % ruta)
    if archivo.suffix == ".csv":
        return _cargar(archivo)
    legible, temporal = _archivo_legible(archivo)
    try:
        return _cargar(legible)
    finally:
        if temporal:
            temporal.unlink(missing_ok=True)


def cargar_varios(rutas):
    """Une varios Excel de Cuenti del mismo formato (las partes de un periodo largo) en un solo análisis: concatena el
    detalle en orden de fecha y deja el período del primero al último."""
    partes = [cargar(r) for r in rutas]
    if len(partes) == 1:
        return partes[0]
    if len({p.modo for p in partes}) > 1:
        raise SystemExit("Los archivos no son del mismo tipo de informe: une solo partes del mismo export.")
    base = partes[0]
    base.detalle = pd.concat([p.detalle for p in partes], ignore_index=True)
    if "Fecha" in base.detalle.columns:
        base.detalle = base.detalle.sort_values("Fecha", kind="stable").reset_index(drop=True)
    inicio = str(base.contexto.get("Período", "")).split(" al ")[0]
    fin = str(partes[-1].contexto.get("Período", "")).split(" al ")[-1]
    if inicio and fin:
        base.contexto["Período"] = inicio + " al " + fin
    base.resumen = None
    return base


def _cargar(archivo):
    if str(archivo).endswith(".csv") and Path(archivo).with_suffix(".leeme.json").exists():
        contexto, columnas, detalle = _cargar_csv(archivo)
        return _preparar(contexto, columnas, detalle, None)
    try:
        hojas = pd.ExcelFile(archivo).sheet_names
    except Exception as e:
        raise SystemExit("No pude abrir el Excel (%s). Pide al usuario que lo exporte de nuevo desde Cuenti." % e)
    if "Detalle" not in hojas and _es_export_documentos(archivo, hojas):
        return _cargar_export_documentos(archivo, hojas)
    if "Detalle" not in hojas and "Portada" not in hojas and _es_export_productos(archivo, hojas):
        return _cargar_export_productos(archivo, hojas)
    if "Portada" in hojas and "Léeme" not in hojas:
        raise SystemExit("Este archivo ya es un análisis generado por esta skill (tiene «Portada»), no el Excel exportado de Cuenti. "
                         "Pide al usuario el archivo original: Cuenti > Informes > Ventas por producto > Vista dinámica > Descargar Excel. Hojas: %s" % hojas)
    if "Detalle" not in hojas:
        raise SystemExit("El archivo no tiene la hoja «Detalle». ¿Es el Excel de Cuenti (Ventas por producto)? Hojas: %s" % hojas)
    contexto, columnas = _leer_leeme(archivo)
    detalle = leer_hoja(archivo, "Detalle")
    resumen = pd.read_excel(archivo, sheet_name="Resumen") if "Resumen" in hojas else None
    return _preparar(contexto, columnas, detalle, resumen)


def _preparar(contexto, columnas, detalle, resumen):
    detalle.columns = [str(c).strip() for c in detalle.columns]
    _numericas(detalle)
    _derivadas(detalle)
    modo = "productos" if "Producto" in detalle.columns else "documentos"
    d = Datos(contexto, columnas, detalle, resumen, modo)
    d.unificadas = unificar_texto(d.detalle)
    return d


def _derivadas(detalle):
    """Agrega Día, Mes, Día de la semana, Hora y Generación (si hay fecha de nacimiento) a partir de las columnas Fecha y Fecha de nacimiento."""
    if "Fecha" in detalle.columns:
        detalle["Fecha"] = pd.to_datetime(detalle["Fecha"], errors="coerce")
        detalle["Día"] = detalle["Fecha"].dt.normalize()
        detalle["Mes"] = detalle["Fecha"].dt.to_period("M").astype(str).map(_memo(lambda v: v))   # un texto por mes, no uno por fila
        detalle["Día de la semana"] = detalle["Fecha"].dt.dayofweek.map(lambda i: DIAS[int(i)] if pd.notna(i) else None)
        detalle["Hora"] = detalle["Fecha"].dt.hour
    if "Fecha de nacimiento" in detalle.columns:
        nacimiento = pd.to_datetime(detalle["Fecha de nacimiento"], errors="coerce")
        detalle["Generación"] = nacimiento.dt.year.map(_generacion)


def _cargar_export_productos(archivo, hojas):
    """Export clásico de Ventas por producto (una hoja, una fila por línea de factura): renombra, conserva solo columnas conocidas y arma el contexto."""
    crudo = None
    for hoja in hojas:
        t = pd.read_excel(archivo, sheet_name=hoja)
        if {"producto", "tnetoantesdeimpuestos"} <= set(_clave_columna(c) for c in t.columns):
            crudo = t
            break
    claves = {c: _clave_columna(c) for c in crudo.columns}
    anuladas = 0
    for c, k in claves.items():
        if k == "es_nula":
            marca = pd.to_numeric(crudo[c], errors="coerce").fillna(0) == 1
            anuladas = int(marca.sum())
            crudo = crudo[~marca]
    _exigir_filas(crudo, anuladas)
    detalle, vistos = pd.DataFrame(index=crudo.index), set()
    for c, k in claves.items():
        nombre = EXPORT_PRODUCTOS.get(k)
        if nombre and nombre not in vistos:
            detalle[nombre] = crudo[c]
            vistos.add(nombre)
    # Si dos facturas distintas comparten número (p. ej. venta y remisión), el documento se identifica por la transacción
    if "Id transacción" in detalle.columns:
        if "Documento" not in detalle.columns or detalle["Documento"].nunique() < detalle["Id transacción"].nunique():
            detalle["Documento"] = detalle["Id transacción"]
        detalle = detalle.drop(columns="Id transacción")
    detalle = detalle.dropna(axis=1, how="all")
    if "Documento" in detalle.columns:
        detalle["Documento"] = detalle["Documento"].astype(str).str.replace(r"\.0$", "", regex=True)
    _numericas(detalle)
    # El «T. Utilidad %» del ERP sale 0 cuando no hay costo y ±Infinity cuando la venta es 0: se recalcula siempre con las sumas
    if {"T.Utilidad", "T.Neto antes de impuestos"} <= set(detalle.columns):
        venta = detalle["T.Neto antes de impuestos"]
        detalle["T.Utilidad %"] = (detalle["T.Utilidad"] / venta.where(venta > 0) * 100)
    _derivadas(detalle)
    detalle = detalle.reset_index(drop=True)
    contexto = {"Informe": "Ventas por producto (una fila por línea de factura)", "Empresa": "", "Moneda": "$", "Anuladas excluidas": str(anuladas)}
    if "Fecha" in detalle.columns and detalle["Fecha"].notna().any():
        contexto["Período"] = "del %s al %s" % (detalle["Fecha"].min().strftime("%d/%m/%Y"), detalle["Fecha"].max().strftime("%d/%m/%Y"))
    d = Datos(contexto, {}, detalle, None, "productos")
    d.unificadas = unificar_texto(d.detalle)
    return d


def _canonicas_documentos(columnas):
    """Nombres de columna del export del historial como los escribe el ERP, aunque el archivo traiga otra mayúscula o espacios sobrantes."""
    conocidas = {_clave_columna(k): k for k in list(EXPORT_DOCUMENTOS) + EXPORT_PRIVADAS + ["T.Devoluciones", "total_retencion"]}
    return [conocidas.get(_clave_columna(c), str(c).strip()) for c in columnas]


def _es_export_documentos(archivo, hojas):
    """True si alguna hoja parece el export clásico del Historial de Ventas (una fila por documento)."""
    for hoja in hojas:
        cab = set(_canonicas_documentos(_cabecera(archivo, hoja)))
        if {"id_transacion", "total_sin_impuestos"} <= cab or {"nFactura", "total_sin_impuestos", "fecha_factura"} <= cab:
            return True
    return False


def _exigir_filas(df, anuladas):
    if len(df) == 0:
        raise SystemExit("El archivo no tiene documentos para analizar%s. Pide al usuario que lo exporte de nuevo con ventas en el período." %
                         (" (los %d que trae están anulados)" % anuladas if anuladas else ""))


def _sin_datos_personales(texto):
    """Quita de un texto libre (nota) los correos y los números largos (teléfonos, identificaciones)."""
    if not isinstance(texto, str):
        return texto
    t = re.sub(r"\S+@\S+", " ", texto)
    t = re.sub(r"\+?\d[\d\s\-\.\(\)]{5,}\d", lambda m: " " if len(re.sub(r"\D", "", m.group())) >= 7 else m.group(), t)
    return re.sub(r"\s+", " ", t).strip()


def _cargar_export_documentos(archivo, hojas):
    """Export clásico del Historial de Ventas: renombra las columnas, descarta datos personales, vacías y anuladas, y arma el contexto."""
    detalle = None
    for hoja in hojas:
        crudo = pd.read_excel(archivo, sheet_name=hoja)
        if "total_sin_impuestos" in _canonicas_documentos(crudo.columns):
            detalle = crudo
            break
    detalle.columns = _canonicas_documentos(detalle.columns)
    detalle = detalle.loc[:, [c for c in detalle.columns if not c.lower().startswith("unnamed")]]
    anuladas = 0
    if "es_nula" in detalle.columns:
        marca = pd.to_numeric(detalle["es_nula"], errors="coerce").fillna(0) == 1
        anuladas = int(marca.sum())
        detalle = detalle[~marca]
    _exigir_filas(detalle, anuladas)
    if "id_transacion" in detalle.columns:
        detalle = detalle.drop_duplicates(subset="id_transacion")
    # T.Devoluciones es la devolución con impuestos; total_devoluciones, la del documento (vacía si no hubo)
    if "total_devoluciones" not in detalle.columns or detalle["total_devoluciones"].isna().all():
        if "T.Devoluciones" in detalle.columns:
            detalle = detalle.assign(total_devoluciones=detalle["T.Devoluciones"])
    detalle = detalle.drop(columns=[c for c in EXPORT_PRIVADAS if c in detalle.columns])
    detalle = detalle.rename(columns={k: v for k, v in EXPORT_DOCUMENTOS.items() if k in detalle.columns})
    detalle = detalle.dropna(axis=1, how="all")
    # Origen de la venta: el export normal trae solo el tipo del documento anterior (Plan Separe, Remisión…); sin él la venta es directa
    if "Tipo de documento anterior" in detalle.columns and "Origen de la venta" not in detalle.columns:
        anterior = detalle["Tipo de documento anterior"].astype(str).str.strip().replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})
        detalle["Origen de la venta"] = anterior.fillna("Venta directa")
    # Flujo del documento: factura o remisión y el documento del que viene («Factura desde Remisión», «Remisión desde Plan Separe», «Factura directa»…)
    if "Tipo de documento" in detalle.columns and "Flujo del documento" not in detalle.columns:
        base = detalle["Tipo de documento"].map(lambda t: "Remisión" if re.search(r"PREFAC|REMIS", _clave_texto(t)) else "Factura")
        if "Tipo de documento anterior" in detalle.columns:
            ant = detalle["Tipo de documento anterior"].astype(str).str.strip().replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})
            detalle["Flujo del documento"] = base + ant.map(lambda a: " directa" if pd.isna(a) else " desde " + a)
        else:
            detalle["Flujo del documento"] = base + " directa"
    if "Nota" in detalle.columns:
        detalle["Nota"] = detalle["Nota"].map(_sin_datos_personales)
    if "Documento" in detalle.columns:
        detalle["Documento"] = detalle["Documento"].astype(str).str.replace(r"\.0$", "", regex=True)
    _numericas(detalle)
    if "T.Utilidad" not in detalle.columns and {"T.Neto antes de impuestos", "T.Costo"} <= set(detalle.columns):
        detalle["T.Utilidad"] = detalle["T.Neto antes de impuestos"] - detalle["T.Costo"]
    _derivadas(detalle)
    if "Fecha de vencimiento" in detalle.columns:
        detalle["Fecha de vencimiento"] = pd.to_datetime(detalle["Fecha de vencimiento"], errors="coerce")
    detalle = detalle.reset_index(drop=True)
    sucursales = sorted(set(str(x).strip() for x in detalle["Sucursal"].dropna())) if "Sucursal" in detalle.columns else []
    contexto = {"Informe": "Historial de ventas (una fila por documento)", "Empresa": "", "Sucursal": ", ".join(sucursales) if sucursales else "(no indicada)",
                "Moneda": "$", "Anuladas excluidas": str(anuladas)}
    if "Fecha" in detalle.columns and detalle["Fecha"].notna().any():
        contexto["Período"] = "del %s al %s" % (detalle["Fecha"].min().strftime("%d/%m/%Y"), detalle["Fecha"].max().strftime("%d/%m/%Y"))
    d = Datos(contexto, {}, detalle, None, "documentos")
    d.unificadas = unificar_texto(d.detalle)
    return d


def _generacion(anio):
    if pd.isna(anio) or anio < 1900 or anio > pd.Timestamp.today().year:
        return None
    for nombre, desde, hasta in GENERACIONES:
        if desde <= anio <= hasta:
            return nombre
    return None


def dinero(valor, moneda="$"):
    v = round(float(valor))
    return ("-%s %s" % (moneda, format(abs(v), ","))) if v < 0 else "%s %s" % (moneda, format(v, ","))


def formato_miles(n):
    """3880 -> «3,880»."""
    return format(int(n), ",")


def numero(valor, decimales=0):
    return format(round(float(valor), decimales), ",.%df" % decimales)


def indicadores(df):
    """Cifras clave de un conjunto de filas (usa solo las columnas que existen)."""
    venta = df["T.Neto antes de impuestos"].sum() if "T.Neto antes de impuestos" in df else 0.0
    res = {"filas": int(len(df)), "venta": float(venta)}
    if "Documento" in df:
        res["documentos"] = int(df["Documento"].nunique())
        res["ticket"] = float(venta / res["documentos"]) if res["documentos"] else 0.0
    if "Cantidad" in df:
        res["cantidad"] = float(df["Cantidad"].sum())
    if "T.Neto" in df:
        res["neto"] = float(df["T.Neto"].sum())
        res["desglose"] = desglose(venta, res["neto"], *(df[c].sum() if c in df else 0.0 for c in ("Domicilio", "Propina")))
    if "T.Costo" in df and df["T.Costo"].notna().any():
        res["costo"] = float(df["T.Costo"].sum())
        res["utilidad"] = float(venta - res["costo"])
        res["margen"] = float(res["utilidad"] / venta * 100) if venta else 0.0
    return res


def desglose(venta, neto, domicilio=0.0, propina=0.0):
    """Desglose de la venta en el orden que entiende el dueño: subtotal (sin impuestos), impuestos, total con impuestos,
    domicilio y propina (solo si hubo) y total neto = total con impuestos + domicilio + propina. Recibe sumas: T.Neto del
    documento ya trae domicilio y propina cuando el archivo tiene esas columnas, así que se restan para dejar el total con impuestos."""
    dom, tip = round(float(domicilio or 0), 2), round(float(propina or 0), 2)
    total = round(float(neto) - dom - tip, 2)
    res = {"subtotal": round(float(venta), 2), "impuestos": round(total - round(float(venta), 2), 2), "total_con_impuestos": total}
    if dom:
        res["domicilio"] = dom
    if tip:
        res["propina"] = tip
    res["total_neto"] = round(total + dom + tip, 2)
    return res


def por_grupo(df, columna, top=None):
    """Ventas por valor de una columna, de mayor a menor, con documentos, cantidad y margen cuando existen."""
    if columna not in df.columns or "T.Neto antes de impuestos" not in df.columns:
        return pd.DataFrame()
    g = df.groupby(df[columna].fillna("(sin dato)").astype(str))   # agrupar por la serie: sin copiar la tabla entera
    r = g["T.Neto antes de impuestos"].sum().to_frame("Venta")
    if "Documento" in df:
        r["Documentos"] = g["Documento"].nunique()
    if "Cantidad" in df:
        r["Cantidad"] = g["Cantidad"].sum()
    if "T.Costo" in df and df["T.Costo"].notna().any():
        r["Margen %"] = (r["Venta"] - g["T.Costo"].sum()) / r["Venta"].where(r["Venta"] != 0) * 100
    r["Participación %"] = r["Venta"] / r["Venta"].sum() * 100 if r["Venta"].sum() else 0
    r = r.sort_values("Venta", ascending=False)
    return r.head(top) if top else r


def principal(argv):
    if len(argv) < 2:
        raise SystemExit("Uso: python <script>.py archivo.xlsx")
    return argv[1]


if __name__ == "__main__":
    d = cargar(principal(sys.argv))
    print(d.contexto)
    print(indicadores(d.detalle))

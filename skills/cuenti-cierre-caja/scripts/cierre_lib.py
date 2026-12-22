"""Lectura y recálculo de un cierre de caja de Cuenti ERP (pantalla «Conciliación de pagos» / «Cierre de caja»).

Acepta el JSON del cierre en cuatro formas:
  1. El archivo que descarga la pantalla («Descargar JSON para IA»): {"formato": "cuenti-cierre-caja", "version": 1, "zona_horaria": ..., "cierre": {...}}
  2. El objeto `objCierre` pelado (tiene «medios_pago» y «grid»).
  3. La respuesta cruda del servicio consultarConciliacion_pagosId: una lista con una fila cuyo campo «json» es un texto con el cierre.
  4. Un diccionario con el campo «json» (texto).

Solo usa la biblioteca estándar de Python (3.9 o superior). Todos los cálculos replican los del ERP (ver references/formulas.md) y se comparan
contra lo que el ERP dejó guardado en el cierre.
"""
import datetime as dt
import json
import sys
from pathlib import Path

try:
    from zoneinfo import ZoneInfo
except ImportError:  # Python < 3.9
    ZoneInfo = None

NOTA_BASE = "#ingreso de caja automatico"
TOLERANCIA_COLOMBIA = 500.0
TOLERANCIA_OTROS = 0.5
ID_EFECTIVO = 1
ID_BONOS = 9
# Una fecha en milisegundos menor a esto (1973) es el «sin fecha» del ERP (new Date(null) = 1970)
MS_MINIMO = 100_000_000_000


# ------------------------------------------------------------------------------------------------ formato
def numero(v, decimales=0):
    """Número con separador de miles con punto y decimales con coma (formato colombiano)."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    texto = format(round(v, decimales), ",.%df" % decimales)
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")


# 1 = factura, 9 = remisión: las dos son ventas (la remisión puede volverse factura electrónica días después)
DOCUMENTOS_VENTA = (1, 9)


def dinero(v):
    """$ 1.814.000 (sin decimales si es un número entero; con 2 decimales si hay centavos)."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    signo = "-" if v < 0 else ""
    v = abs(v)
    decimales = 0 if abs(v - round(v)) < 0.005 else 2
    return "%s$ %s" % (signo, numero(v, decimales))


def con_signo(v):
    """+$ 0,50 / -$ 3.000 / $ 0 para las diferencias."""
    try:
        v = float(v)
    except (TypeError, ValueError):
        return "—"
    if abs(v) < 0.005:
        return "$ 0"
    return ("+" if v > 0 else "") + dinero(v)


def _num(v):
    try:
        v = float(v)
        return v if v == v and abs(v) != float("inf") else 0.0
    except (TypeError, ValueError):
        return 0.0


# ------------------------------------------------------------------------------------------------ fechas
class Zona:
    """Zona horaria con la que se muestran las fechas (la del navegador que cerró; por defecto America/Bogota)."""

    def __init__(self, nombre=None, pais=None):
        nombre = nombre or ("America/Bogota" if (pais or "colombia") == "colombia" else "UTC")
        self.nombre = nombre
        try:
            self.tz = ZoneInfo(nombre) if ZoneInfo else dt.timezone(dt.timedelta(hours=-5))
        except Exception:
            self.nombre, self.tz = "UTC-5", dt.timezone(dt.timedelta(hours=-5))

    def fecha(self, v):
        """Convierte ISO UTC o milisegundos a datetime en la zona; None si viene vacía o es el «sin fecha» (1970)."""
        if v is None or v == "" or v is False:
            return None
        try:
            if isinstance(v, (int, float)):
                if v < MS_MINIMO:
                    return None
                d = dt.datetime.fromtimestamp(v / 1000.0, tz=dt.timezone.utc)
            else:
                t = str(v).strip().replace("Z", "+00:00")
                d = dt.datetime.fromisoformat(t)
                if d.tzinfo is None:
                    d = d.replace(tzinfo=dt.timezone.utc)
                if d.year < 1973:
                    return None
            return d.astimezone(self.tz)
        except (ValueError, OverflowError, OSError):
            return None


def fmt_fecha(d, solo_fecha=False):
    if d is None:
        return "sin fecha"
    return d.strftime("%d/%m/%Y") if solo_fecha else d.strftime("%d/%m/%Y %H:%M")


# ------------------------------------------------------------------------------------------------ lectura
def _limpiar(o):
    """Quita las claves de AngularJS ($$hashKey…) en todo el árbol."""
    if isinstance(o, dict):
        return {k: _limpiar(v) for k, v in o.items() if not str(k).startswith("$$")}
    if isinstance(o, list):
        return [_limpiar(x) for x in o]
    return o


def _extraer(crudo):
    """Devuelve (cierre, metadatos) a partir de cualquiera de las formas de entrada."""
    meta = {}
    if isinstance(crudo, list):
        if not crudo:
            raise SystemExit("El archivo es una lista vacía: no hay un cierre de caja.")
        crudo = crudo[0]
    if isinstance(crudo, dict) and isinstance(crudo.get("cierre"), dict):
        meta = {k: v for k, v in crudo.items() if k != "cierre"}
        crudo = crudo["cierre"]
    if isinstance(crudo, dict) and isinstance(crudo.get("json"), str) and "medios_pago" not in crudo and "grid" not in crudo:
        meta = {k: v for k, v in crudo.items() if k != "json"}
        try:
            crudo = json.loads(crudo["json"])
        except ValueError:
            raise SystemExit("El campo «json» del cierre no es un JSON válido.")
    if not isinstance(crudo, dict) or not ("grid" in crudo or "medios_pago" in crudo):
        raise SystemExit("Este archivo no parece un cierre de caja de Cuenti (no trae «grid» ni «medios_pago»). "
                         "Pida al usuario el archivo que descarga la pantalla del cierre con «Descargar JSON para IA».")
    return crudo, meta


class Cierre:
    """Un cierre de caja ya normalizado, con los cálculos del ERP recalculados."""

    def __init__(self, crudo, ruta=None):
        c, self.meta = _extraer(_limpiar(crudo))
        self.c = c
        self.ruta = ruta
        self.pais = str(c.get("pais") or "").lower()
        self.pais_conocido = bool(self.pais)
        self.tolerancia = TOLERANCIA_COLOMBIA if (self.pais in ("", "colombia")) else TOLERANCIA_OTROS
        self.zona = Zona(self.meta.get("zona_horaria"), self.pais or "colombia")
        g = c.get("grid") or {}
        self.ingresos = [self._pago(x) for x in (g.get("ingresos") or [])]
        self.egresos = [self._pago(x) for x in (g.get("egresos") or [])]
        self.anulaciones = [self._pago(x) for x in (g.get("anulaciones_conciliacion") or [])]
        self.recogidas = [self._recogida(x) for x in (c.get("lstRecogida") or [])]
        self.productos = c.get("ventasAgrupadas") or []
        self.lineas = [self._linea(x) for x in (c.get("ventasAgrupadasDetalle") or [])]
        self.medios_guardados = c.get("medios_pago") or []
        self.antiguo = not self.medios_guardados
        self.avisos = []
        self._calcular()

    # --- filas
    def _pago(self, x):
        p = dict(x)
        p["fecha"] = self.zona.fecha(x.get("fecha_registro"))
        p["fecha_factura"] = self.zona.fecha(x.get("fecha_registro_factura"))
        p["valor"] = _num(x.get("valor"))
        p["es_base"] = NOTA_BASE in str(x.get("nota") or "")
        return p

    def _recogida(self, x):
        r = dict(x)
        r["valor"] = _num(x.get("valor"))
        r["fecha"] = self.zona.fecha(x.get("fecha_registro"))
        return r

    def _linea(self, x):
        l = dict(x)
        l["tota_neto"] = _num(x.get("tota_neto"))
        l["cantidad"] = _num(x.get("cantidad"))
        l["cantidad_real"] = _num(x.get("cantidad_real", x.get("cantidad")))
        l["fecha"] = self.zona.fecha(x.get("fecha_registro"))
        return l

    # --- cálculos
    def esta_descuadrado(self, valor):
        return abs(valor) > self.tolerancia

    def _calcular(self):
        c = self.c
        self.total_recogidas = sum(r["valor"] for r in self.recogidas)
        medios = []
        ids_vistos = set()
        origen = self.medios_guardados
        if not origen:  # cierre antiguo sin medios_pago: se arman desde los pagos
            nombres = {}
            for p in self.ingresos + self.egresos:
                nombres.setdefault(p.get("id_medio_pago"), p.get("nombre_medio_pago") or "Medio %s" % p.get("id_medio_pago"))
            origen = [{"id_medio_pago": i, "nombre_medio_pago": n, "valor_empleado": None} for i, n in sorted(nombres.items(), key=lambda t: (t[0] is None, t[0]))]
        for m in origen:
            i = m.get("id_medio_pago")
            ids_vistos.add(i)
            sistema = sum(p["valor"] for p in self.ingresos if p.get("id_medio_pago") == i)
            egresos = sum(p["valor"] for p in self.egresos if p.get("id_medio_pago") == i)
            avances = self.total_recogidas if i == ID_EFECTIVO else 0.0
            contado = m.get("valor_empleado")
            esperado = sistema - avances - egresos
            tiene_conteo = contado is not None
            contado_n = _num(contado)
            dif = contado_n - esperado if tiene_conteo else None
            medios.append({
                "id": i, "nombre": m.get("nombre_medio_pago") or "Medio %s" % i, "sistema": sistema, "egresos": egresos, "avances": avances,
                "esperado": esperado, "contado": contado_n if tiene_conteo else None, "diferencia": dif,
                "descuadre": (self.esta_descuadrado(dif) if dif is not None else None),
                "guardado": {"sistema": m.get("valor_sistema"), "egresos": m.get("valor_sistema_egresos"), "contado": m.get("valor_empleado"),
                             "avances": m.get("total_avances"),
                             "diferencia": m.get("diferencia_total") if i == ID_EFECTIVO else m.get("diferencia_ingreso"),
                             "descuadre": m.get("descuedre")},
                "n_pagos": sum(1 for p in self.ingresos if p.get("id_medio_pago") == i),
            })
        self.medios = medios
        # pagos de medios que no están en la lista de medios del cierre (no suman a ningún total del ERP)
        self.pagos_sin_medio = [p for p in self.ingresos + self.egresos if p.get("id_medio_pago") not in ids_vistos]
        self.total_ingresos = sum(m["sistema"] for m in medios)
        self.total_salidas = sum(m["egresos"] for m in medios)
        self.total_descuadre = sum(m["diferencia"] for m in medios if m["diferencia"] is not None)
        self.descuadre = self.esta_descuadrado(self.total_descuadre)
        self.base = sum(p["valor"] for p in self.ingresos if p["es_base"])
        ef = next((m for m in medios if m["id"] == ID_EFECTIVO), None)
        self.efectivo = ef
        self.efectivo_esperado = ef["esperado"] if ef else None
        self.efectivo_contado = ef["contado"] if ef else None
        self.propina = _num(c.get("totaPropinaIng"))
        self.domicilio = _num(c.get("totalDomiciliosIng"))
        self.total_ventas = sum(_num(p.get("tota_neto")) for p in self.productos)
        self.total_ventas_lineas = sum(l["tota_neto"] for l in self.lineas)
        self.abonos = [p for p in self.ingresos if self._es_abono(p)]
        self.total_abonos = sum(p["valor"] for p in self.abonos)
        self._puente_y_creditos()

    def _es_abono(self, p):
        """Mismo criterio del ERP: pago recibido un día distinto al de su factura (y que sí tenga fecha de factura)."""
        if "es_abono" in p:
            return bool(p["es_abono"])
        return bool(p["fecha"] and p["fecha_factura"] and p["fecha"].date() != p["fecha_factura"].date())

    def _puente_y_creditos(self):
        """Une ventas y pagos por factura: saldo por cobrar de cada factura de la ventana y el «puente» ventas → ingresos."""
        facturas = {}
        for l in self.lineas:
            if l.get("tipoDocumento") not in DOCUMENTOS_VENTA or l.get("id_transacion") is None:
                continue
            f = facturas.setdefault(l["id_transacion"], {"id_transacion": l["id_transacion"], "n_transacion": l.get("n_transacion"),
                                                         "nFactura": l.get("nFactura"), "venta": 0.0, "pagado": 0.0, "lineas": [], "pagos": [],
                                                         "fecha": l["fecha"]})
            f["venta"] += l["tota_neto"]
            f["lineas"].append(l)
        for p in self.ingresos:
            if p.get("id_transacion") is not None and p["id_transacion"] in facturas:
                facturas[p["id_transacion"]]["pagado"] += p["valor"]
                facturas[p["id_transacion"]]["pagos"].append(p)
        for f in facturas.values():
            f["saldo"] = round(f["venta"] - f["pagado"], 2)
        self.facturas = facturas
        self.creditos_calculados = sorted([f for f in facturas.values() if f["saldo"] > 1], key=lambda f: _num(f.get("nFactura")))
        self.total_creditos_calculado = round(sum(f["saldo"] for f in self.creditos_calculados), 2)
        self.total_creditos_guardado = _num(self.c.get("total_deuda"))
        pagos_facturas = sum(f["pagado"] for f in facturas.values())
        pagos_ids = {p.get("id_transacion") for p in self.ingresos if p.get("id_transacion") in facturas}
        otros = [p for p in self.ingresos if p.get("id_transacion") not in facturas]
        sin_detalle = [p for p in otros if not p["es_base"] and not self._es_abono(p) and p.get("id_transacion") is not None
                       and p.get("tipoDocumento") in DOCUMENTOS_VENTA + (None,)]
        self.n_pagos_sin_detalle = len(sin_detalle)
        valor_sin_detalle = sum(p["valor"] for p in sin_detalle)
        self.puente = {
            "ventas": self.total_ventas_lineas if self.lineas else self.total_ventas,
            "pagos_facturas_ventana": pagos_facturas,
            "por_cobrar": sum(f["saldo"] for f in facturas.values() if f["saldo"] > 1),
            "abonos_otras_ventas": sum(p["valor"] for p in otros if not p["es_base"] and self._es_abono(p)),
            "pagadas_en_otro_cierre": 0.0,               # la llena descontar_pagadas
            "base": self.base,
            "pagos_sin_detalle": valor_sin_detalle,      # pagos de una venta cuyas líneas no llegaron: no son «otros ingresos»
            "otros_sin_factura": sum(p["valor"] for p in otros if not p["es_base"] and not self._es_abono(p)) - valor_sin_detalle,
            "n_facturas": len(facturas),
        }
        self.puente["ingresos"] = self.total_ingresos
        self.n_pagadas_en_otro = 0

    def descontar_pagadas(self, pagadas):
        """Ventas de días anteriores al cierre que ya se pagaron en otro cierre (lo sabe Cuenti, no este archivo): aquí no tienen pago, pero no se deben."""
        fuera = [f for f in self.creditos_calculados if f["id_transacion"] in pagadas]
        if not fuera:
            return
        self.creditos_calculados = [f for f in self.creditos_calculados if f["id_transacion"] not in pagadas]
        self.total_creditos_calculado = round(sum(f["saldo"] for f in self.creditos_calculados), 2)
        self.n_pagadas_en_otro = len(fuera)
        self.puente["por_cobrar"] = self.total_creditos_calculado
        self.puente["pagadas_en_otro_cierre"] = round(sum(f["saldo"] for f in fuera), 2)
        self.calcular_avisos()

    def creditos_de_antes(self):
        """Facturas con saldo en este archivo y fecha anterior al día en que empieza el cierre: sus pagos pueden estar en otro."""
        inicio = self.ventana()["fecha_i"]
        return [f for f in self.creditos_calculados if inicio and f["fecha"] and f["fecha"].date() < inicio.date()]

    def otros_ingresos(self):
        """(rótulo, valor) de la última fila del puente: los pagos cuya factura no llegó se nombran como lo que son."""
        p = self.puente
        rotulo = "Otros ingresos sin factura"
        if p["pagos_sin_detalle"]:
            rotulo = "Pagos de ventas sin el detalle de su factura" + (" y otros ingresos" if p["otros_sin_factura"] else "")
        return rotulo, p["pagos_sin_detalle"] + p["otros_sin_factura"]

    # --- ventana y datos de contexto
    def ventana(self):
        c = self.c
        return {k: self.zona.fecha(c.get(k)) for k in ("fecha_i", "fecha_f", "fecha_minima_venta", "fecha_maxima_venta", "fecha_conciliacion")}

    @property
    def tiene_detalle_ventas(self):
        v = self.c.get("tiene_detalles_venta")
        return True if v is None else bool(v)

    def cajero(self):
        return self.c.get("nombre_empleado") or ("Todos" if self.c.get("id_empleado") == 0 else "—")

    # --- verificaciones: lo recalculado contra lo que dejó guardado el ERP
    def verificaciones(self):
        c = self.c
        res = []

        def chk(nombre, recalculado, guardado, tol=0.01, nota=""):
            if guardado is None:
                return
            ok = abs(_num(recalculado) - _num(guardado)) <= tol
            res.append({"nombre": nombre, "recalculado": recalculado, "guardado": guardado, "ok": ok, "nota": nota})

        if self.antiguo:
            return res
        for m in self.medios:
            g = m["guardado"]
            chk("Sistema de «%s»" % m["nombre"], m["sistema"], g["sistema"])
            if m["id"] == ID_EFECTIVO:
                chk("Recogidas en efectivo", m["avances"], g["avances"])
            if m["diferencia"] is not None and g["diferencia"] is not None and m["id"] != ID_BONOS:
                chk("Diferencia de «%s»" % m["nombre"], m["diferencia"], g["diferencia"])
        chk("Total ingresos del sistema", self.total_ingresos, c.get("total_ingresos_sistemas"))
        chk("Total salidas de efectivo", self.total_salidas, c.get("total_salidas_sistema"))
        chk("Total descuadre (suma neta)", self.total_descuadre, c.get("total_descuadre"))
        chk("Base de caja", self.base, c.get("total_base_caja"))
        chk("Total recogidas", self.total_recogidas, c.get("total_recogidas"))
        if self.efectivo is not None:
            chk("Efectivo del sistema (ingresos − recogidas)", self.efectivo["sistema"] - self.total_recogidas, c.get("totalEfectivoSistema"))
        if self.productos:
            chk("Total ventas por producto", self.total_ventas, c.get("totalVentasAgrupadas"))
        chk("Total abonos a créditos", self.total_abonos, c.get("totalAbonosCreditos"), tol=0.5)
        if c.get("descuadre") is not None:
            ok = bool(c.get("descuadre")) == self.descuadre
            res.append({"nombre": "Bandera de descuadre general", "recalculado": "SI" if self.descuadre else "NO", "guardado": "SI" if c.get("descuadre") else "NO", "ok": ok, "nota": ""})
        return res

    # --- avisos de calidad (se dicen antes de las cifras)
    def calcular_avisos(self):
        a = []
        c = self.c
        if self.antiguo:
            a.append("Este cierre no trae el detalle por medio de pago (es de un modelo anterior de Cuenti). Se arma desde los pagos, pero el conteo del cajero por medio no está.")
        if not self.pais_conocido:
            a.append("El cierre no dice el país; se asume Colombia (tolerancia de ±$ 500).")
        if not self.tiene_detalle_ventas:
            a.append("Este cierre se grabó SIN detalle de ventas (el período superó 15 días): propina, domicilios y créditos en $ 0 no significan que no hubo.")
        elif self.n_pagos_sin_detalle:
            a.append("No llegó el detalle de las facturas de %d pago(s) por %s: son pagos de ventas, no «otros ingresos»; falta el detalle, no la plata." %
                     (self.n_pagos_sin_detalle, dinero(self.puente["pagos_sin_detalle"])))
        if self.total_creditos_calculado > 1 and self.total_creditos_guardado < 0.01 and self.tiene_detalle_ventas:
            a.append("El cierre guardado dice «Total Créditos: $ 0», pero %d factura(s) de la venta del cierre quedaron con saldo por cobrar: %s en total (ver «créditos»)." %
                     (len(self.creditos_calculados), dinero(self.total_creditos_calculado)))
        sin_conteo = [m for m in self.medios if m["sistema"] > 0 and m["id"] != ID_BONOS and (m["contado"] is None or m["contado"] == 0) and m["diferencia"] is not None and abs(m["diferencia"]) > self.tolerancia]
        for m in sin_conteo:
            a.append("«%s» tiene %s en el sistema y el conteo del cajero es $ 0 (o no existe). Puede ser un medio que no se muestra en pantalla al cajero por reglas internas de Cuenti; su valor sí entra en los totales." % (m["nombre"], dinero(m["sistema"])))
        if self.pagos_sin_medio:
            a.append("%d pago(s) por %s son de un medio que no está en la lista de medios del cierre y por eso no suman a ningún total." % (len(self.pagos_sin_medio), dinero(sum(p["valor"] for p in self.pagos_sin_medio))))
        if _num(c.get("diferenciaHoras")) > 24:
            a.append("Los pagos del cierre abarcan %s horas (más de 24): propina y domicilio pueden no corresponder exactamente a este cierre." % numero(c.get("diferenciaHoras"), 0))
        sin_fecha = [p for p in self.ingresos if p["fecha_factura"] is None and not p["es_base"] and p.get("id_transacion") is None]
        if sin_fecha:
            a.append("%d pago(s) no tienen fecha de factura (anticipos, abonos sin factura o la base): el ERP no puede decir de qué día son." % len(sin_fecha))
        if self.pagos_sin_medio == [] and self.total_ventas_lineas and self.productos and abs(self.total_ventas_lineas - self.total_ventas) > 1:
            a.append("El total de ventas por producto (%s) no coincide con el de ventas por factura (%s)." % (dinero(self.total_ventas), dinero(self.total_ventas_lineas)))
        malas = [v for v in self.verificaciones() if not v["ok"]]
        if malas:
            a.append("%d dato(s) guardados por el ERP no coinciden con lo recalculado desde las grillas (ver «comprobaciones»): %s." % (len(malas), "; ".join(v["nombre"] for v in malas[:4])))
        if c.get("id_empleado") == 0:
            a.append("Es un cierre de TODOS los cajeros (no de uno solo).")
        if c.get("id_banco"):
            a.append("Es un cierre filtrado por banco «%s»: no incluye los pagos de otros bancos." % (c.get("nombre_banco") or c.get("id_banco")))
        self.avisos = a
        return a


def datos_resumen(c):
    """Las cifras del resumen claro (dinero recibido y descuadres). Las usan el texto, el HTML y el Excel para que digan lo mismo."""
    p = c.puente
    total = c.total_ingresos
    por_medio = sorted([{"nombre": m["nombre"], "valor": m["sistema"], "pagos": m["n_pagos"], "pct": (m["sistema"] / total * 100) if total else 0.0}
                        for m in c.medios if m["sistema"]], key=lambda x: -x["valor"])
    if c.lineas and c.tiene_detalle_ventas:
        origen = [("Ventas de este período cobradas", p["pagos_facturas_ventana"]), ("Abonos de ventas de otros días", p["abonos_otras_ventas"]),
                  ("Base de caja (no es venta)", p["base"]), c.otros_ingresos()]
    else:  # sin detalle de ventas no se puede separar lo cobrado del período
        resto = total - c.base - c.total_abonos
        origen = [("Pagos de ventas", resto), ("Abonos de ventas de otros días", c.total_abonos), ("Base de caja (no es venta)", c.base)]
    con_dif = [m for m in c.medios if m["diferencia"] is not None and abs(m["diferencia"]) > 0.005]
    descuadres = [{"nombre": m["nombre"], "diferencia": m["diferencia"], "esperado": m["esperado"], "contado": m["contado"], "fuera": c.esta_descuadrado(m["diferencia"]),
                   "tipo": "SOBRANTE" if m["diferencia"] > 0 else "FALTANTE"} for m in con_dif]
    fuera = [d for d in descuadres if d["fuera"]]
    con_conteo = [m for m in c.medios if m["contado"] is not None]
    sin_conteo = not con_conteo
    if sin_conteo:
        veredicto = "NO SE PUEDE DECIR SI LA CAJA CUADRA: el archivo no trae el conteo del cajero"
    elif fuera and c.descuadre:
        veredicto = "HAY DESCUADRE"
    elif fuera:
        veredicto = "HAY DESCUADRE EN VARIOS MEDIOS (se compensan entre sí)"
    elif descuadres:
        veredicto = "LA CAJA CUADRA (diferencias pequeñas dentro de la tolerancia)"
    else:
        veredicto = "LA CAJA CUADRA EXACTO"
    ef = c.efectivo
    return {"recibido": total, "n_pagos": len(c.ingresos), "por_medio": por_medio, "origen": origen, "propina": c.propina, "domicilio": c.domicilio,
            "salidas": c.total_salidas, "recogidas": c.total_recogidas, "base": c.base,
            "efectivo_esperado": ef["esperado"] if ef else None, "efectivo_contado": ef["contado"] if ef else None, "efectivo_diferencia": ef["diferencia"] if ef else None,
            "descuadres": descuadres, "sin_conteo": sin_conteo, "neto": c.total_descuadre, "descuadre_general": c.descuadre, "tolerancia": c.tolerancia, "veredicto": veredicto,
            "cuadra": (not fuera) and not sin_conteo, "por_cobrar": c.total_creditos_calculado, "n_por_cobrar": len(c.creditos_calculados)}


def resumen_corto(c):
    """El resumen claro en pocas líneas: cuánto dinero se recibió, de dónde vino, qué salió y cómo quedan los descuadres."""
    d = datos_resumen(c)
    L = []
    L.append("DINERO RECIBIDO: %s en %d pago(s)%s." % (dinero(d["recibido"]), d["n_pagos"], "" if abs(d["base"]) < 0.005 else
             ", incluida la base de caja de %s; sin la base, %s" % (dinero(d["base"]), dinero(d["recibido"] - d["base"]))))
    if d["por_medio"]:
        L.append("  Por medio de pago: " + " · ".join("%s %s (%s%%)" % (m["nombre"], dinero(m["valor"]), numero(m["pct"], 0)) for m in d["por_medio"]))
    L.append("  De dónde viene: " + " + ".join("%s %s" % (t.lower() if i else t, dinero(v)) for i, (t, v) in enumerate(d["origen"]) if abs(v) > 0.005 or i == 0))
    if d["propina"] or d["domicilio"]:
        L.append("  (la propina %s y los domicilios %s ya vienen incluidos dentro de esos pagos)" % (dinero(d["propina"]), dinero(d["domicilio"])))
    L.append("SALIDAS DE CAJA: efectivo pagado %s · recogidas %s." % (dinero(d["salidas"]), dinero(d["recogidas"])))
    if d["efectivo_esperado"] is not None:
        if d["efectivo_contado"] is None:
            L.append("EFECTIVO QUE DEBÍA HABER EN CAJA: %s (no hay conteo del cajero en el archivo)." % dinero(d["efectivo_esperado"]))
        else:
            L.append("EFECTIVO QUE DEBÍA HABER EN CAJA: %s · se contaron %s (diferencia %s)." % (dinero(d["efectivo_esperado"]), dinero(d["efectivo_contado"]), con_signo(d["efectivo_diferencia"])))
    if d["sin_conteo"]:
        L.append("DESCUADRES: no se pueden calcular, porque el archivo no trae lo que contó el cajero en cada medio.")
    elif not d["descuadres"]:
        L.append("DESCUADRES: ninguno. Lo contado coincide con lo esperado en todos los medios.")
    else:
        for x in d["descuadres"]:
            L.append("DESCUADRE · %s en «%s»: %s (esperado %s, contado %s)%s." % (x["tipo"], x["nombre"], dinero(abs(x["diferencia"])), dinero(x["esperado"]), dinero(x["contado"]),
                                                                                  "" if x["fuera"] else " — dentro de la tolerancia"))
        L.append("  Suma neta de las diferencias: %s (tolerancia ±%s)." % (con_signo(d["neto"]), dinero(d["tolerancia"])))
    L.append("RESULTADO: %s." % d["veredicto"])
    if d["por_cobrar"] > 1:
        L.append("POR COBRAR (no es dinero recibido): %s en %d factura(s) con saldo." % (dinero(d["por_cobrar"]), d["n_por_cobrar"]))
    if c.n_pagadas_en_otro:
        L.append("VENTAS DE DÍAS ANTERIORES YA PAGADAS: %s en %d factura(s) de este archivo se pagaron en otro cierre; no se deben." %
                 (dinero(c.puente["pagadas_en_otro_cierre"]), c.n_pagadas_en_otro))
    return L


def cargar(ruta):
    p = Path(ruta)
    if not p.exists():
        raise SystemExit("No encuentro el archivo: %s" % ruta)
    try:
        texto = p.read_text(encoding="utf-8-sig")
        crudo = json.loads(texto)
    except ValueError as e:
        raise SystemExit("El archivo no es un JSON válido (%s). Debe ser el que descarga la pantalla del cierre con «Descargar JSON para IA»." % e)
    cierre = Cierre(crudo, str(p))
    cierre.calcular_avisos()
    return cierre


def principal(argv):
    if len(argv) < 2:
        raise SystemExit("Uso: python <script>.py cierre.json")
    return argv[1]


if __name__ == "__main__":
    c = cargar(principal(sys.argv))
    print(c.cajero(), dinero(c.total_ingresos), con_signo(c.total_descuadre))

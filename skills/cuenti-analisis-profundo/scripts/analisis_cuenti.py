"""Análisis completo del Excel de Cuenti: tablas, ABC/Pareto, matriz estrella-vaca, canasta de compra, crecimiento, horarios y hallazgos.

`analizar(datos)` devuelve un dict con las tablas (DataFrames) y la lista de hallazgos clasificados en
«logro» (música para los oídos), «oportunidad» y «alerta». Cada hallazgo trae título, detalle con cifras reales y una acción sugerida.
Todo se calcula solo con lo que trae el archivo; si falta una columna, ese análisis se omite.
"""
import collections
import itertools
import re

import numpy as np
import pandas as pd

import cuenti_lib as cl

VENTA = "T.Neto antes de impuestos"


def _dias_plural(dia):
    """«Sábado» -> «sábados»; lunes a viernes no cambian."""
    t = dia.lower()
    return t + "s" if t in ("sábado", "domingo") else t


def _n(n, uno, varios):
    """«1 línea» / «3 líneas»."""
    return "%s %s" % (format(n, ","), uno if n == 1 else varios)


def _sin_vacios(t):
    """Quita el grupo «(sin dato)» de una tabla: no es una zona, un medio de pago ni una generación y no debe salir como «el mejor»."""
    return t[t.index != "(sin dato)"]


def _d(v, m):
    return cl.dinero(v, m)


def _p(v, dec=1):
    return "%s%%" % cl.numero(v, dec)


def _mitades(vd):
    """(None, fecha que parte el período en dos mitades); None si el período es muy corto. Cada grupo se marca con 1
    (primera mitad: fecha <= mitad) o 2 en vd.crecimiento."""
    if not vd.tiene("Fecha"):
        return None
    ini, fin = vd.fecha_min(), vd.fecha_max()
    if (fin - ini).days < 13:
        return None
    return None, ini + (fin - ini) / 2


def tabla_abc(vd, columna="Producto"):
    """Ranking con participación acumulada y clase ABC (A hasta 80 %, B hasta 95 %, C el resto) y margen."""
    g = vd.por_grupo(columna)
    if g.empty:
        return g
    g = g[g["Venta"] > 0].copy()  # sin venta (obsequios, insumos de un servicio) o solo devoluciones: no entran al ABC
    if g.empty:
        return g
    total = g["Venta"].sum()
    g["Participación %"] = g["Venta"] / total * 100
    g["Acumulado %"] = g["Venta"].cumsum() / total * 100 if total else 0
    g["Clase"] = np.where(g["Acumulado %"] - g["Participación %"] < 80, "A", np.where(g["Acumulado %"] - g["Participación %"] < 95, "B", "C"))
    if "Utilidad" not in g and vd.tiene("T.Costo"):
        costo = vd.costo_por(columna)
        g["Costo"] = costo
        g["Utilidad"] = g["Venta"] - g["Costo"]
    return g


def matriz_estrellas(abc):
    """Clasifica los productos que más venden en estrella, vaca, interrogante o perro (mediana de venta y de margen)."""
    if abc.empty or "Margen %" not in abc.columns or len(abc) < 6:
        return pd.DataFrame()
    base = abc.head(40).dropna(subset=["Venta", "Margen %"]).copy()  # productos sin venta (margen indefinido) no se clasifican
    if len(base) < 6:
        return pd.DataFrame()
    if base["Margen %"].max() - base["Margen %"].min() < 5:  # todos con el mismo margen (p. ej. servicios al 100 %): los cuadrantes no dicen nada
        return pd.DataFrame()
    mv, mm = base["Venta"].median(), base["Margen %"].median()
    def clase(f):
        alto_v, alto_m = f["Venta"] >= mv, f["Margen %"] >= mm
        return "Estrella" if alto_v and alto_m else ("Vaca (vende mucho, deja poco)" if alto_v else ("Interrogante (deja mucho, vende poco)" if alto_m else "Perro (vende y deja poco)"))
    base["Cuadrante"] = base.apply(clase, axis=1)
    base.attrs["mediana_venta"], base.attrs["mediana_margen"] = mv, mm
    return base


def mapa_calor(vd):
    if "Día de la semana" not in vd.columnas or "Hora" not in vd.columnas:
        return pd.DataFrame()
    t = vd.mapa_calor()
    return t.reindex([x for x in cl.DIAS if x in t.index])


def canasta(vd, max_prod=60, minimo=3):
    """Pares de productos que se compran en la misma factura: facturas, soporte, confianza y lift.
    Lo que se entrega sin cobro (insumos de un servicio, obsequios) no es un combo: solo líneas con venta."""
    if "Documento" not in vd.columnas or "Producto" not in vd.columnas:
        return pd.DataFrame(), 0
    frec, pares, n_docs = vd.canasta_datos(max_prod)
    filas = []
    for (a, b), c in pares.items():
        if c >= minimo:
            lift = (c / n_docs) / ((frec[a] / n_docs) * (frec[b] / n_docs))
            filas.append({"Producto A": a, "Producto B": b, "Facturas juntas": c, "% de facturas de A": c / frec[a] * 100,
                          "% de facturas de B": c / frec[b] * 100, "Lift": lift})
    t = pd.DataFrame(filas)
    if not t.empty:
        t = t.sort_values(["Facturas juntas", "Lift"], ascending=False).reset_index(drop=True)
    return t, n_docs


def ticket(vd):
    if "Documento" not in vd.columnas:
        return None
    t = vd.totales_documento()
    t = t[t > 0]
    if t.empty:
        return None
    t = t.sort_values(ascending=False)
    n10 = max(1, int(round(len(t) * 0.1)))
    return {"serie": t, "media": float(t.mean()), "mediana": float(t.median()), "p90": float(t.quantile(0.9)),
            "aporte_top10": float(t.head(n10).sum() / t.sum() * 100), "documentos": int(len(t))}


def clientes(df):
    if "Cliente" not in df or "Documento" not in df:
        return pd.DataFrame()
    c = df[df["Cliente"].notna() & ~df["Cliente"].map(cl.es_cliente_generico)]
    if c.empty:
        return pd.DataFrame()
    g = c.groupby("Cliente").agg(Venta=(VENTA, "sum"), Documentos=("Documento", "nunique"))
    g["Ticket"] = g["Venta"] / g["Documentos"]
    g["Participación %"] = g["Venta"] / df[VENTA].sum() * 100
    if "Fecha" in c:
        g["Última compra"] = c.groupby("Cliente")["Fecha"].max()
    return g.sort_values("Venta", ascending=False)


def crecimiento(vd, columna, mitades):
    """Venta de cada grupo en la segunda mitad frente a la primera: variación en dinero y en %."""
    if mitades is None or columna not in vd.columnas:
        return pd.DataFrame()
    _, mitad = mitades
    t = vd.crecimiento(columna, mitad)
    for k in (1, 2):
        if k not in t.columns:
            t[k] = 0.0
    t = t.rename(columns={1: "Primera mitad", 2: "Segunda mitad"})
    t["Cambio"] = t["Segunda mitad"] - t["Primera mitad"]
    t["Cambio %"] = np.where(t["Primera mitad"] > 0, t["Cambio"] / t["Primera mitad"].replace(0, np.nan) * 100, np.nan)
    return t.sort_values("Cambio", ascending=False)


def _concepto(nota):
    """Idea principal de una nota libre: sin fechas ni números ni signos («Esperando 2026-10-08 07:15:38» -> «Esperando»)."""
    if not isinstance(nota, str):
        return None
    t = re.sub(r"\d{1,4}[-/.:]\d{1,2}([-/.:]\d{1,4})?( \d{1,2}:\d{2}(:\d{2})?)?", " ", nota)
    t = re.sub(r"[\d:;,\-_/\.]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" :.-")
    return t[:40] if len(t) >= 3 else None


def _h(lista, tipo, titulo, detalle, accion, impacto=None, puntaje=50):
    lista.append({"tipo": tipo, "titulo": titulo, "detalle": detalle, "accion": accion, "impacto": impacto, "puntaje": puntaje})


def analizar(d, top=15):
    df, m, vd = d.detalle, d.moneda, d.vista
    if VENTA not in vd.columnas:
        raise SystemExit("El archivo no trae la columna «%s»." % VENTA)
    ind = vd.indicadores()
    A = {"datos": d, "ind": ind, "moneda": m, "tablas": {}, "hallazgos": [], "top": top}
    T, H = A["tablas"], A["hallazgos"]
    venta_total = ind["venta"] or 1.0
    modo_doc = d.es_documentos
    mu = vd.muestra()
    A["muestra"], A["avisos"], A["sin_costo"] = mu, cl.avisos(d), vd.sin_costo()
    mit = _mitades(vd) if mu["tendencias"] else None
    A["mitades"] = mit
    if modo_doc and "Nota" in df.columns:          # archivos por documento del usuario: siempre en la vista plana
        df = df.assign(Concepto=df["Nota"].map(_concepto))
        if df["Concepto"].notna().mean() < 0.3 or df["Concepto"].nunique() < 2:
            df = df.drop(columns="Concepto")
        else:
            d.detalle = df
        vd = d.vista
    if vd.tiene("Fecha"):
        ini, fin = vd.fecha_min(), vd.fecha_max()
        A["periodo"] = {"inicio": ini, "fin": fin, "dias": (fin.normalize() - ini.normalize()).days + 1}
        s = vd.serie("Día").asfreq("D", fill_value=0)
        T["serie_dia"] = pd.DataFrame({"Venta": s, "Media móvil 7 días": s.rolling(7, min_periods=1).mean()})
        sem = vd.serie("Semana")
        sem.index = sem.index.map(lambda p: p.start_time)
        T["serie_semana"] = sem.to_frame("Venta")
    # tablas por dimensión
    for dim in ("Departamento", "Ciudad", "Categoría", "Marca", "Producto", "Medio de pago", "Vendedor", "Cajero", "Centro de costo", "Tipo de cliente", "Generación",
                "Sucursal", "Canal de venta", "Tipo de documento", "Tipo de documento anterior", "Flujo del documento", "Estado del pago", "Clase de cliente", "Ruta", "Zona", "Concepto"):
        g = cl.por_grupo(df[df[dim].notna()], dim) if dim == "Generación" and dim in df else vd.por_grupo(dim)  # generaciones: solo quienes tienen fecha de nacimiento
        if not g.empty:
            T[dim] = g
    # Paralelo por origen: de las ventas reales (facturas, no remisiones) cuánto viene de un Plan Separe, de una remisión o es venta directa
    if "Origen de la venta" in df:
        reales = df
        if "Tipo de documento" in df:
            reales = df[~df["Tipo de documento"].astype(str).map(cl._clave_texto).str.contains("PREFAC|REMIS|COTIZ|PEDIDO", regex=True)]
        g = cl.por_grupo(reales, "Origen de la venta")
        if not g.empty:
            T["Origen de la venta"] = g
    abc = tabla_abc(vd, "Producto")
    # Con insumos entregados sin cobro el costo de un servicio está en otras líneas: el margen de cada producto o categoría no es confiable
    fiable = vd.sin_cobro() is None
    if not abc.empty:
        T["abc_producto"] = abc
        T["matriz"] = matriz_estrellas(abc) if fiable else pd.DataFrame()
    T["mapa_calor"] = mapa_calor(vd)
    cb, n_docs = canasta(vd)
    T["canasta"] = cb
    A["ticket"] = ticket(vd)
    cli = clientes(df)
    if not cli.empty:
        T["clientes"] = cli
    for dim in ("Producto", "Categoría", "Ciudad", "Departamento", "Marca"):
        c = crecimiento(vd, dim, mit)
        if not c.empty:
            T["crecimiento_" + dim] = c
    if vd.tiene("T.Utilidad") and "Producto" in vd.columnas:
        # Vender bajo el costo = cobrar algo, pero menos de lo que costó. Las líneas en $0 con costo (insumos de un servicio, obsequios) van aparte
        T["bajo_costo"] = vd.bajo_costo()
        sg = vd.sin_cobro()
        if sg:
            T["sin_cobro"] = vd.tabla_sin_cobro()
    if vd.hay_negativas():
        T["devoluciones"] = vd.devoluciones()

    verCostos = "margen" in ind
    if ind["venta"] <= 0:  # sin ventas no hay logros ni oportunidades que contar; los porcentajes y rankings no significan nada
        _h(H, "alerta", "El archivo no registra ventas: el total es %s" % _d(0, m), "Todas las filas suman %s antes de impuestos (puede ser un período sin ventas, solo devoluciones o un archivo equivocado)." % _d(ind["venta"], m),
           "Revisa el período y los filtros del informe en Cuenti y vuelve a exportar.", puntaje=99)
        return A
    # ---------------------------------------------------------------- hallazgos
    # Logros (música para los oídos)
    if "abc_producto" in T and len(T["abc_producto"]) >= 3:
        a = T["abc_producto"]
        est = a.iloc[0]
        _h(H, "logro", "«%s» es tu producto estrella" % a.index[0],
           "Vendió %s, el %s de toda la venta%s." % (_d(est["Venta"], m), _p(est["Participación %"]), (" y deja un margen de %s" % _p(est["Margen %"])) if fiable and "Margen %" in a and pd.notna(est.get("Margen %")) and est["Margen %"] < 99.95 else ""),
           "Asegura su disponibilidad (inventario o capacidad de atención) y úsalo como gancho en tus promociones.", puntaje=90)
        n80 = int((a["Acumulado %"] - a["Participación %"] < 80).sum())
        if n80 / len(a) <= 0.5:  # si hacen falta más de la mitad de los productos para llegar al 80 %, la venta no está concentrada
            _h(H, "logro", "Tu regla 80/20: %d de %d productos hacen el 80%% de la venta" % (n80, len(a)),
               "Solo el %s de tu catálogo (%d productos clase A) sostiene el 80%% de lo que vendes." % (_p(n80 / len(a) * 100, 0), n80),
               "Concentra compras, vitrina y atención en esos productos clase A; revisa el resto (ver hoja ABC).", puntaje=80)
    if mu["dias_semana"] and "serie_dia" in T and vd.tiene("Día de la semana"):
        dias = vd.serie("Día de la semana").reindex(cl.DIAS).dropna()
        if len(dias) >= 4:
            mejor, peor = dias.idxmax(), dias.idxmin()
            resto = dias.drop(mejor).mean()
            if resto > 0 and dias.max() / resto >= 1.1:  # con menos de 10 % de diferencia no hay un «mejor día»
                _h(H, "logro", "Los %s son tu mejor día" % _dias_plural(mejor),
                   "Venden %s, %s más que el promedio de los demás días." % (_d(dias.max(), m), _p((dias.max() / resto - 1) * 100, 0)),
                   "Refuerza personal e inventario ese día y programa tus campañas para que lleguen justo antes.", puntaje=70)
            if dias.max() > 0 and dias.min() / dias.max() <= 0.85:
                _h(H, "oportunidad", "Los %s son tu día más flojo" % _dias_plural(peor),
                   "Venden %s, solo el %s de lo que vende tu mejor día." % (_d(dias.min(), m), _p(dias.min() / dias.max() * 100, 0)),
                   "Prueba una promoción o un combo exclusivo de ese día para levantar el piso de tus ventas.", impacto=float(dias.mean() - dias.min()), puntaje=60)
    if mu["horas"] and vd.tiene("Hora"):
        horas = vd.serie("Hora")
        if len(horas) >= 4 and horas.sum() > 0 and horas.max() / horas.sum() >= 1.5 / len(horas):  # si ninguna hora destaca 1,5 veces sobre lo parejo, no hay «hora pico»
            pico = horas.idxmax()
            _h(H, "logro", "Tu hora pico es a las %02d:00" % pico, "Concentra %s de la venta; las 3 horas más fuertes suman el %s." % (_p(horas.max() / horas.sum() * 100), _p(horas.nlargest(3).sum() / horas.sum() * 100, 0)),
               "Ten a tu mejor equipo y todo el stock listo en esa franja.", puntaje=65)
            activas = horas[horas > 0]
            valle = activas.nsmallest(3).sort_index()
            if len(activas) >= 6 and mu["tendencias"] and valle.sum() / horas.sum() < 0.6 * 3 / len(activas):  # si no está claramente por debajo de lo parejo, no es un «valle»
                _h(H, "oportunidad", "Horas valle: %s" % ", ".join("%02d:00" % h for h in valle.index),
                   "En esas horas vendes apenas el %s de tu venta total." % _p(valle.sum() / horas.sum() * 100),
                   "Lanza ofertas de hora feliz, domicilios o combos para mover ese tiempo ocioso.", impacto=float(activas.median() * len(valle) - valle.sum()), puntaje=62)
    sc = A["sin_costo"]
    if verCostos and sc and sc["pct_venta"] >= 10:
        mc = ("; sobre lo que sí tiene costo es %s" % _p(sc["margen_con_costo"])) if sc["margen_con_costo"] is not None else ""
        _h(H, "alerta", "El margen de %s no es confiable: %s de la venta no tiene costo registrado" % (_p(ind["margen"]), _p(sc["pct_venta"], 0)),
           "%d %s (%s) figuran sin costo y cuentan como 100%% de margen%s." % (sc["filas"], sc["unidad"], _d(sc["venta"], m), mc),
           "Carga el costo de esos servicios o productos (o confirma que no tienen) antes de decidir precios con este margen.", impacto=float(sc["venta"]), puntaje=88)
    elif verCostos:
        _h(H, "logro", "Tu margen de utilidad global es %s" % _p(ind["margen"]),
           "De cada %s que vendes antes de impuestos te quedan %s de utilidad bruta (%s en total)." % (_d(100, m), _d(ind["margen"], m), _d(ind["utilidad"], m)),
           ("Defiende ese margen: revisa los descuentos y los costos de lo que más vendes." if modo_doc else
            "Defiende ese margen: revisa los descuentos y negocia con los proveedores de los productos clase A."), puntaje=75)
    cat = T["Categoría"][(T["Categoría"]["Venta"] > 0) & T["Categoría"]["Margen %"].notna() & (T["Categoría"]["Margen %"] < 99.95)] if fiable and "Categoría" in T and "Margen %" in T["Categoría"].columns else None
    if cat is not None and len(cat) >= 2:  # con una sola categoría con venta no hay «la más rentable»
        c = cat.sort_values("Margen %", ascending=False)
        mej = c.iloc[0]
        _h(H, "logro", "«%s» es tu categoría más rentable" % c.index[0],
           "Deja un margen de %s con el %s de la venta." % (_p(mej["Margen %"]), _p(mej["Participación %"])),
           "Si aún pesa poco, es la categoría ideal para impulsar con exhibición y combos." if mej["Participación %"] < 25 else "Cuídala: es la que más aporta a tu utilidad.", puntaje=68)
    if "crecimiento_Producto" in T:
        c = T["crecimiento_Producto"]
        sube = c[c["Cambio"] > 0].head(3)
        if len(sube):
            f = sube.iloc[0]
            _h(H, "logro", "«%s» viene creciendo" % sube.index[0],
               "Pasó de %s a %s entre la primera y la segunda mitad del período (%s)." % (_d(f["Primera mitad"], m), _d(f["Segunda mitad"], m), ("+" + _p(f["Cambio %"], 0)) if pd.notna(f["Cambio %"]) else "producto nuevo"),
               "Dale más espacio, revisa que no se agote y busca qué lo impulsó para repetirlo.", impacto=float(f["Cambio"]), puntaje=85)
        if "crecimiento_Ciudad" in T and (_sin_vacios(T["crecimiento_Ciudad"])["Cambio"] > 0).any():
            cc = _sin_vacios(T["crecimiento_Ciudad"])
            f = cc.iloc[0]
            _h(H, "logro", "%s es la zona que más crece" % cc.index[0], "Sumó %s más en la segunda mitad del período que en la primera." % _d(f["Cambio"], m),
               "Replica allí lo que funciona y evalúa reforzar la logística o la publicidad en esa zona.", impacto=float(f["Cambio"]), puntaje=72)
    mp = _sin_vacios(T["Medio de pago"]) if "Medio de pago" in T else None
    if mp is not None:
        mp = mp[["CRED" not in cl._clave_texto(i) for i in mp.index]]  # «Crédito» es venta a plazo, no un medio de pago que recomendar
    if mp is not None and len(mp) >= 2:
        l = mp.iloc[0]
        _h(H, "logro", "«%s» es tu medio de pago preferido" % mp.index[0], "Concentra el %s de tus ventas." % _p(l["Participación %"]),
           "Asegura que ese medio funcione siempre y evalúa incentivos para los medios más baratos de recaudar.", puntaje=45)
    fl = T.get("Flujo del documento")
    if fl is not None and len(fl) >= 2:
        # Documentos que vienen de otro documento (Plan Separe, Remisión, Pedido, Cotización…): el que más pesa
        enc = fl[[not str(i).endswith(" directa") for i in fl.index]]
        if len(enc) and enc["Venta"].iloc[0] > 0:
            l = enc.iloc[0]
            _h(H, "logro", "El %s del valor viene de «%s»" % (_p(l["Participación %"]), enc.index[0]),
               "Son %s en %s, frente a %s de documentos directos (sin documento anterior)." % (_d(l["Venta"], m), _n(int(l["Documentos"]), "documento", "documentos") if "Documentos" in fl else "documentos",
                                                                                          _p(fl[[str(i).endswith(" directa") for i in fl.index]]["Participación %"].sum())),
               "Mira cuánto tardan en pasar de un documento al siguiente (por ejemplo de remisión a factura) y que no queden documentos sin cerrar. Una remisión facturada aparece en dos grupos: no los sumes como ventas distintas.", impacto=float(l["Venta"]), puntaje=58)
    tk = A["ticket"]
    if tk:
        _h(H, "logro", "Tu factura promedio es de %s" % _d(tk["media"], m),
           ("La mitad de tus facturas supera %s; el 10%% de las facturas más grandes aporta el %s de la venta." % (_d(tk["mediana"], m), _p(tk["aporte_top10"], 0)))
           if tk["documentos"] >= 10 else "Calculado sobre %s." % _n(tk["documentos"], "factura con venta", "facturas con venta"),
           "Sube el ticket con ofertas de «lleva también…» en caja: cada +%s por factura serían %s más en el período." % (_d(tk["media"] * 0.05, m), _d(tk["media"] * 0.05 * tk["documentos"], m)),
           impacto=float(tk["media"] * 0.05 * tk["documentos"]), puntaje=66)
    if "clientes" in T and len(T["clientes"]) >= 5:
        c = T["clientes"]
        rec = c[c["Documentos"] >= 2]
        if len(rec):
            _h(H, "logro", "%d %s ya %s de forma recurrente" % (len(rec), "cliente" if len(rec) == 1 else "clientes", "compra" if len(rec) == 1 else "compran"),
               "Son el %s de los clientes identificados y aportan %s de la venta." % (_p(len(rec) / len(c) * 100, 0), _p(rec["Participación %"].sum(), 1)),
               "Crea un programa de fidelización con ellos: un beneficio por la 3.ª compra suele convertir a los ocasionales.", puntaje=70)
    if "Generación" in T and len(_sin_vacios(T["Generación"])) >= 2:
        g = _sin_vacios(T["Generación"])
        _h(H, "logro", "La generación que más te compra: %s" % g.index[0], "Aporta el %s de la venta con fecha de nacimiento conocida." % _p(g.iloc[0]["Participación %"], 0),
           "Adapta tu comunicación y tus productos a ellos, y prueba qué ofrecerle a la generación que menos compra.", puntaje=50)
    # Oportunidades
    if "canasta" in T and not T["canasta"].empty:
        c = T["canasta"]
        fuertes = c[c["Lift"] >= 1.2]  # con lift cerca de 1 se compran juntos solo por azar o porque son de los más vendidos
        if len(fuertes):
            f = fuertes.iloc[0]
            _h(H, "oportunidad", "Combo sugerido: «%s» + «%s»" % (f["Producto A"], f["Producto B"]),
               "Se compraron juntos en %d facturas; el %s de quienes llevan «%s» también llevan «%s» (lift %s)." % (f["Facturas juntas"], _p(f["% de facturas de A"], 0), f["Producto A"], f["Producto B"], cl.numero(f["Lift"], 1)),
               "Arma un combo con precio especial y ponlos juntos en exhibición o en el menú de caja.", puntaje=88)
        if len(c) > 1:
            _h(H, "oportunidad", "%d pares de productos que se compran juntos" % len(c), "Los 5 principales: %s." % "; ".join("%s + %s (%d)" % (r["Producto A"], r["Producto B"], r["Facturas juntas"]) for _, r in c.head(5).iterrows()),
               "Usa esta lista para combos, ventas sugeridas en caja y para ubicar productos cercanos.", puntaje=60)
    if "abc_producto" in T and verCostos and fiable:
        a = T["abc_producto"]
        if "Margen %" in a.columns:
            mediana = a["Margen %"].median()
            bajos = a.head(15)[a.head(15)["Margen %"] < mediana].copy()
            bajos["Potencial"] = bajos["Venta"] * (mediana - bajos["Margen %"]) / 100
            bajos = bajos[bajos["Potencial"] > 0].sort_values("Potencial", ascending=False)
            if len(bajos):
                tot = float(bajos["Potencial"].sum())
                _h(H, "oportunidad", "Subir el margen de %s %s valdría %s" % (_n(len(bajos), "producto", "productos"), "grande" if len(bajos) == 1 else "grandes", _d(tot, m)),
                   "Productos entre los que más vendes tienen margen por debajo de la mediana (%s): %s. Llevarlos a la mediana, sin perder volumen, sumaría %s." % (_p(mediana), ", ".join("«%s» (%s)" % (i, _p(r["Margen %"])) for i, r in bajos.head(3).iterrows()), _d(tot, m)),
                   "Renegocia costos con el proveedor o ajusta el precio de forma gradual; mide el efecto en unidades.", impacto=tot, puntaje=92)
    if "matriz" in T and not T["matriz"].empty:
        mx = T["matriz"]
        jo = mx[mx["Cuadrante"].str.startswith("Interrogante")].head(3)
        if len(jo):
            _h(H, "oportunidad", "Joyas escondidas: dejan mucho y venden poco", "%s." % ", ".join("«%s» (margen %s, venta %s)" % (i, _p(r["Margen %"]), _d(r["Venta"], m)) for i, r in jo.iterrows()),
               "Dales exhibición, recomiéndalos en caja y pruébalos en combos: cada venta extra te deja más.", puntaje=78)
    if "abc_producto" in T:
        a = T["abc_producto"]
        cola = a[a["Clase"] == "C"]
        if len(cola) >= 5:
            _h(H, "oportunidad", "%d productos (%s del catálogo) apenas aportan el %s de la venta" % (len(cola), _p(len(cola) / len(a) * 100, 0), _p(cola["Participación %"].sum())),
               "Es la cola larga: ocupan inventario y capital de trabajo con poco retorno.", "Depura o liquida los que no rotan y reinvierte ese capital en los productos clase A.", impacto=float(cola["Venta"].sum()), puntaje=58)
    if "crecimiento_Producto" in T:
        c = T["crecimiento_Producto"]
        dorm = c[(c["Primera mitad"] > 0) & (c["Segunda mitad"] <= 0)]
        if len(dorm):
            perd = float(dorm["Primera mitad"].sum())
            _h(H, "alerta", "%s %s" % (_n(len(dorm), "producto", "productos"), "dejó de venderse" if len(dorm) == 1 else "dejaron de venderse"), "Vendían %s en la primera mitad y en la segunda no registran ventas: %s." % (_d(perd, m), ", ".join("«%s»" % i for i in dorm.head(4).index)),
               "Revisa si se agotaron, cambiaron de nombre o salieron de exhibición; si fue por quiebre de stock, es venta perdida.", impacto=perd, puntaje=84)
        cae = c[c["Cambio"] < 0].sort_values("Cambio").head(3)
        if len(cae) and (cae["Primera mitad"] > 0).any():
            f = cae.iloc[0]
            _h(H, "alerta", "«%s» viene cayendo" % cae.index[0], "Bajó de %s a %s (%s)." % (_d(f["Primera mitad"], m), _d(f["Segunda mitad"], m), _p(f["Cambio %"], 0) if pd.notna(f["Cambio %"]) else ""),
               "Investiga la causa: precio, competencia, quiebre de stock o exhibición.", impacto=float(-f["Cambio"]), puntaje=80)
    # Alertas
    if "bajo_costo" in T and not T["bajo_costo"].empty:
        b = T["bajo_costo"]
        perd = float(-b["Pérdida"].sum())
        _h(H, "alerta", "Ventas por debajo del costo: pierdes %s" % _d(perd, m),
           "%s bajo su costo; las que más pierden: %s." % (_n(int(b["Líneas"].sum()), "línea se vendió", "líneas se vendieron"), ", ".join("«%s» (%s)" % (i, _d(-r["Pérdida"], m)) for i, r in b.head(3).iterrows())),
           "Revisa precios de lista, descuentos autorizados y costos desactualizados. Es dinero que se recupera ajustando.", impacto=perd, puntaje=96)
    if "sin_cobro" in T and vd.sin_cobro():
        sg, t = vd.sin_cobro(), T["sin_cobro"]
        _h(H, "alerta", "%s de costo en %d %s facturadas en %s 0" % (_d(sg["costo"], m), sg["filas"], "línea" if sg["filas"] == 1 else "líneas", m),
           "Es el %s de la venta. Los que más pesan: %s. Parecen insumos incluidos en un servicio u obsequios, no ventas bajo el costo." %
           (_p(sg["pct_venta"]), ", ".join("«%s» (%s)" % (i, _d(r["Costo"], m)) for i, r in t.head(3).iterrows())),
           "Confirma que el precio de cada servicio cubre esos insumos; si son obsequios, regístralos como tal para saber cuánto regalas.", impacto=float(sg["costo"]), puntaje=66)
    if "devoluciones" in T:
        dv = T["devoluciones"]
        _h(H, "alerta", "Hay %s con valor negativo (devoluciones o ajustes)" % (_n(len(dv), "documento", "documentos") if modo_doc else _n(len(dv), "línea", "líneas")), "Suman %s." % _d(dv[VENTA].sum(), m),
           "Revisa el motivo de cada devolución y si se concentran en %s." % ("un vendedor, una sucursal o un cliente" if modo_doc else "un producto o vendedor"), impacto=float(-dv[VENTA].sum()), puntaje=70)
    articulos = {"Producto": ("un", "ese"), "Ciudad": ("una", "esa"), "Departamento": ("un", "ese"), "Cliente": ("un", "ese"), "Sucursal": ("una", "esa"),
                 "Canal de venta": ("un", "ese"), "Vendedor": ("un", "ese")}
    for dim in ("Producto", "Ciudad", "Departamento", "Cliente", "Sucursal", "Canal de venta", "Vendedor"):
        t = T.get(dim) if dim != "Cliente" else T.get("clientes")
        if t is not None:
            t = _sin_vacios(t)
        if t is not None and len(t) >= 3:
            p = float(t.iloc[0]["Participación %"])
            if p >= (35 if dim == "Producto" else 55):
                un, ese = articulos[dim]
                _h(H, "alerta", "Dependes demasiado de %s %s: «%s»" % (un, dim.lower(), t.index[0]), "Aporta el %s de la venta." % _p(p),
                   "Diversifica: un cambio en %s %s movería tu negocio entero." % (ese, dim.lower()), puntaje=82)
                break
    # Cartera por cobrar (archivos por documento)
    if "Pendiente por pagar" in df.columns and (df["Pendiente por pagar"].fillna(0) > 0).any():
        pend = df[df["Pendiente por pagar"].fillna(0) > 0]
        total_pend = float(pend["Pendiente por pagar"].sum())
        base = float(df["T.Neto"].sum()) if "T.Neto" in df.columns else venta_total
        venc = ""
        if "Fecha de vencimiento" in pend.columns and "Fecha" in df.columns and df["Fecha"].notna().any():
            vencidas = pend[pend["Fecha de vencimiento"] < df["Fecha"].max()]
            if len(vencidas):
                venc = " %s a la fecha de la última venta del archivo (%s)." % (_n(len(vencidas), "ya estaba vencido", "ya estaban vencidos"), _d(vencidas["Pendiente por pagar"].sum(), m))
        antig = (", el más antiguo lleva %d días" % int(pend["Días pendiente"].max())) if "Días pendiente" in pend.columns and pend["Días pendiente"].fillna(0).max() > 0 else ""
        _h(H, "alerta", "Tienes %s por cobrar en %s" % (_d(total_pend, m), _n(len(pend), "documento", "documentos")),
           "Es el %s de lo facturado%s.%s" % (_p(total_pend / base * 100 if base else 0, 0), antig, venc),
           "Gestiona esta cartera: llama primero a los vencidos, define plazos y cupos y revisa el saldo semanal.", impacto=total_pend, puntaje=86)
    # Dónde se vende (archivos por documento): canal y sucursal
    for dim, nombre, acc in (("Canal de venta", "canal", "Cuídalo y estudia qué hace distinto frente a los demás para replicarlo."),
                             ("Sucursal", "sucursal", "Cuídala y estudia qué hace distinto frente a las demás para replicarlo.")):
        if modo_doc and dim in T and len(_sin_vacios(T[dim])) >= 2:
            g = _sin_vacios(T[dim]).iloc[0]
            _h(H, "logro", "«%s» es tu %s que más vende" % (_sin_vacios(T[dim]).index[0], nombre),
               "Aporta el %s de la venta con %s documentos." % (_p(g["Participación %"], 0), cl.numero(g["Documentos"], 0) if "Documentos" in T[dim].columns else "varios"),
               acc, puntaje=52)
    if modo_doc and "Concepto" in T and len(_sin_vacios(T["Concepto"])) >= 2:
        g = _sin_vacios(T["Concepto"])
        top1 = g.iloc[0]
        ticket_c = (top1["Venta"] / top1["Documentos"]) if "Documentos" in g.columns and top1["Documentos"] else None
        _h(H, "logro", "Lo que más facturas: «%s»" % g.index[0],
           "Aporta el %s de la venta%s." % (_p(top1["Participación %"], 0), (" con un ticket promedio de %s" % _d(ticket_c, m)) if ticket_c else ""),
           "Es el concepto de las notas de tus facturas; si es tu servicio estrella, enfoca allí tu promoción y tu seguimiento.", puntaje=60)
    if "Medio de pago" in T and "Pendiente por pagar" not in df.columns:  # con el saldo pendiente ya hay una alerta de cartera mejor
        cred = [i for i in T["Medio de pago"].index if "CRÉD" in str(i).upper() or "CRED" in str(i).upper()]
        if cred and T["Medio de pago"].loc[cred[0], "Participación %"] >= 15:
            f = T["Medio de pago"].loc[cred[0]]
            _h(H, "alerta", "El %s de tus ventas es a crédito" % _p(f["Participación %"], 0), "Son %s vendidos a crédito; este archivo no indica cuánto sigue sin cobrarse." % _d(f["Venta"], m),
               "Revisa en Cuenti la cartera pendiente: define plazos, cupos y seguimiento semanal de los vencidos.", impacto=float(f["Venta"]), puntaje=74)
    vacios = [(c, vd.nulos_pct(c)) for c in ("Departamento", "Ciudad", "Medio de pago", "Categoría", "Marca") if c in vd.columnas and vd.nulos(c) / vd.filas() > 0.2]
    if vacios:
        _h(H, "alerta", "Datos incompletos: %s" % ", ".join("%s (%s vacío)" % (c, _p(p, 0)) for c, p in vacios), "Limita los análisis por esas columnas.",
           "Completa esos datos en la facturación para que los reportes sean más precisos.", puntaje=40)
    H.sort(key=lambda h: -h["puntaje"])
    return A


def hallazgos_por_tipo(A, tipo, n=None):
    r = [h for h in A["hallazgos"] if h["tipo"] == tipo]
    return r[:n] if n else r

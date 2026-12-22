"""Informe detallado (Markdown y HTML con las imágenes incluidas) a partir del análisis de Cuenti."""
import base64
import html
import os

import cuenti_lib as cl
import analisis_cuenti as an

SECCIONES = [
    ("Tus ventas en el tiempo", ("01_", "62_", "70_")),
    ("Qué vendes: productos estrella y cola larga", ("60_", "63_", "04_ranking_categoria", "05_ranking_marca", "06_ranking_producto", "20_", "40_")),
    ("Dónde vendes", ("02_", "03_")),
    ("Cuándo vendes", ("31_", "32_", "61_")),
    ("Cuánto deja cada factura y cómo te pagan", ("64_", "30_", "71_")),
    ("Quién vende y a quién le vendes", ("07_", "08_", "69_", "67_", "50_", "68_")),
    ("Qué sube, qué baja y qué se compra junto", ("65_", "66_")),
    ("Dónde pierdes plata", ("72_",)),
]
PREGUNTAS = ["¿Cuál era la meta de ventas del período y cómo se compara con lo vendido?", "¿Hubo promociones, cierres, cambios de precio o de personal en estas fechas?",
             "¿Qué productos quiere impulsar y cuáles piensa dejar de vender?", "¿Qué margen mínimo espera por categoría?", "¿Qué decisión va a tomar con este informe (compras, precios, horarios, personal, marketing)?"]


PREGUNTAS_DOC = [PREGUNTAS[0], PREGUNTAS[1], "¿Qué servicios o conceptos quiere impulsar y cuáles piensa dejar de ofrecer?", "¿Qué margen mínimo espera?", PREGUNTAS[4]]


def _bloques(A, graficos):
    d, m, ind, T = A["datos"], A["moneda"], A["ind"], A["tablas"]
    ctx = d.contexto
    B = []
    logros, ops, alertas = (an.hallazgos_por_tipo(A, t) for t in ("logro", "oportunidad", "alerta"))
    B.append(("h1", "Informe de análisis de ventas · %s" % (ctx.get("Empresa") or "Cuenti")))
    B.append(("p", " · ".join(x for x in (ctx.get("Sucursal", ""), "Período: %s" % ctx["Período"] if ctx.get("Período") else "", "Moneda %s" % m) if x)))
    B.append(("h2", "Resumen ejecutivo"))
    dz = ind.get("desglose")
    if dz:        # lo que reconoce el dueño primero: la venta con impuestos; el subtotal y el margen van antes de impuestos
        resumen = "En este período vendiste **%s** con impuestos (subtotal %s + impuestos %s)" % (
            cl.dinero(dz["total_con_impuestos"], m), cl.dinero(dz["subtotal"], m), cl.dinero(dz["impuestos"], m))
        extras = [n for n, k in (("domicilios", "domicilio"), ("propinas", "propina")) if dz.get(k)]
        if extras:
            resumen += "; con %s, el total neto es **%s**" % (" y ".join(extras), cl.dinero(dz["total_neto"], m))
    else:
        resumen = "En este período vendiste **%s** (antes de impuestos)" % cl.dinero(ind["venta"], m)
    if "documentos" in ind:
        resumen += " en **%s facturas**, con una venta promedio de **%s** por factura" % (cl.numero(ind["documentos"]), cl.dinero(ind["ticket"], m))
    if "margen" in ind:
        sc = A.get("sin_costo")
        resumen += " y un margen de utilidad de **%s%%** (%s)%s" % (cl.numero(ind["margen"], 1), cl.dinero(ind["utilidad"], m),
                                                                 " que no es confiable porque parte de la venta no tiene costo registrado (ver los avisos)" if sc and sc["pct_venta"] >= 10 else "")
    B.append(("p", resumen + "."))
    if A.get("avisos"):
        B.append(("h2", "📌 Antes de leer este informe"))
        B.append(("ul", list(A["avisos"])))
    puntos = []
    if logros:
        puntos.append("Lo mejor: %s." % logros[0]["titulo"])
    if ops:
        puntos.append("La mayor oportunidad: %s." % ops[0]["titulo"])
    if alertas:
        puntos.append("Lo más urgente: %s." % alertas[0]["titulo"])
    if puntos:
        B.append(("ul", puntos))
    B.append(("h2", "🌟 Música para tus oídos: lo que está funcionando"))
    B.append(("ol", ["**%s.** %s %s" % (h["titulo"], h["detalle"], "→ " + h["accion"]) for h in logros]) if logros else ("p", "Con los datos de este archivo no hay logros claros que destacar."))
    B.append(("h2", "💡 Dónde está el dinero: oportunidades"))
    B.append(("ol", ["**%s.** %s %s" % (h["titulo"], h["detalle"], "→ " + h["accion"]) for h in ops]) if ops else ("p", "Con los datos de este archivo no se detectaron oportunidades claras."))
    if any(h["impacto"] for h in ops):
        B.append(("p", "_Los impactos son estimaciones independientes entre sí (no se suman) y suponen que lo demás se mantiene igual._"))
    if alertas:
        B.append(("h2", "⚠️ Ojo con esto: alertas"))
        B.append(("ol", ["**%s.** %s %s" % (h["titulo"], h["detalle"], "→ " + h["accion"]) for h in alertas]))
    usados = set()
    for titulo, prefijos in SECCIONES:
        if d.es_documentos and titulo.startswith("Qué vendes"):
            titulo = "Cómo se reparte la venta y cuánto deja"  # sin productos no hay «estrellas» ni «cola larga»
        g = [x for x in graficos if os.path.basename(x["ruta"]).startswith(prefijos) and x["ruta"] not in usados]
        if not g:
            continue
        B.append(("h2", titulo))
        for x in g:
            usados.add(x["ruta"])
            B.append(("img", x["ruta"], x["titulo"], x.get("lectura", "")))
    B.append(("h2", "Plan de acción: 30, 60 y 90 días"))
    for etiqueta, desde, hasta in (("En los próximos 30 días", 85, 200), ("De 30 a 60 días", 70, 85), ("De 60 a 90 días", 0, 70)):
        acc = [h for h in ops + alertas if desde <= h["puntaje"] < hasta][:4]
        if acc:
            B.append(("h3", etiqueta))
            B.append(("ul", ["%s _(por qué: %s)_" % (h["accion"], h["titulo"]) for h in acc]))
    B.append(("h2", "Preguntas para afinar el análisis"))
    B.append(("ul", PREGUNTAS_DOC if d.es_documentos else PREGUNTAS))
    B.append(("h2", "Metodología y límites"))
    B.append(("ul", ["Todo sale del archivo de Cuenti; no se usaron datos externos.", "Venta = T.Neto antes de impuestos." + ("" if d.es_documentos else " ABC: A hasta 80 %, B hasta 95 %, C el resto."),
                     "Los crecimientos comparan la segunda mitad del período con la primera; con períodos cortos conviene no sacar conclusiones de tendencia.",
                     "Las estimaciones de impacto son simples (sin efecto de volumen) y sirven para priorizar, no como promesa."]))
    return B


def _negrita(t):
    out, abierto = [], False
    for trozo in html.escape(t).split("**"):
        out.append(("<strong>%s</strong>" if abierto else "%s") % trozo)
        abierto = not abierto
    return "".join(out).replace("_(", "<em>(").replace(")_", ")</em>")


def escribir(A, graficos, carpeta, nombre="informe_detallado"):
    B = _bloques(A, graficos)
    md, partes = [], []
    css = ("body{font-family:Segoe UI,Arial,sans-serif;max-width:900px;margin:30px auto;padding:0 18px;color:#1f2937;line-height:1.5}h1{color:#265eab}"
           "h2{color:#265eab;border-bottom:2px solid #dce6f4;padding-bottom:4px;margin-top:34px}img{max-width:100%;border:1px solid #e5e7eb;border-radius:6px}"
           ".lectura{color:#5f6b7d;font-size:.92em;margin:2px 0 18px}li{margin-bottom:8px}")
    for b in B:
        k = b[0]
        if k in ("h1", "h2", "h3"):
            md.append("%s %s\n" % ("#" * int(k[1]), b[1]))
            partes.append("<%s>%s</%s>" % (k, html.escape(b[1]), k))
        elif k == "p":
            md.append(b[1] + "\n")
            partes.append("<p>%s</p>" % _negrita(b[1]))
        elif k in ("ul", "ol"):
            md.extend(("- " if k == "ul" else "%d. " % (i + 1)) + x for i, x in enumerate(b[1]))
            md.append("")
            partes.append("<%s>%s</%s>" % (k, "".join("<li>%s</li>" % _negrita(x) for x in b[1]), k))
        elif k == "img":
            md.append("![%s](%s)\n" % (b[2], os.path.relpath(b[1], carpeta)))
            if b[3]:
                md.append("_%s_\n" % b[3])
            with open(b[1], "rb") as f:
                datos = base64.b64encode(f.read()).decode()
            partes.append('<h3>%s</h3><img alt="%s" src="data:image/png;base64,%s"><p class="lectura">%s</p>' % (html.escape(b[2]), html.escape(b[2]), datos, html.escape(b[3])))
    ruta_md = os.path.join(carpeta, nombre + ".md")
    ruta_html = os.path.join(carpeta, nombre + ".html")
    with open(ruta_md, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    with open(ruta_html, "w", encoding="utf-8") as f:
        f.write('<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Informe de análisis de ventas</title><style>%s</style></head><body>%s</body></html>' % (css, "\n".join(partes)))
    return ruta_md, ruta_html

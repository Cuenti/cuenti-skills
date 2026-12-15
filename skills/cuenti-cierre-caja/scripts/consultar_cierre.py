"""Consultas puntuales sobre un cierre de caja de Cuenti, para responder las dudas del cliente con cifras reales del archivo.

Uso: python consultar_cierre.py cierre.json <consulta> [opciones]

Consultas:
  medios                       cuadre por medio de pago (sistema, contado, diferencia)
  explicar [--medio TEXTO]     causas posibles de cada diferencia, de la más a la menos respaldada por el archivo (hipótesis, no hechos)
  ingresos [--medio TEXTO] [--factura N] [--abonos] [--sin-factura] [--clientes]   pagos recibidos
  factura N [--clientes]       una factura completa: productos, pagos y saldo
  egresos | recogidas | anulaciones     salidas de efectivo, retiros del cajón, pagos anulados
  creditos                     facturas con saldo por cobrar (recalculado) y lo que dejó guardado el ERP
  puente                       de las ventas a lo ingresado: por qué ventas y dinero no coinciden
  productos [--top N] [--categoria TEXTO] [--marca TEXTO]   lo vendido
  inventario                   conteo de inventario del cierre, si lo hubo
  comprobaciones               cada dato guardado contra lo recalculado
  buscar TEXTO                 busca en notas, medios, productos y facturas
  campo RUTA                   valor crudo de un campo, por ejemplo: campo total_base_caja   o   campo grid.ingresos.0.valor
  cuadre [--salida X.xlsx] [--sin-clientes]   crea la planilla «cuadre de caja» en Excel y resume el cuadre por medio
Los nombres de clientes solo salen con --clientes (datos personales).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cierre_lib as cl  # noqa: E402
from cierre_lib import con_signo, dinero, fmt_fecha, numero  # noqa: E402


def tabla(filas):
    if len(filas) <= 1:
        print("  (sin registros)")
        return
    anchos = [max(len(str(f[i])) for f in filas) for i in range(len(filas[0]))]
    for k, f in enumerate(filas):
        print("  " + "  ".join(str(x).ljust(anchos[i]) for i, x in enumerate(f)))
        if k == 0:
            print("  " + "  ".join("-" * a for a in anchos))


def coincide(texto, *campos):
    t = (texto or "").lower()
    return not t or any(t in str(c or "").lower() for c in campos)


def numero_factura(p):
    return p.get("nFactura") if p.get("nFactura") not in (None, "") else (("R-%s" % p.get("n_transacion")) if p.get("n_transacion") else "—")


def q_medios(c, a):
    f = [("Medio de pago", "Sistema", "Salidas", "Recogidas", "Esperado", "Contado", "Diferencia", "¿Descuadre?")]
    inactivos = 0
    for m in c.medios:
        if not a.todos and not (m["sistema"] or m["egresos"] or m["contado"]):
            inactivos += 1
            continue
        f.append((m["nombre"], dinero(m["sistema"]), dinero(m["egresos"]), dinero(m["avances"]), dinero(m["esperado"]),
                  dinero(m["contado"]) if m["contado"] is not None else "sin conteo", con_signo(m["diferencia"]) if m["diferencia"] is not None else "—",
                  "—" if m["descuadre"] is None else ("SI" if m["descuadre"] else "NO")))
    tabla(f)
    if inactivos:
        print("\n(%d medio(s) de pago sin movimiento; use --todos para verlos.)" % inactivos)
    print("\nDiferencia = contado − esperado (positivo sobrante, negativo faltante). Esperado en efectivo = sistema − recogidas − salidas. Tolerancia: ±%s." % dinero(c.tolerancia))
    print("Descuadre general (suma neta): %s → %s" % (con_signo(c.total_descuadre), "DESCUADRE" if c.descuadre else "dentro de la tolerancia"))


def q_explicar(c, a):
    medios = [m for m in c.medios if m["diferencia"] is not None and abs(m["diferencia"]) > 0.005 and coincide(a.medio, m["nombre"])]
    if not medios:
        print("No hay diferencias que explicar%s." % (" en ese medio" if a.medio else ""))
        return
    for m in medios:
        signo = "SOBRANTE" if m["diferencia"] > 0 else "FALTANTE"
        print("== %s: %s de %s (%s) ==" % (m["nombre"], signo, dinero(abs(m["diferencia"])), "pasa la tolerancia" if c.esta_descuadrado(m["diferencia"]) else "dentro de la tolerancia"))
        print("  El sistema esperaba %s y se contaron %s." % (dinero(m["esperado"]), dinero(m["contado"])))
        hip = []
        if abs(m["diferencia"]) <= 1:
            print("  Es una diferencia de centavos o de un peso: casi seguro un redondeo de los pagos o del conteo; no hay nada que investigar.\n")
            continue
        if m["id"] == cl.ID_EFECTIVO:
            if c.total_recogidas:
                hip.append("Hubo %d recogida(s) por %s: ya están descontadas del esperado. Si una recogida no se registró en el sistema, el faltante coincidiría con su valor." % (len(c.recogidas), dinero(c.total_recogidas)))
            else:
                hip.append("No hay recogidas registradas. Si el cajero retiró efectivo del cajón sin registrarlo, el faltante coincidiría con ese retiro.")
            if c.egresos:
                hip.append("Hay %d salida(s) de efectivo por %s ya descontadas del esperado." % (len(c.egresos), dinero(c.total_salidas)))
            else:
                hip.append("No hay salidas de efectivo registradas. Un gasto o pago hecho con dinero del cajón y no registrado produciría un faltante.")
            if c.base:
                hip.append("El efectivo del sistema incluye la base de caja de %s: si no se contó/dejó en el cajón, aparece como faltante por ese valor." % dinero(c.base))
            otros = [o for o in c.medios if o["id"] != m["id"] and o["diferencia"] is not None and abs(o["diferencia"]) > 0.005 and o["diferencia"] * m["diferencia"] < 0 and abs(o["diferencia"] + m["diferencia"]) > 1]
            for o in otros:
                hip.append("«%s» tiene una diferencia de signo contrario (%s). Si un pago se registró en el medio equivocado (por ejemplo, cobrado en tarjeta pero registrado en efectivo), una diferencia compensaría la otra." % (o["nombre"], con_signo(o["diferencia"])))
        else:
            hip.append("El conteo de este medio lo digita el cajero (no viene del banco ni del datáfono): revise si se digitó el valor del cierre del datáfono o el de la transferencia correcta.")
            otros_ef = [o for o in c.medios if o["id"] == cl.ID_EFECTIVO and o["diferencia"] is not None and o["diferencia"] * m["diferencia"] < 0 and abs(o["diferencia"]) > 0.005 and abs(o["diferencia"] + m["diferencia"]) > 1]
            if otros_ef:
                hip.append("El efectivo tiene una diferencia de signo contrario (%s): puede ser un pago registrado en un medio distinto al que realmente se usó." % con_signo(otros_ef[0]["diferencia"]))
        if c.abonos:
            hip.append("El cierre incluye %d abono(s) de ventas de otros días por %s: si el conteo se comparó solo con las ventas del día, no cuadraría." % (len(c.abonos), dinero(c.total_abonos)))
        if c.anulaciones:
            hip.append("Hay %d pago(s) anulado(s) por %s. No cambian lo esperado en este cierre (son informativos), pero conviene confirmar que el dinero de esos pagos no se entregó." % (len(c.anulaciones), dinero(sum(p['valor'] for p in c.anulaciones))))
        iguales = [p for p in c.ingresos if p.get("id_medio_pago") == m["id"] and abs(p["valor"] - abs(m["diferencia"])) < 0.5]
        if iguales and abs(m["diferencia"]) > 1:
            hip.append("Hay un pago exactamente igual a la diferencia (%s, factura %s): revise si se contó doble o se omitió." % (dinero(iguales[0]["valor"]), numero_factura(iguales[0])))
        exacta = [o for o in c.medios if o["id"] != m["id"] and o["diferencia"] is not None and abs(o["diferencia"] + m["diferencia"]) <= 1 and abs(o["diferencia"]) > 1]
        for o in exacta:  # la hipótesis con más respaldo va primero
            hip.insert(0, "La diferencia de «%s» (%s) es exactamente la contraria a esta: lo más probable es que un pago se registró en el medio equivocado (se cobró por uno y se registró en el otro). Es la causa con más respaldo en el archivo." % (o["nombre"], con_signo(o["diferencia"])))
        print("  Posibles causas (son hipótesis, el archivo no permite confirmarlas; van de más a menos respaldadas):")
        for i, h in enumerate(hip, 1):
            print("   %d. %s" % (i, h))
        print()
    print("El archivo NO trae: el reporte del datáfono ni el extracto del banco, quién registró cada movimiento ni por qué. Para confirmar una causa hay que revisar esos documentos.")


def q_ingresos(c, a):
    f = [("Fecha", "Factura", "Medio", "Valor", "Banco", "Nota") + (("Cliente",) if a.clientes else ())]
    n, total = 0, 0.0
    for p in sorted(c.ingresos, key=lambda x: x["fecha"].timestamp() if x["fecha"] else 0):
        if not coincide(a.medio, p.get("nombre_medio_pago")):
            continue
        if a.factura and str(numero_factura(p)) != str(a.factura):
            continue
        if a.abonos and not c._es_abono(p):
            continue
        if a.sin_factura and p.get("id_transacion") is not None:
            continue
        fila = (fmt_fecha(p["fecha"]), numero_factura(p) if p.get("id_transacion") is not None else ("abono" if c._es_abono(p) else ("base" if p["es_base"] else "sin factura")),
                p.get("nombre_medio_pago") or "—", dinero(p["valor"]), p.get("nombre_banco") or "—", (p.get("nota") or "")[:40])
        f.append(fila + ((p.get("nombre_cliente") or "—",) if a.clientes else ()))
        n += 1
        total += p["valor"]
    tabla(f)
    print("\n%d pago(s) por un total de %s." % (n, dinero(total)))


def q_factura(c, a):
    clave = str(a.numero)
    # el número que ve el cliente es nFactura; el consecutivo interno (n_transacion) puede coincidir con el de otra factura, por eso va de segundo
    f = next((x for x in c.facturas.values() if str(x.get("nFactura")) == clave), None)
    por_interno = [x for x in c.facturas.values() if str(x.get("n_transacion")) == clave and x is not f]
    pagos = [p for p in c.ingresos if f is not None and p.get("id_transacion") == f["id_transacion"]] if f else [p for p in c.ingresos if str(numero_factura(p)) == clave]
    if f is None and por_interno:
        f = por_interno[0]
        pagos = [p for p in c.ingresos if p.get("id_transacion") == f["id_transacion"]]
        print("(No hay una factura con ese número; se encontró un documento con ese consecutivo interno.)")
    if f is None and not pagos:
        print("No encuentro la factura %s en este cierre (ni en las ventas ni en los pagos)." % clave)
        return
    print("== Factura %s ==" % clave)
    if f:
        print("- Valor de la factura (ventas del cierre): %s · Pagado en este cierre: %s · Saldo: %s" % (dinero(f["venta"]), dinero(f["pagado"]), dinero(f["saldo"])))
        print("- Fecha: %s" % fmt_fecha(f["fecha"]))
        tabla([("Producto", "Categoría", "Cantidad", "Valor")] + [(l.get("nombre_producto") or "—", l.get("nombre_categoria") or "—", numero(l["cantidad_real"], 2), dinero(l["tota_neto"])) for l in f["lineas"]])
    else:
        print("- La factura no está entre las ventas del cierre (pago de una venta de otro período).")
    print("- Pagos recibidos:")
    tabla([("Fecha", "Medio", "Valor", "Nota") + (("Cliente",) if a.clientes else ())] +
          [(fmt_fecha(p["fecha"]), p.get("nombre_medio_pago") or "—", dinero(p["valor"]), (p.get("nota") or "")[:40]) + ((p.get("nombre_cliente") or "—",) if a.clientes else ()) for p in pagos])


def q_egresos(c, a):
    print("Salidas de efectivo (solo se registran en efectivo): %s en %d movimiento(s)" % (dinero(c.total_salidas), len(c.egresos)))
    tabla([("Fecha", "Comprobante", "Valor", "Nota")] + [(fmt_fecha(p["fecha"]), p.get("n_caja") or numero_factura(p), dinero(p["valor"]), (p.get("nota") or "")[:60]) for p in c.egresos])
    if c.egresos and not any(p.get("nota") for p in c.egresos):
        print("\nNinguna salida trae nota: el archivo no dice para qué fue cada una.")


def q_recogidas(c, a):
    print("Recogidas (efectivo retirado del cajón durante el turno): %s en %d" % (dinero(c.total_recogidas), len(c.recogidas)))
    tabla([("Fecha", "Valor", "Nota", "Registró")] + [(fmt_fecha(r["fecha"]), dinero(r["valor"]), (r.get("nota") or "")[:40], r.get("empleado_registro") or r.get("empleado") or "—") for r in c.recogidas])


def q_anulaciones(c, a):
    print("Pagos anulados: %s en %d. Son informativos: no restan de ningún total del cierre." % (dinero(sum(p["valor"] for p in c.anulaciones)), len(c.anulaciones)))
    tabla([("Fecha", "Factura", "Medio", "Valor")] + [(fmt_fecha(p["fecha"]), numero_factura(p), p.get("nombre_medio_pago") or "—", dinero(p["valor"])) for p in c.anulaciones])
    if c.anulaciones:
        print("\nEl archivo no dice quién anuló ni por qué.")


def q_creditos(c, a):
    print("Total Créditos guardado por el ERP: %s · Saldo por cobrar recalculado: %s" % (dinero(c.total_creditos_guardado), dinero(c.total_creditos_calculado)))
    if not c.tiene_detalle_ventas:
        print("El cierre no trae detalle de ventas: no se puede calcular el saldo por factura.")
    guard = c.c.get("detalle_ventas_credito") or []
    if guard:
        print("\nDetalle guardado por el ERP:")
        tabla([("Factura", "Valor", "Abonado", "Saldo")] + [(g.get("nFactura"), dinero(g.get("total_deuda")), dinero(g.get("total_abono")), dinero(g.get("total_credito"))) for g in guard])
    print("\nSaldo por factura (valor de la factura − pagos recibidos en este cierre), solo saldos de más de $ 1:")
    tabla([("Factura", "Valor", "Pagado en este cierre", "Saldo")] + [(f["nFactura"], dinero(f["venta"]), dinero(f["pagado"]), dinero(f["saldo"])) for f in c.creditos_calculados])
    print("\nNo trae el nombre del deudor: para saber quién debe hay que abrir la factura en Cuenti. Los pagos hechos en cierres anteriores no se ven aquí.")


def q_puente(c, a):
    p = c.puente
    print("De las ventas a lo ingresado (por qué ventas y dinero no coinciden):")
    for signo, texto, valor in (("", "Ventas del período (por factura)", p["ventas"]), ("−", "Por cobrar (facturas con saldo)", p["por_cobrar"]),
                                ("=", "Pagos de esas facturas recibidos en el cierre", p["pagos_facturas_ventana"]), ("+", "Abonos de ventas de otros días", p["abonos_otras_ventas"]),
                                ("+", "Base de caja", p["base"]), ("+", "Otros ingresos sin factura", p["otros_sin_factura"]), ("=", "Total ingresado", p["ingresos"])):
        print("  %s %s %s" % (signo.ljust(1), texto.ljust(48), dinero(valor).rjust(16)))
    print("\nPropina (%s) y domicilios (%s) vienen incluidos dentro de los pagos." % (dinero(c.propina), dinero(c.domicilio)))


def q_productos(c, a):
    filas = [x for x in c.productos if coincide(a.categoria, x.get("nombre_categoria")) and coincide(a.marca, x.get("nombre_marca"))]
    filas.sort(key=lambda x: -float(x.get("tota_neto") or 0))
    print("%d producto(s), venta total %s" % (len(filas), dinero(sum(float(x.get("tota_neto") or 0) for x in filas))))
    tabla([("Producto", "Categoría", "Cantidad", "Devuelto", "Valor")] + [(str(x.get("nombre_producto") or "—")[:48], x.get("nombre_categoria") or "—", numero(x.get("cantidad_real"), 2),
                                                                           numero(float(x.get("cantidad") or 0) - float(x.get("cantidad_real") or 0), 2), dinero(x.get("tota_neto"))) for x in filas[:a.top]])


def q_inventario(c, a):
    inv = c.c.get("item_inventario") or []
    if not inv:
        print("Este cierre no trae conteo de inventario.")
        return
    print("Diferencia = existencias del sistema − contadas (positivo = falta producto físico). Total: %s" % numero(c.c.get("totalDiferenciaInventarios"), 2))
    tabla([("Producto", "Sistema", "Contado", "Diferencia")] + [(str(x.get("nombre"))[:40], numero(x.get("existencias_actuales"), 2), numero(x.get("existencias_nuevas"), 2), numero(x.get("diferencia"), 2)) for x in inv if x.get("descuadre") or a.todos])


def q_comprobaciones(c, a):
    ver = c.verificaciones()
    if not ver:
        print("No hay datos guardados para comparar.")
        return
    tabla([("", "Dato", "Recalculado", "Guardado")] + [("✔" if v["ok"] else "✘", v["nombre"], v["recalculado"] if isinstance(v["recalculado"], str) else dinero(v["recalculado"]),
                                                      v["guardado"] if isinstance(v["guardado"], str) else dinero(v["guardado"])) for v in ver])


def q_buscar(c, a):
    t = a.texto.lower()
    hallado = 0
    for etiqueta, filas, campos in (("pago", c.ingresos, ("nota", "nombre_medio_pago", "nFactura", "nombre_banco")), ("salida", c.egresos, ("nota", "nFactura")),
                                    ("recogida", c.recogidas, ("nota", "empleado")), ("producto", c.productos, ("nombre_producto", "nombre_categoria", "nombre_marca", "sku"))):
        for x in filas:
            if any(t in str(x.get(k) or "").lower() for k in campos):
                print("- [%s] %s" % (etiqueta, " · ".join(str(x.get(k)) for k in campos if x.get(k))))
                hallado += 1
    if str(c.c.get("nota") or "").lower().find(t) >= 0:
        print("- [nota del cierre] %s" % c.c["nota"])
        hallado += 1
    if not hallado:
        print("Sin resultados para «%s»." % a.texto)


def q_campo(c, a):
    v = c.c
    for parte in a.ruta.split("."):
        try:
            v = v[int(parte)] if isinstance(v, list) else v[parte]
        except (KeyError, IndexError, ValueError, TypeError):
            print("No existe el campo «%s» en este cierre." % a.ruta)
            return
    import json
    print(json.dumps(v, ensure_ascii=False, indent=2)[:4000])


def q_cuadre(c, a):
    """Crea el cuadre de caja en Excel y resume el cuadre por medio."""
    import cuadre_excel
    salida = cuadre_excel.ruta_salida(c, a.salida or ".")
    res = cuadre_excel.generar(c, salida, con_clientes=not a.sin_clientes)
    print("Cuadre de caja en Excel: %s" % res["salida"])
    print("Columnas: %s" % ", ".join(res["columnas"]))
    print("\nCUADRE POR MEDIO (contado − esperado; negativo = faltante, positivo = sobrante):")
    for m in c.medios:
        if m["nombre"] in res["columnas"]:
            if m["id"] == 5:   # los créditos no se cuentan: la planilla toma el total a crédito
                print("- %s: ventas a crédito %s (no es dinero recibido)" % (m["nombre"], cl.dinero(res["total_creditos"])))
                continue
            dif = "sin conteo" if m["diferencia"] is None else cl.con_signo(m["diferencia"])
            print("- %s: esperado %s · contado %s · diferencia %s" % (m["nombre"], cl.dinero(m["esperado"]),
                                                                       "—" if m["contado"] is None else cl.dinero(m["contado"]), dif))
    print("Dinero recibido: %s · más ventas a crédito %s = TOTAL INGRESO de la planilla %s" % (
        cl.dinero(c.total_ingresos), cl.dinero(res["total_creditos"]), cl.dinero(c.total_ingresos + res["total_creditos"])))
    print("Diferencia neta: %s" % cl.con_signo(c.total_descuadre))
    for aviso in res["avisos"]:
        print("AVISO: " + aviso)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("archivo")
    sub = ap.add_subparsers(dest="consulta", required=True)
    for nombre in ("creditos", "puente", "recogidas", "anulaciones", "comprobaciones"):
        sub.add_parser(nombre)
    p = sub.add_parser("medios"); p.add_argument("--todos", action="store_true")
    p = sub.add_parser("explicar"); p.add_argument("--medio", default="")
    p = sub.add_parser("ingresos"); p.add_argument("--medio", default=""); p.add_argument("--factura"); p.add_argument("--abonos", action="store_true")
    p.add_argument("--sin-factura", dest="sin_factura", action="store_true"); p.add_argument("--clientes", action="store_true")
    p = sub.add_parser("factura"); p.add_argument("numero"); p.add_argument("--clientes", action="store_true")
    sub.add_parser("egresos")
    p = sub.add_parser("productos"); p.add_argument("--top", type=int, default=15); p.add_argument("--categoria", default=""); p.add_argument("--marca", default="")
    p = sub.add_parser("inventario"); p.add_argument("--todos", action="store_true")
    p = sub.add_parser("buscar"); p.add_argument("texto")
    p = sub.add_parser("campo"); p.add_argument("ruta")
    p = sub.add_parser("cuadre"); p.add_argument("--salida", default=""); p.add_argument("--sin-clientes", dest="sin_clientes", action="store_true")
    a = ap.parse_args()
    c = cl.cargar(a.archivo)
    {"medios": q_medios, "explicar": q_explicar, "ingresos": q_ingresos, "factura": q_factura, "egresos": q_egresos, "recogidas": q_recogidas, "anulaciones": q_anulaciones,
     "creditos": q_creditos, "puente": q_puente, "productos": q_productos, "inventario": q_inventario, "comprobaciones": q_comprobaciones, "buscar": q_buscar, "campo": q_campo, "cuadre": q_cuadre}[a.consulta](c, a)


if __name__ == "__main__":
    main()

"""Resumen de un cierre de caja de Cuenti: avisos de calidad, cuadre por medio de pago, dinero, ventas, créditos y comprobaciones.

Uso: python resumen_cierre.py cierre.json [--detalle]
Es lo primero que se ejecuta al recibir el archivo. Imprime el texto base para responder; no inventa nada que el JSON no traiga.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cierre_lib as cl  # noqa: E402
from cierre_lib import con_signo, dinero, fmt_fecha, numero  # noqa: E402


def veredicto(c):
    """El cuadre en lenguaje de cajero."""
    lineas = []
    if not any(m["contado"] is not None for m in c.medios):
        return ["NO SE PUEDE DECIR SI LA CAJA CUADRA: el archivo no trae el conteo del cajero por medio de pago; solo se puede ver lo que el sistema registró."]
    con_dif = [m for m in c.medios if m["diferencia"] is not None and abs(m["diferencia"]) > 0.005]
    fuera = [m for m in con_dif if c.esta_descuadrado(m["diferencia"])]
    if not fuera:
        if con_dif:
            lineas.append("La caja CUADRA: hay diferencias pequeñas (%s en total) que no pasan la tolerancia de ±%s." % (con_signo(c.total_descuadre), dinero(c.tolerancia)))
        else:
            lineas.append("La caja CUADRA exacto: lo contado coincide con lo que el sistema esperaba en todos los medios.")
    else:
        for m in fuera:
            if m["diferencia"] < 0:
                lineas.append("FALTANTE en «%s»: el sistema esperaba %s y se contaron %s (faltan %s)." % (m["nombre"], dinero(m["esperado"]), dinero(m["contado"]), dinero(-m["diferencia"])))
            else:
                lineas.append("SOBRANTE en «%s»: el sistema esperaba %s y se contaron %s (sobran %s)." % (m["nombre"], dinero(m["esperado"]), dinero(m["contado"]), dinero(m["diferencia"])))
        if not c.descuadre:
            lineas.append("Ojo: el descuadre general dice NO porque se compensa (suma neta %s), pero hay medios que individualmente se pasan de la tolerancia." % con_signo(c.total_descuadre))
    return lineas


def tabla_medios(c, todos=False):
    filas = [("Medio de pago", "Sistema esperado", "Contado", "Diferencia", "¿Descuadre?")]
    for m in c.medios:
        if not todos and not (m["sistema"] or m["egresos"] or m["contado"]):
            continue
        filas.append((m["nombre"], dinero(m["esperado"]), dinero(m["contado"]) if m["contado"] is not None else "sin conteo",
                      con_signo(m["diferencia"]) if m["diferencia"] is not None else "—",
                      "—" if m["descuadre"] is None else ("SI" if m["descuadre"] else "NO")))
    return filas


def imprimir_tabla(filas):
    anchos = [max(len(str(f[i])) for f in filas) for i in range(len(filas[0]))]
    for k, f in enumerate(filas):
        print("  " + "  ".join(str(x).ljust(anchos[i]) if i == 0 else str(x).rjust(anchos[i]) for i, x in enumerate(f)))
        if k == 0:
            print("  " + "  ".join("-" * a for a in anchos))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archivo")
    ap.add_argument("--detalle", action="store_true", help="incluye todos los medios y las comprobaciones una por una")
    a = ap.parse_args()
    c = cl.cargar(a.archivo)
    k = c.c
    v = c.ventana()

    print("== CIERRE DE CAJA ==")
    print("- Empresa: %s · Sucursal: %s · País: %s" % (k.get("empresa") or "—", k.get("nombreSucursal") or k.get("id_sucursal") or "—", c.pais or "no indicado (se asume colombia)"))
    print("- Cajero: %s · Cerró/auditó: %s · Banco: %s" % (c.cajero(), k.get("nombre_auditor") or "—", k.get("nombre_banco") or ("todos" if not k.get("id_banco") else k.get("id_banco"))))
    ident = c.meta.get("id_conciliacio_pago") or k.get("id_conciliacio_pago")
    print("- Cierre N.º %s · Se cerró el %s (hora de %s)" % (ident if ident else "(el archivo no lo indica)", fmt_fecha(v["fecha_conciliacion"]), c.zona.nombre))
    print("- Pagos incluidos: del %s al %s · Ventas consideradas: del %s al %s" % (fmt_fecha(v["fecha_i"]), fmt_fecha(v["fecha_f"]), fmt_fecha(v["fecha_minima_venta"]), fmt_fecha(v["fecha_maxima_venta"])))
    if k.get("nota"):
        print("- Nota del cajero: %s" % k["nota"])

    print("\n== AVISOS DE CALIDAD (díselos al usuario antes de las cifras) ==")
    if c.avisos:
        for x in c.avisos:
            print("- " + x)
    else:
        print("- Sin avisos.")

    print("\n== RESUMEN CLARO (empieza tu respuesta con esto) ==")
    for x in cl.resumen_corto(c):
        print(x)

    print("\n== CUADRE ==")
    for x in veredicto(c):
        print("- " + x)
    print()
    imprimir_tabla(tabla_medios(c, a.detalle))
    if c.efectivo is not None:
        e = c.efectivo
        print("\n- Efectivo esperado en el cajón = ingresos en efectivo %s − recogidas %s − salidas %s = %s" % (dinero(e["sistema"]), dinero(e["avances"]), dinero(e["egresos"]), dinero(e["esperado"])))
        if c.base:
            print("  (los ingresos en efectivo incluyen la base de caja de %s)" % dinero(c.base))
    print("- Descuadre general (suma neta con signo): %s → %s" % (con_signo(c.total_descuadre), "DESCUADRE" if c.descuadre else "dentro de la tolerancia (±%s)" % dinero(c.tolerancia)))

    print("\n== DINERO ==")
    print("- Total ingresado (todos los medios): %s · Salidas de efectivo: %s · Recogidas: %s" % (dinero(c.total_ingresos), dinero(c.total_salidas), dinero(c.total_recogidas)))
    print("- Base de caja: %s · Propina: %s · Domicilios: %s" % (dinero(c.base), dinero(c.propina), dinero(c.domicilio)))
    print("- Ingresos pagados de ventas (sin base, propina ni domicilio): %s" % dinero(c.total_ingresos - c.base - c.propina - c.domicilio))
    print("- Movimientos: %d ingresos, %d salidas de efectivo, %d recogidas, %d pagos anulados (%s, solo informativo)" % (len(c.ingresos), len(c.egresos), len(c.recogidas), len(c.anulaciones), dinero(sum(p["valor"] for p in c.anulaciones))))

    print("\n== VENTAS Y CRÉDITOS ==")
    if c.tiene_detalle_ventas and (c.productos or c.lineas):
        p = c.puente
        print("- Ventas del período: %s en %d factura(s) y %d producto(s) distintos" % (dinero(p["ventas"]), p["n_facturas"], len(c.productos)))
        print("- Cómo se pasa de ventas a lo ingresado (el puente):")
        for signo, texto, valor in (("", "Ventas del período", p["ventas"]), ("−", "Por cobrar (facturas con saldo)", p["por_cobrar"]),
                                    ("=", "Pagos de esas facturas recibidos en el cierre", p["pagos_facturas_ventana"]),
                                    ("+", "Abonos de ventas de otros días", p["abonos_otras_ventas"]), ("+", "Base de caja", p["base"]),
                                    ("+", "Otros ingresos sin factura", p["otros_sin_factura"]), ("=", "Total ingresado", p["ingresos"])):
            print("    %s %s %s" % (signo.ljust(1), texto.ljust(48), dinero(valor).rjust(16)))
        print("- Total Créditos guardado por el ERP: %s · Saldo por cobrar recalculado: %s (%d factura(s))" % (dinero(c.total_creditos_guardado), dinero(c.total_creditos_calculado), len(c.creditos_calculados)))
        for f in c.creditos_calculados:
            print("    Factura %s: valor %s, pagado en este cierre %s, saldo %s" % (f["nFactura"], dinero(f["venta"]), dinero(f["pagado"]), dinero(f["saldo"])))
        print("- Abonos a créditos (pagos de otro día): %s en %d pago(s)" % (dinero(c.total_abonos), len(c.abonos)))
        top = sorted(c.productos, key=lambda x: -float(x.get("tota_neto") or 0))[:5]
        if top:
            print("- Productos con más venta: " + "; ".join("%s (%s)" % (x.get("nombre_producto"), dinero(x.get("tota_neto"))) for x in top))
    else:
        print("- Este cierre no trae detalle de ventas.")

    if k.get("item_inventario"):
        print("\n== INVENTARIO ==")
        n = sum(1 for x in k["item_inventario"] if x.get("descuadre"))
        print("- %d producto(s) contados, %d con diferencia. Total de diferencias: %s (positivo = falta producto físico)" % (len(k["item_inventario"]), n, numero(k.get("totalDiferenciaInventarios"), 2)))

    print("\n== COMPROBACIONES (lo recalculado contra lo que guardó el ERP) ==")
    ver = c.verificaciones()
    if not ver:
        print("- No hay datos guardados para comparar.")
    else:
        malas = [x for x in ver if not x["ok"]]
        print("- %d de %d coinciden." % (len(ver) - len(malas), len(ver)))
        for x in (ver if a.detalle else malas):
            print("  %s %s: recalculado %s · guardado %s" % ("✔" if x["ok"] else "✘", x["nombre"], x["recalculado"] if isinstance(x["recalculado"], str) else dinero(x["recalculado"]),
                                                          x["guardado"] if isinstance(x["guardado"], str) else dinero(x["guardado"])))


if __name__ == "__main__":
    main()

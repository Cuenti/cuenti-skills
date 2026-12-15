"""Perfil de clientes (RFM, segmentación avanzada, geografía, Pareto, cohortes y cartera) a partir del Excel
de exportar_clientes.

Uso: python perfil_clientes.py clientes.xlsx --salida <carpeta>

Escribe en <carpeta>: Perfil_clientes.xlsx (12 hojas) y los gráficos segmentos_rfm.png, radar_segmentos.png,
mapa_vectores.png, tamano_segmentos.png, geografia.png, pareto_clientes.png, cohortes.png y frecuencia.png.
Imprime 5 líneas TITULAR: con los hallazgos, SEGMENTOS: y LECTURA: (segmentación avanzada), RECUPERAR: (quién
dejó de comprar) y MEJORES: (los clientes que más compran), y una línea ARCHIVOS: con las rutas generadas. Los
clientes van con su nombre si el archivo trae la columna «cliente» (la persona tiene permiso para ver clientes); si
no, con su cliente_ref. Las secciones sin datos se omiten con una nota (NOTA:), sin fallar.
"""
import argparse
import math
import os
import sys
import unicodedata

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter, PercentFormatter  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import segmentacion  # noqa: E402

AZUL, NARANJA = "#257de0", "#f47230"
TEXTO, GRIS_SUAVE = "#333333", "#d9d9d9"
DPI = 150

# Segmentos de quien dejó de comprar (línea RECUPERAR:) y cuántos clientes nombrar en RECUPERAR: y MEJORES:
DEJARON = ["No los podemos perder", "En riesgo", "Hibernando", "Perdidos"]
TOP_NOMBRES = 10

# Orden fijo de evaluación: el primer segmento que cumple gana, así cada cliente tiene uno solo.
SEGMENTOS = [
    ("Campeones", lambda r, f, m: (r >= 4) & (f >= 4) & (m >= 4),
     "R≥4, F≥4 y M≥4",
     "Prográmalos en un plan de puntos o atención preferente; pídeles referidos y avísales primero de lo nuevo."),
    ("No los podemos perder", lambda r, f, m: (r <= 2) & (f >= 4) & (m >= 4),
     "R≤2, F≥4 y M≥4",
     "Llámalos o escríbeles por WhatsApp esta semana con una oferta personal (descuento en su categoría favorita)."),
    ("En riesgo", lambda r, f, m: (r <= 2) & (f >= 3),
     "R≤2 y F≥3",
     "Mensaje por WhatsApp con una oferta personalizada de su categoría principal y vigencia corta."),
    ("Leales", lambda r, f, m: f >= 4,
     "F≥4 (y no cumple las anteriores)",
     "Ofréceles combos o productos complementarios para subir el ticket; reconoce su fidelidad."),
    ("Necesitan atención", lambda r, f, m: (r == 3) & (f >= 3),
     "R=3 y F≥3",
     "Recordatorio con una promoción por tiempo limitado antes de que se enfríen."),
    ("Nuevos", lambda r, f, m: (r == 5) & (f == 1),
     "R=5 y F=1",
     "Dales la bienvenida y un incentivo para la segunda compra (bono o descuento en la próxima visita)."),
    ("Prometedores", lambda r, f, m: (r >= 4) & (f == 1),
     "R≥4 y F=1",
     "Invítalos a volver con una oferta de su categoría principal; muéstrales el surtido."),
    ("Potenciales leales", lambda r, f, m: (r >= 4) & (f >= 2) & (f <= 3),
     "R≥4 y F entre 2 y 3",
     "Inscríbelos en el plan de puntos o tarjeta de sellos para convertirlos en clientes frecuentes."),
    ("A punto de dormirse", lambda r, f, m: (r == 3) & (f <= 2),
     "R=3 y F≤2",
     "Envía una oferta de los productos más vendidos o de temporada para reactivarlos."),
    ("Hibernando", lambda r, f, m: (r == 2) & (f <= 2),
     "R=2 y F≤2",
     "Inclúyelos en campañas masivas de bajo costo (promoción del mes por WhatsApp o redes)."),
    ("Perdidos", lambda r, f, m: (r == 1) & (f <= 2),
     "R=1 y F≤2",
     "No inviertas mucho: una sola campaña de reactivación; si no responden, sácalos de la lista."),
]
SIN_RFM = "Sin compras (fuera de RFM)"
HOJAS = ["Resumen", "Segmentos RFM", "Segmentos (clusters)", "Perfil de variables", "Componentes", "Clientes", "Geografía", "Tipo de cliente",
         "Pareto clientes", "Cohortes", "Cartera", "Metodología"]


# ---------------------------------------------------------------- formatos
def cop(v):
    """Pesos colombianos cortos: $48,2 M, $1,3 mil M, $350 mil, $950."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "$0"
    s = "-" if v < 0 else ""
    a = abs(v)
    if a >= 1e9:
        t = f"{a / 1e9:.1f} mil M"
    elif a >= 1e6:
        t = f"{a / 1e6:.1f} M"
    elif a >= 1e3:
        t = f"{a / 1e3:.0f} mil"
    else:
        t = f"{a:.0f}"
    return f"{s}${t.replace('.', ',')}"


def pct(x, dec=1):
    return f"{x * 100:.{dec}f}".replace(".", ",") + " %"


def ent(n):
    return f"{int(n):,}".replace(",", ".")


def num(x, dec=1):
    return f"{x:.{dec}f}".replace(".", ",")


def _norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip()
    return s


# ---------------------------------------------------------------- lectura
def a_fecha(s):
    """Fechas de Excel (serial), datetime o texto ISO -> datetime64."""
    s = pd.Series(s)
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    es_num = s.map(lambda v: isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool)
                   and not pd.isna(v))
    nums = pd.to_numeric(s.where(es_num), errors="coerce")
    if es_num.any():
        out[es_num] = pd.to_datetime(nums[es_num], unit="D", origin="1899-12-30", errors="coerce")
    resto = ~es_num & s.notna()
    if resto.any():
        out[resto] = s[resto].map(lambda v: pd.to_datetime(v if not isinstance(v, str) else v.strip()[:19],
                                                           errors="coerce"))
    return out


def a_mes(s):
    s = pd.Series(s)
    if pd.api.types.is_datetime64_any_dtype(s):
        return s.dt.to_period("M")
    txt = s.astype(str).str.strip().str[:7]
    p = pd.to_datetime(txt, format="%Y-%m", errors="coerce")
    falt = p.isna() & s.notna()
    if falt.any():
        p[falt] = a_fecha(s[falt])
    return p.dt.to_period("M")


def leer(ruta):
    hojas = pd.read_excel(ruta, sheet_name=None)
    porn = {_norm(k): v for k, v in hojas.items()}
    leeme = {}
    if "leeme" in porn and porn["leeme"].shape[1] >= 2:
        d = porn["leeme"]
        for campo, valor in zip(d.iloc[:, 0], d.iloc[:, 1]):
            if pd.notna(campo):
                leeme[_norm(campo)] = valor
    cli = porn.get("clientes", pd.DataFrame())
    return leeme, cli, porn.get("meses"), porn.get("categorias"), porn.get("medios")


def preparar(cli):
    cli = cli.copy()
    cli.columns = [str(c).strip() for c in cli.columns]
    if "cliente_ref" not in cli.columns:
        cli["cliente_ref"] = [f"c{i:06d}" for i in range(len(cli))]
    cli["cliente_ref"] = cli["cliente_ref"].astype(str)
    for c in ["tickets", "dias_con_compra", "venta", "costo", "utilidad", "unidades",
              "ticket_promedio", "saldo_cartera"]:
        if c in cli.columns:
            cli[c] = pd.to_numeric(cli[c], errors="coerce")
    for c in ["primera_compra", "ultima_compra"]:
        if c in cli.columns:
            cli[c] = a_fecha(cli[c])
    for c in ["tipo_persona", "tipo_cliente", "ciudad", "departamento", "regimen",
              "sucursal_principal", "medio_pago_principal", "categoria_principal"]:
        if c in cli.columns:
            cli[c] = cli[c].fillna("").astype(str).str.strip().replace({"": "Sin dato", "nan": "Sin dato"})
    return cli


def fecha_corte(leeme, cli):
    for k, v in leeme.items():
        if k.startswith("fecha de corte"):
            f = a_fecha([v]).iloc[0]
            if pd.notna(f):
                return f.normalize()
    if "ultima_compra" in cli.columns and cli["ultima_compra"].notna().any():
        return cli["ultima_compra"].max().normalize()
    return pd.Timestamp.today().normalize()


# ---------------------------------------------------------------- cálculo
def quintil(s, mayor_es_mejor=True):
    """Puntaje 1–5 por quintiles de rango (robusto a empates y a menos de 5 clientes)."""
    n = len(s)
    if n == 0:
        return pd.Series(dtype="int64")
    r = s.rank(method="first", ascending=mayor_es_mejor)
    if n >= 5:
        return pd.qcut(r, 5, labels=[1, 2, 3, 4, 5]).astype(int)
    return np.ceil(r * 5 / n).clip(1, 5).astype(int)


def calcular_rfm(cli, corte):
    req = {"tickets", "venta", "ultima_compra"}
    if not req.issubset(cli.columns):
        return None, f"Sin segmentación RFM: faltan columnas {', '.join(sorted(req - set(cli.columns)))}."
    cli["recencia_dias"] = (corte - cli["ultima_compra"]).dt.days
    base = cli[cli["tickets"].fillna(0) > 0].copy()
    if base.empty:
        return None, "Sin segmentación RFM: ningún cliente tiene tickets en el periodo."
    rec = base["recencia_dias"].fillna(base["recencia_dias"].max() + 1 if base["recencia_dias"].notna().any() else 0)
    base["R"] = quintil(rec, mayor_es_mejor=False)
    base["F"] = quintil(base["tickets"])
    base["M"] = quintil(base["venta"].fillna(0))
    base["RFM"] = base["R"].astype(str) + base["F"].astype(str) + base["M"].astype(str)
    seg = pd.Series(None, index=base.index, dtype="object")
    r, f, m = base["R"], base["F"], base["M"]
    for nombre, regla, _, _ in SEGMENTOS:
        seg = seg.where(seg.notna() | ~regla(r, f, m), nombre)
    base["segmento"] = seg.fillna("Sin clasificar")
    for c in ["R", "F", "M", "RFM", "segmento"]:
        cli[c] = base[c]
    cli["segmento"] = cli["segmento"].fillna(SIN_RFM)
    return base, None


def tabla_segmentos(base):
    venta_tot = base["venta"].sum()
    acciones = {s[0]: s[3] for s in SEGMENTOS}
    filas = []
    for nombre, *_ in SEGMENTOS:
        g = base[base["segmento"] == nombre]
        tk = g["tickets"].sum()
        filas.append({
            "Segmento": nombre, "Clientes": len(g), "% clientes": len(g) / len(base),
            "Venta": g["venta"].sum(), "% venta": g["venta"].sum() / venta_tot if venta_tot else 0.0,
            "Ticket promedio": g["venta"].sum() / tk if tk else 0.0,
            "Recencia media (días)": g["recencia_dias"].mean() if len(g) else np.nan,
            "Frecuencia media (tickets)": g["tickets"].mean() if len(g) else np.nan,
            "Acción sugerida": acciones[nombre],
        })
    return pd.DataFrame(filas)


def agrupar(cli, col, venta_tot):
    g = cli.groupby(col, dropna=False).agg(Clientes=("cliente_ref", "count"), Venta=("venta", "sum"),
                                           Tickets=("tickets", "sum")).reset_index()
    g["Ticket promedio"] = np.where(g["Tickets"] > 0, g["Venta"] / g["Tickets"].replace(0, np.nan), 0.0)
    g["% venta"] = g["Venta"] / venta_tot if venta_tot else 0.0
    g = g.rename(columns={col: col.replace("_", " ").capitalize()})
    return g.sort_values("Venta", ascending=False).drop(columns="Tickets").reset_index(drop=True)


def tabla_pareto(cli):
    p = cli[[c for c in ("cliente_ref", "cliente", "venta") if c in cli.columns]].copy()
    if "segmento" in cli.columns:
        p["segmento"] = cli["segmento"]
    p = p.sort_values("venta", ascending=False).reset_index(drop=True)
    tot = p["venta"].sum()
    if not tot or tot <= 0:
        return None
    p.insert(0, "Puesto", range(1, len(p) + 1))
    p["% venta"] = p["venta"] / tot
    p["% acumulado"] = p["venta"].cumsum() / tot
    p["Clase ABC"] = np.select([p["% acumulado"] <= 0.80 + 1e-12, p["% acumulado"] <= 0.95 + 1e-12], ["A", "B"], "C")
    if len(p):
        p.loc[0, "Clase ABC"] = "A"  # el primer cliente siempre es A, aunque solo él supere el 80 %
    return p


def tabla_cohortes(meses):
    req = {"cliente_ref", "mes"}
    if meses is None:
        return None, "Sin análisis de cohortes: el archivo no trae la hoja «Meses»."
    m = meses.copy()
    m.columns = [str(c).strip() for c in m.columns]
    if m.empty or not req.issubset(m.columns):
        return None, "Sin análisis de cohortes: la hoja «Meses» está vacía o le faltan columnas."
    m["cliente_ref"] = m["cliente_ref"].astype(str)
    m["mes"] = a_mes(m["mes"])
    if "tickets" in m.columns:
        m = m[pd.to_numeric(m["tickets"], errors="coerce").fillna(0) > 0]
    m = m.dropna(subset=["mes"])
    if m.empty:
        return None, "Sin análisis de cohortes: la hoja «Meses» no tiene meses con compras."
    primero = m.groupby("cliente_ref")["mes"].min().rename("cohorte")
    m = m.join(primero, on="cliente_ref")
    m["k"] = (m["mes"] - m["cohorte"]).apply(lambda d: d.n)
    m = m[(m["k"] >= 0) & (m["k"] <= 11)]
    activos = m.groupby(["cohorte", "k"])["cliente_ref"].nunique().unstack(fill_value=0)
    tam = primero.value_counts().sort_index()
    ret = activos.div(tam, axis=0).reindex(columns=range(12))
    # meses posteriores al último mes observado quedan vacíos (no son 0 %)
    ultimo = m["mes"].max()
    for coh in ret.index:
        for k in range(12):
            if (coh + k) > ultimo:
                ret.loc[coh, k] = np.nan
    ret.columns = [f"Mes {k}" for k in range(12)]
    ret.insert(0, "Clientes", tam.reindex(ret.index).values)
    ret.index = ret.index.astype(str)
    ret.index.name = "Cohorte"
    return ret.reset_index(), None


# ---------------------------------------------------------------- gráficos
def _estilo(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRIS_SUAVE)
    ax.tick_params(colors=TEXTO, labelsize=8)
    ax.title.set_color(TEXTO)
    ax.xaxis.label.set_color(TEXTO)
    ax.yaxis.label.set_color(TEXTO)


def _guardar(fig, ruta):
    fig.tight_layout()
    fig.savefig(ruta, dpi=DPI, facecolor="white")
    plt.close(fig)
    return ruta


def graf_segmentos(seg, ruta):
    s = seg[::-1]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 5), sharey=True)
    a1.barh(s["Segmento"], s["Clientes"], color=AZUL)
    a1.set_title("Clientes por segmento", fontsize=10, loc="left")
    a2.barh(s["Segmento"], s["% venta"] * 100, color=NARANJA)
    a2.set_title("% de la venta por segmento", fontsize=10, loc="left")
    a2.xaxis.set_major_formatter(PercentFormatter(decimals=0))
    for ax, vals, fmt in ((a1, s["Clientes"], ent), (a2, s["% venta"], lambda v: pct(v, 0))):
        _estilo(ax)
        ax.grid(axis="x", color=GRIS_SUAVE, linewidth=0.5)
        ax.set_axisbelow(True)
        top = max(float(np.nanmax(vals.values * (100 if ax is a2 else 1))), 1)
        ax.set_xlim(0, top * 1.18)
        for y, v in enumerate(vals):
            ax.text((v * (100 if ax is a2 else 1)) + top * 0.01, y, fmt(v), va="center", fontsize=7, color=TEXTO)
    fig.suptitle("Segmentación RFM de clientes", color=TEXTO, fontsize=12, x=0.01, ha="left")
    return _guardar(fig, ruta)


def graf_geografia(ciu, ruta):
    t = ciu.head(15)[::-1]
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.barh(t.iloc[:, 0].astype(str), t["Venta"], color=AZUL)
    _estilo(ax)
    ax.grid(axis="x", color=GRIS_SUAVE, linewidth=0.5)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: cop(v)))
    top = max(float(t["Venta"].max()), 1)
    ax.set_xlim(0, top * 1.2)
    for y, (v, c) in enumerate(zip(t["Venta"], t["Clientes"])):
        ax.text(max(v, 0) + top * 0.01, y, f"{cop(v)} · {ent(c)} clientes", va="center", fontsize=7, color=TEXTO)
    ax.set_title("Top 15 ciudades por venta", fontsize=11, loc="left")
    ax.set_xlabel("Venta neta sin impuestos (COP)", fontsize=8)
    return _guardar(fig, ruta)


def graf_pareto(par, ruta):
    t = par.head(50)
    x = np.arange(1, len(t) + 1)
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.bar(x, t["% venta"] * 100, color=AZUL, label="% de la venta de cada cliente")
    ax.plot(x, t["% acumulado"] * 100, color=NARANJA, marker="o", markersize=2.5, linewidth=1.5,
            label="% acumulado")
    ax.axhline(80, color=GRIS_SUAVE, linestyle="--", linewidth=0.8)
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    _estilo(ax)
    ax.set_xlabel("Clientes ordenados por venta (top 50)", fontsize=8)
    ax.set_title("Pareto de clientes: participación individual y acumulada", fontsize=11, loc="left")
    leg = ax.legend(frameon=False, fontsize=8, loc="center right")
    for tx in leg.get_texts():
        tx.set_color(TEXTO)
    return _guardar(fig, ruta)


def graf_cohortes(coh, ruta):
    cols = [c for c in coh.columns if c.startswith("Mes ")]
    data = coh[cols].astype(float).values * 100
    fig, ax = plt.subplots(figsize=(10, max(3, 0.42 * len(coh) + 1.5)))
    im = ax.imshow(np.ma.masked_invalid(data), cmap="Blues", vmin=0, vmax=100, aspect="auto")
    ax.set_xticks(range(len(cols)), [c.replace("Mes ", "") for c in cols])
    ax.set_yticks(range(len(coh)), [f"{c} ({ent(n)})" for c, n in zip(coh["Cohorte"], coh["Clientes"])])
    for i in range(data.shape[0]):
        for j in range(data.shape[1]):
            v = data[i, j]
            if not np.isnan(v):
                ax.text(j, i, f"{v:.0f}%", ha="center", va="center", fontsize=6.5,
                        color="white" if v >= 55 else TEXTO)
    _estilo(ax)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xlabel("Meses desde la primera compra", fontsize=8)
    ax.set_title("Retención por cohorte (% de clientes que vuelven a comprar)", fontsize=11, loc="left")
    cb = fig.colorbar(im, ax=ax, fraction=0.03, pad=0.02)
    cb.ax.tick_params(labelsize=7, colors=TEXTO)
    cb.outline.set_visible(False)
    return _guardar(fig, ruta)


def graf_frecuencia(base, ruta):
    tk = base["tickets"].clip(lower=1).values
    mx = float(tk.max())
    fig, ax = plt.subplots(figsize=(9, 4.5))
    if mx > 20:
        bins = np.unique(np.round(np.geomspace(1, mx + 1, 20)))
        ax.hist(tk, bins=bins, color=AZUL, edgecolor="white")
        ax.set_xscale("log")
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: ent(v) if v >= 1 else ""))
    else:
        ax.hist(tk, bins=np.arange(0.5, mx + 1.5, 1), color=AZUL, edgecolor="white")
    _estilo(ax)
    ax.grid(axis="y", color=GRIS_SUAVE, linewidth=0.5)
    ax.set_axisbelow(True)
    ax.set_xlabel("Tickets (compras) por cliente en el periodo", fontsize=8)
    ax.set_ylabel("Clientes", fontsize=8)
    ax.set_title(f"Frecuencia de compra · mediana {num(float(np.median(tk)), 0)} tickets por cliente",
                 fontsize=11, loc="left")
    return _guardar(fig, ruta)


# ---------------------------------------------------------------- Excel
def _nota(texto):
    return pd.DataFrame({"Nota": [texto]})


def escribir_bloques(writer, hoja, bloques):
    fila = 0
    for titulo, df in bloques:
        if titulo:
            pd.DataFrame({titulo: []}).to_excel(writer, sheet_name=hoja, startrow=fila, index=False)
            fila += 1
        df.to_excel(writer, sheet_name=hoja, startrow=fila, index=False)
        fila += len(df) + 3


def formatear(ruta):
    from openpyxl import load_workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = load_workbook(ruta)
    cab = PatternFill("solid", fgColor="E8F1FC")
    for ws in wb.worksheets:
        anchos = {}
        cabeceras = {}
        for fila in ws.iter_rows():
            for c in fila:
                if c.value is None:
                    continue
                if isinstance(c.value, str) and c.font and c.font.b:
                    c.fill = cab
                    c.font = Font(bold=True, color="333333")
                    cabeceras[c.column] = c.value
                nombre = _norm(cabeceras.get(c.column, ""))
                if isinstance(c.value, (int, float)) and not isinstance(c.value, bool):
                    if ws.title == "Perfil de variables":
                        c.number_format = "0.00"
                    elif ws.title == "Componentes" and not nombre.startswith("%"):
                        c.number_format = "0.000"
                    elif nombre.startswith("%") or nombre.startswith("mes ") or "retencion" in nombre:
                        c.number_format = "0.0%"
                    elif nombre in ("venta", "costo", "utilidad", "ticket promedio", "ticket_promedio",
                                    "saldo_cartera", "saldo cartera", "venta total", "total") or "venta" in nombre:
                        c.number_format = '"$"#,##0'
                    elif isinstance(c.value, float):
                        c.number_format = "#,##0.0"
                largo = min(len(str(c.value)), 60)
                anchos[c.column_letter] = max(anchos.get(c.column_letter, 8), largo + 2)
        for col, w in anchos.items():
            ws.column_dimensions[col].width = w
        if ws.title == "Perfil de variables" and ws.max_row > 1 and ws.max_column > 1:
            from openpyxl.formatting.rule import ColorScaleRule
            from openpyxl.utils import get_column_letter
            rango = f"B2:{get_column_letter(ws.max_column)}{ws.max_row}"
            ws.conditional_formatting.add(rango, ColorScaleRule(
                start_type="num", start_value=-1.5, start_color="F47230", mid_type="num", mid_value=0,
                mid_color="FFFFFF", end_type="num", end_value=1.5, end_color="257DE0"))
        if ws.title in ("Metodología", "Segmentos RFM", "Segmentos (clusters)"):
            for fila in ws.iter_rows():
                for c in fila:
                    c.alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "A2" if ws.title in ("Clientes", "Pareto clientes") else None
        if ws.title in ("Resumen", "Cartera"):
            for etiqueta, valor in ws.iter_rows(min_col=1, max_col=2):
                if not isinstance(valor.value, (int, float)) or not isinstance(etiqueta.value, str):
                    continue
                if etiqueta.value.startswith("%"):
                    valor.number_format = "0.0%"
                elif "COP" in etiqueta.value:
                    valor.number_format = '"$"#,##0'
                else:
                    valor.number_format = "#,##0.0" if isinstance(valor.value, float) else "#,##0"
    wb.save(ruta)


def metodologia(corte, con_nombres=False):
    filas = [
        ("Fuente", "Hoja «Clientes» y «Meses» del archivo de exportar_clientes de Cuenti. "
                   "El cliente genérico de mostrador está excluido. "
                   + ("Cada cliente trae cliente_ref y su nombre (columna cliente: la persona tiene permiso para ver "
                      "clientes); no hay documentos ni teléfonos." if con_nombres else
                      "Los clientes se identifican solo con cliente_ref (código anónimo): no hay nombres, documentos "
                      "ni teléfonos.")),
        ("Fecha de corte", f"{corte:%Y-%m-%d}. Es el «hoy» del análisis; la recencia se mide contra esta fecha."),
        ("Venta", "Venta neta sin impuestos en pesos colombianos (COP). Puede ser negativa si hubo devoluciones; "
                  "se conserva tal cual."),
        ("Ticket promedio", "Venta dividida entre el número de tickets (compras)."),
        ("Frecuencia media", "Promedio de tickets por cliente con al menos un ticket."),
        ("Clientes activos 90 días", "Clientes cuya última compra fue hace 90 días o menos."),
        ("R (recencia)", "Días desde la última compra. Puntaje 1 a 5 por quintiles; 5 = compró más recientemente."),
        ("F (frecuencia)", "Tickets en el periodo. Puntaje 1 a 5 por quintiles; 5 = compra más seguido."),
        ("M (monto)", "Venta en el periodo. Puntaje 1 a 5 por quintiles; 5 = el que más compra."),
        ("Quintiles", "Se ordena a los clientes y se parte la lista en 5 grupos iguales (rangos con desempate por "
                      "orden), así los empates no rompen el cálculo. Con menos de 5 clientes se reparte "
                      "proporcionalmente de 1 a 5."),
        ("Clientes sin tickets", "Los clientes con 0 tickets no entran en la segmentación RFM; aparecen como "
                                 f"«{SIN_RFM}»."),
    ]
    filas.append(("Segmentos", "Se evalúan en este orden y cada cliente queda en el primero que cumple:"))
    for i, (nombre, _, regla, accion) in enumerate(SEGMENTOS, 1):
        filas.append((f"{i}. {nombre}", f"{regla}. Acción: {accion}"))
    filas += [
        ("Geografía", "Venta y clientes por departamento y ciudad (top 30 ciudades). Vacío = «Sin dato»."),
        ("Pareto / ABC", "Clientes ordenados por venta. Clase A hasta el 80 % acumulado, B hasta el 95 %, C el resto."),
        ("Cohortes", "Cohorte = mes de la primera compra dentro de la hoja «Meses». Retención del mes k = % de la "
                     "cohorte que compró k meses después. El mes 0 siempre es 100 %. Las celdas vacías son meses "
                     "que todavía no han pasado."),
        ("Cartera", "Clientes con saldo_cartera mayor a 0 (saldo pendiente por cobrar a la fecha de corte)."),
        ("Segmentación avanzada", "Agrupa a los clientes con compras según muchas variables a la vez (montos, "
                                  "frecuencia, recencia, hábitos de horario, descuentos, ciudad, medio de pago, "
                                  "sucursal y participación por categoría). Las variables se estandarizan; las "
                                  "dummies de una misma variable pesan como una sola."),
        ("Algoritmo", "KMeans con inicio k-means++, 10 reinicios y semilla fija 7 (mismo archivo = mismos grupos). "
                      "El número de grupos (3 a 7) se elige por la silueta medida en una muestra de hasta 2.000 "
                      "clientes; si empatan, gana el menor."),
        ("Nombre del grupo", "Se arma con los 2 o 3 rasgos que más lo distinguen del promedio (z medio ≥ 0,3)."),
        ("Perfil de variables", "Promedio estandarizado (z) de cada variable en cada grupo: positivo = más que "
                                "el cliente promedio, negativo = menos. ±1 es una diferencia grande."),
        ("Componentes / mapa de vectores", "Análisis de componentes principales: resume las variables en ejes. "
                                           "En el mapa, cada punto es un cliente y cada flecha una variable; "
                                           "los clientes hacia donde apunta una flecha tienen más de esa variable."),
        ("Radar", "Cada eje es el percentil 0 a 1 del cliente frente a los demás, promediado por grupo. Recencia "
                  "invertida: 1 = compró hace poco. Crédito = saldo en cartera."),
    ]
    return pd.DataFrame(filas, columns=["Concepto", "Explicación"])


# ---------------------------------------------------------------- principal
def _quien(r) -> str:
    nombre = r.get("cliente")
    return str(nombre).strip() if isinstance(nombre, str) and nombre.strip() else str(r["cliente_ref"])


def lineas_nombres(cli) -> list[str]:
    """RECUPERAR: quién dejó de comprar (los que compraban seguido o mucho y ya no), de más a menos venta, con días sin
    comprar; MEJORES: los clientes que más compran. Con nombre si el archivo trae la columna cliente."""
    if "segmento" not in cli.columns or "recencia_dias" not in cli.columns:
        return []
    out = []
    dej = cli[cli["segmento"].isin(DEJARON)].sort_values("venta", ascending=False).head(TOP_NOMBRES)
    if len(dej):
        out.append("RECUPERAR: " + "; ".join(
            f"{_quien(r)} ({r['segmento']}, {ent(r['recencia_dias'])} días sin comprar, compró {cop(r['venta'])})"
            for _, r in dej.iterrows()))
    top = cli[cli["tickets"].fillna(0) > 0].sort_values("venta", ascending=False).head(TOP_NOMBRES)
    if len(top):
        out.append("MEJORES: " + "; ".join(f"{_quien(r)} ({cop(r['venta'])}, {ent(r['tickets'])} compras)"
                                           for _, r in top.iterrows()))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("archivo")
    ap.add_argument("--salida", default=".")
    a = ap.parse_args(argv)
    os.makedirs(a.salida, exist_ok=True)

    leeme, cli_raw, meses, cats, medios = leer(a.archivo)
    cli = preparar(cli_raw)
    for c in ("venta", "tickets"):
        if c not in cli.columns:
            cli[c] = 0.0
    corte = fecha_corte(leeme, cli)
    notas = []
    archivos = []

    base, nota = calcular_rfm(cli, corte)
    if nota:
        notas.append(nota)
    venta_tot = float(cli["venta"].sum())
    tickets_tot = float(cli["tickets"].sum())
    con_compra = cli[cli["tickets"].fillna(0) > 0]
    n = len(con_compra)
    activos = int((cli.get("recencia_dias", pd.Series(dtype=float)) <= 90).sum()) if "recencia_dias" in cli else 0

    orden = cli["venta"].sort_values(ascending=False)
    k20 = max(1, math.ceil(0.2 * len(orden))) if len(orden) else 0
    pct_top20 = float(orden.head(k20).sum() / venta_tot) if venta_tot > 0 else 0.0

    resumen = pd.DataFrame([
        ("Empresa", str(leeme.get("empresa", "")) or "Sin dato"),
        ("Periodo", str(leeme.get("periodo", "")) or "Sin dato"),
        ("Fecha de corte", f"{corte:%Y-%m-%d}"),
        ("Clientes (sin el cliente genérico)", len(cli)),
        ("Clientes con compras en el periodo", n),
        ("Clientes activos últimos 90 días", activos),
        ("Venta (COP, sin impuestos)", venta_tot),
        ("Ticket promedio (COP)", venta_tot / tickets_tot if tickets_tot else 0.0),
        ("Frecuencia media (tickets por cliente)", float(con_compra["tickets"].mean()) if n else 0.0),
        ("% de la venta del top 20 % de clientes", pct_top20),
    ], columns=["Indicador", "Valor"])

    # Segmentos
    seg = tabla_segmentos(base) if base is not None else None

    # Segmentación avanzada (clusters)
    if "recencia_dias" not in cli.columns and "ultima_compra" in cli.columns:
        cli["recencia_dias"] = (corte - cli["ultima_compra"]).dt.days
    sa, nota_sa = segmentacion.segmentar(cli, cats, medios)
    if sa is None:
        notas.append(nota_sa)
    else:
        cli["cluster"] = cli["cliente_ref"].map(sa["etiquetas"])
        cli["perfil"] = cli["cluster"].map(sa["nombres"])

    # Geografía
    bloques_geo, ciu = [], None
    if "departamento" in cli.columns:
        bloques_geo.append(("Por departamento", agrupar(cli, "departamento", venta_tot)))
    if "ciudad" in cli.columns:
        ciu = agrupar(cli, "ciudad", venta_tot)
        bloques_geo.append(("Top 30 ciudades", ciu.head(30)))
    if not bloques_geo:
        notas.append("Sin geografía: el archivo no trae las columnas ciudad ni departamento.")
        bloques_geo = [(None, _nota(notas[-1]))]

    # Tipo de cliente
    bloques_tipo = [(f"Por {c.replace('_', ' ')}", agrupar(cli, c, venta_tot))
                    for c in ("tipo_persona", "tipo_cliente") if c in cli.columns]
    if not bloques_tipo:
        notas.append("Sin tipo de cliente: el archivo no trae tipo_persona ni tipo_cliente.")
        bloques_tipo = [(None, _nota(notas[-1]))]

    # Pareto
    par = tabla_pareto(cli) if len(cli) else None
    if par is None:
        notas.append("Sin Pareto: la venta total no es positiva.")

    # Cohortes
    coh, nota = tabla_cohortes(meses)
    if nota:
        notas.append(nota)

    # Cartera
    if "saldo_cartera" in cli.columns:
        car = cli[cli["saldo_cartera"].fillna(0) > 0]
        res_car = pd.DataFrame([("Clientes con saldo pendiente", len(car)),
                                ("Saldo total (COP)", float(car["saldo_cartera"].sum())),
                                ("Saldo promedio por cliente (COP)",
                                 float(car["saldo_cartera"].mean()) if len(car) else 0.0)],
                               columns=["Indicador", "Valor"])
        por_seg = (car.groupby("segmento" if "segmento" in car.columns else "cliente_ref")
                   .agg(Clientes=("cliente_ref", "count"), **{"Saldo cartera": ("saldo_cartera", "sum")})
                   .reset_index().sort_values("Saldo cartera", ascending=False))
        por_seg = por_seg.rename(columns={"segmento": "Segmento"})
        tot_car = por_seg["Saldo cartera"].sum()
        por_seg["% saldo"] = por_seg["Saldo cartera"] / tot_car if tot_car else 0.0
        top_car = car.sort_values("saldo_cartera", ascending=False).head(30)
        cols_car = [c for c in ["cliente_ref", "cliente", "segmento", "saldo_cartera", "ultima_compra", "venta", "ciudad"]
                    if c in top_car.columns]
        bloques_car = [("Resumen de cartera", res_car), ("Cartera por segmento", por_seg),
                       ("Top 30 saldos pendientes", top_car[cols_car])]
    else:
        car = None
        notas.append("Sin cartera: el archivo no trae saldo_cartera.")
        bloques_car = [(None, _nota(notas[-1]))]

    # ---- Excel
    xlsx = os.path.join(a.salida, "Perfil_clientes.xlsx")
    cols_cli = list(cli_raw.columns.astype(str).str.strip()) + [
        c for c in ["recencia_dias", "R", "F", "M", "RFM", "segmento", "cluster", "perfil"] if c in cli.columns]
    cols_cli = list(dict.fromkeys(c for c in cols_cli if c in cli.columns))
    with pd.ExcelWriter(xlsx, engine="openpyxl") as w:
        res_out = resumen
        if notas:
            res_out = pd.concat([resumen, pd.DataFrame({"Indicador": ["Nota"] * len(notas), "Valor": notas})],
                                ignore_index=True)
        res_out.to_excel(w, sheet_name="Resumen", index=False)
        (seg if seg is not None else _nota(notas[0])).to_excel(w, sheet_name="Segmentos RFM", index=False)
        if sa is not None:
            bloques_sa = [(None, sa["perfiles"])]
            if sa["cruce"] is not None:
                bloques_sa.append(("Cruce: cluster × segmento RFM (clientes)", sa["cruce"]))
            escribir_bloques(w, "Segmentos (clusters)", bloques_sa)
            sa["perfil_z"].to_excel(w, sheet_name="Perfil de variables", index=False)
            escribir_bloques(w, "Componentes", segmentacion.tabla_componentes(sa))
        else:
            for h in ("Segmentos (clusters)", "Perfil de variables", "Componentes"):
                _nota(nota_sa).to_excel(w, sheet_name=h, index=False)
        out_cli = cli[cols_cli].copy()
        for c in ("primera_compra", "ultima_compra"):
            if c in out_cli.columns:
                out_cli[c] = out_cli[c].dt.date
        out_cli.to_excel(w, sheet_name="Clientes", index=False)
        escribir_bloques(w, "Geografía", bloques_geo)
        escribir_bloques(w, "Tipo de cliente", bloques_tipo)
        (par if par is not None else _nota("Sin Pareto: la venta total no es positiva.")).to_excel(
            w, sheet_name="Pareto clientes", index=False)
        (coh if coh is not None else _nota(nota)).to_excel(w, sheet_name="Cohortes", index=False)
        escribir_bloques(w, "Cartera", bloques_car)
        metodologia(corte, "cliente" in cli.columns).to_excel(w, sheet_name="Metodología", index=False)
    formatear(xlsx)
    archivos.append(xlsx)

    # ---- Gráficos
    if seg is not None:
        archivos.append(graf_segmentos(seg, os.path.join(a.salida, "segmentos_rfm.png")))
    if sa is not None:
        archivos += segmentacion.graficos(sa, a.salida)
    if ciu is not None and len(ciu):
        archivos.append(graf_geografia(ciu, os.path.join(a.salida, "geografia.png")))
    if par is not None:
        archivos.append(graf_pareto(par, os.path.join(a.salida, "pareto_clientes.png")))
    if coh is not None:
        archivos.append(graf_cohortes(coh, os.path.join(a.salida, "cohortes.png")))
    if n:
        archivos.append(graf_frecuencia(con_compra, os.path.join(a.salida, "frecuencia.png")))

    # ---- Titulares (siempre 5)
    tit = [f"{ent(n)} clientes identificados compraron en el periodo (venta {cop(venta_tot)}); "
           f"{ent(activos)} ({pct(activos / n if n else 0)}) compraron en los últimos 90 días."]
    tit.append(f"El top 20 % de clientes ({ent(k20)}) concentra el {pct(pct_top20)} de la venta."
               if venta_tot > 0 else "La venta total del periodo no es positiva: no hay concentración que medir.")
    if seg is not None:
        c = seg.set_index("Segmento")
        ch = c.loc["Campeones"]
        tit.append(f"Campeones: {ent(ch['Clientes'])} clientes ({pct(ch['% clientes'])}) generan el "
                   f"{pct(ch['% venta'])} de la venta, con ticket promedio de {cop(ch['Ticket promedio'])}.")
        rz = c.loc[["En riesgo", "No los podemos perder"]]
        tit.append(f"En riesgo o por perder: {ent(rz['Clientes'].sum())} clientes que compraban seguido "
                   f"suman {cop(rz['Venta'].sum())} en el periodo ({pct(rz['% venta'].sum())} de la venta) "
                   f"y llevan en promedio {num(float(base[base['segmento'].isin(rz.index)]['recencia_dias'].mean()) if rz['Clientes'].sum() else 0, 0)} días sin comprar.")
    else:
        tit += ["Sin segmentación RFM: " + notas[0], "Sin segmentos en riesgo que reportar."]
    ciu_con_dato = ciu[ciu.iloc[:, 0] != "Sin dato"] if ciu is not None else None
    if sa is not None:
        p1 = sa["perfiles"].iloc[0]
        tit.append(f"Tus clientes se agrupan en {sa['k']} perfiles de comportamiento; el de más venta, "
                   f"«{p1['Nombre']}», son {ent(p1['Clientes'])} clientes ({pct(p1['% clientes'])}) con el "
                   f"{pct(p1['% venta'])} de la venta.")
    elif ciu_con_dato is not None and len(ciu_con_dato) and venta_tot > 0:
        top = ciu_con_dato.iloc[0]
        tit.append(f"{top.iloc[0]} es la ciudad principal con el {pct(top['% venta'])} de la venta y "
                   f"{ent(top['Clientes'])} clientes; hay clientes en {ent(int((ciu.iloc[:, 0] != 'Sin dato').sum()))} ciudades.")
    elif coh is not None and "Mes 1" in coh and coh["Mes 1"].notna().any():
        w1 = np.average(coh["Mes 1"].dropna(), weights=coh.loc[coh["Mes 1"].notna(), "Clientes"])
        tit.append(f"En promedio, el {pct(w1)} de los clientes nuevos vuelve a comprar al mes siguiente.")
    elif car is not None:
        tit.append(f"{ent(len(car))} clientes tienen saldo pendiente por {cop(float(car['saldo_cartera'].sum()))}.")
    else:
        med = float(con_compra["tickets"].median()) if n else 0
        tit.append(f"La mediana de compra es de {num(med, 0)} tickets por cliente en el periodo.")

    for t in tit[:5]:
        print("TITULAR: " + t)
    if sa is not None:
        print("SEGMENTOS: " + segmentacion.linea_segmentos(sa))
        print("LECTURA: " + sa["lectura"][0])
    for linea in lineas_nombres(cli):
        print(linea)
    for t in notas:
        print("NOTA: " + t)
    print("ARCHIVOS: " + ", ".join(archivos))
    return 0


if __name__ == "__main__":
    sys.exit(main())

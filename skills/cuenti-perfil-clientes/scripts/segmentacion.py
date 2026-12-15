"""Segmentación avanzada de clientes: variables de comportamiento + dummies, PCA (SVD) y KMeans, solo con numpy.

Uso como módulo (lo llama perfil_clientes.py):
    import segmentacion
    r = segmentacion.segmentar(clientes_df, categorias_df, medios_df)   # None si no hay datos suficientes

Uso por consola (solo la segmentación, sin el resto del perfil):
    python segmentacion.py clientes.xlsx --salida <carpeta>

Método (detalle en references/segmentos.md):
1. Variables: numéricas (log en montos y conteos), porcentajes de hábitos, dummies (one-hot) de tipo de persona,
   ciudad, medio de pago y sucursal, y participación por categoría y por medio de pago. Se quitan las de varianza 0,
   se estandarizan (z) y se recortan a |z| ≤ 4. Cada bloque de dummies pesa como una sola variable.
2. PCA por SVD (varianza explicada y cargas). KMeans trabaja sobre los componentes que suman el 80 % de la
   variación: quita ruido de variables sueltas sin perder la estructura.
3. KMeans (k-means++, 10 reinicios, 100 iteraciones, semilla 7); k entre 3 y 7 por silueta en una muestra
   de hasta 2.000 clientes. Empate: el k más pequeño.
4. Nombre automático de cada grupo con sus 2–3 rasgos más distintivos (plantillas fijas, sin azar).
"""
import argparse
import math
import os
import sys
import textwrap

import numpy as np
import pandas as pd

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

SEMILLA = 7
K_MIN, K_MAX = 3, 7
MUESTRA_SILUETA = 2000
MUESTRA_MAPA = 3000
MIN_CLIENTES = 30
VARIANZA_KMEANS = 0.80
COLORES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2"]
TEXTO, GRIS_SUAVE = "#333333", "#d9d9d9"
DPI = 150

LOG = ["venta", "tickets", "ticket_promedio", "unidades", "n_productos", "saldo_cartera"]
NUM = ["recencia_dias", "antiguedad_dias", "meses_activos", "dias_entre_compras", "items_por_ticket",
       "unidades_por_ticket", "n_categorias", "n_sucursales", "margen_pct", "pct_fin_de_semana", "pct_manana",
       "pct_tarde", "pct_noche", "pct_descuento", "pct_promocion", "pct_devoluciones", "pct_remision"]
DUMMIES = [("tipo_persona", "persona"), ("ciudad", "ciudad"), ("medio_pago_principal", "medio"),
           ("sucursal_principal", "sucursal")]
TOP_NIVELES = 8

ETIQUETAS = {
    "venta": "venta", "tickets": "frecuencia", "ticket_promedio": "ticket promedio", "unidades": "unidades",
    "n_productos": "variedad de productos", "saldo_cartera": "saldo en cartera", "recencia_dias": "días sin comprar",
    "antiguedad_dias": "antigüedad", "meses_activos": "meses activos", "dias_entre_compras": "días entre compras",
    "items_por_ticket": "ítems por compra", "unidades_por_ticket": "unidades por compra",
    "n_categorias": "variedad de categorías", "n_sucursales": "sucursales visitadas", "margen_pct": "margen",
    "pct_fin_de_semana": "compras en fin de semana", "pct_manana": "compras en la mañana",
    "pct_tarde": "compras en la tarde", "pct_noche": "compras en la noche", "pct_descuento": "uso de descuentos",
    "pct_promocion": "compras en promoción", "pct_devoluciones": "devoluciones", "pct_remision": "compras con remisión",
}
FRASES = {
    "venta": ("de alta venta", "de baja venta"),
    "tickets": ("que compran seguido", "que compran poco"),
    "ticket_promedio": ("de ticket alto", "de ticket bajo"),
    "unidades": ("que llevan muchas unidades", "que llevan pocas unidades"),
    "n_productos": ("de canasta variada", "de canasta corta"),
    "saldo_cartera": ("con saldo en cartera", "al día en pagos"),
    "recencia_dias": ("que no vuelven hace tiempo", "que compraron hace poco"),
    "antiguedad_dias": ("antiguos", "recientes"),
    "meses_activos": ("constantes mes a mes", "de pocos meses activos"),
    "dias_entre_compras": ("que tardan en volver", "que vuelven rápido"),
    "items_por_ticket": ("de compras grandes", "de compras pequeñas"),
    "unidades_por_ticket": ("de muchas unidades por compra", "de pocas unidades por compra"),
    "n_categorias": ("que compran de muchas categorías", "de pocas categorías"),
    "n_sucursales": ("que visitan varias sucursales", "de una sola sucursal"),
    "margen_pct": ("de margen alto", "de margen bajo"),
    "pct_fin_de_semana": ("de fin de semana", "de entre semana"),
    "pct_manana": ("de la mañana", "que casi no vienen en la mañana"),
    "pct_tarde": ("de la tarde", "que casi no vienen en la tarde"),
    "pct_noche": ("de la noche", "que casi no vienen de noche"),
    "pct_descuento": ("que buscan descuentos", "que compran sin descuento"),
    "pct_promocion": ("que compran en promoción", "que no compran en promoción"),
    "pct_devoluciones": ("con devoluciones frecuentes", "sin devoluciones"),
    "pct_remision": ("que compran con remisión", "que piden factura"),
}
NIVELES_VACIOS = {"otra", "sin dato", "", "nan"}


# ---------------------------------------------------------------- etiquetas
def etiqueta(col):
    if col in ETIQUETAS:
        return ETIQUETAS[col]
    pref, _, nivel = col.partition("=")
    return {"persona": f"persona {nivel}", "ciudad": f"ciudad {nivel}", "medio": f"medio principal {nivel}",
            "sucursal": f"sucursal {nivel}", "cat%": f"categoría {nivel}", "pago%": f"pago con {nivel}"}.get(pref, col)


def frase(col, signo):
    """Frase para el nombre del grupo; None si el rasgo no se nombra con ese signo."""
    if col in FRASES:
        return FRASES[col][0 if signo > 0 else 1]
    pref, _, nivel = col.partition("=")
    if signo <= 0 or nivel.strip().lower() in NIVELES_VACIOS:
        return None
    if pref == "persona":
        return {"natural": "personas naturales", "jurídica": "empresas", "juridica": "empresas"}.get(
            nivel.lower(), f"tipo {nivel}")
    return {"ciudad": f"de {nivel}", "medio": f"que pagan con {nivel.lower()}",
            "pago%": f"que pagan con {nivel.lower()}", "sucursal": f"de la sucursal {nivel}",
            "cat%": f"que compran {nivel}"}.get(pref)


# ---------------------------------------------------------------- variables
def _slog(s):
    return np.sign(s) * np.log1p(np.abs(s))


def _participaciones(largo, col, pref, refs):
    if largo is None or not {"cliente_ref", col, "venta"}.issubset(largo.columns) or largo.empty:
        return pd.DataFrame(index=refs)
    d = largo[["cliente_ref", col, "venta"]].copy()
    d["cliente_ref"] = d["cliente_ref"].astype(str)
    d[col] = d[col].fillna("Sin dato").astype(str).str.strip()
    d["venta"] = pd.to_numeric(d["venta"], errors="coerce").fillna(0).clip(lower=0)
    p = d.pivot_table(index="cliente_ref", columns=col, values="venta", aggfunc="sum", fill_value=0.0)
    tot = p.sum(axis=1).replace(0, np.nan)
    p = p.div(tot, axis=0).fillna(0.0).reindex(refs).fillna(0.0)
    p.columns = [f"{pref}={c}" for c in p.columns]
    return p


def construir_variables(cli, categorias=None, medios=None):
    """Devuelve (Z sin pesos, Z con pesos, bloques) indexados por cliente_ref."""
    refs = cli["cliente_ref"].astype(str).values
    cols, bloques = {}, {}
    for c in LOG:
        if c in cli.columns:
            cols[c] = _slog(pd.to_numeric(cli[c], errors="coerce")).values
    for c in NUM:
        if c in cli.columns:
            cols[c] = pd.to_numeric(cli[c], errors="coerce").values
    num = pd.DataFrame(cols, index=refs)
    num = num.loc[:, num.notna().any()]
    num = num.fillna(num.median())
    partes = [num]
    for c, pref in DUMMIES:
        if c not in cli.columns:
            continue
        v = cli[c].fillna("Sin dato").astype(str).str.strip().replace("", "Sin dato")
        top = v.value_counts().head(TOP_NIVELES).index
        v = v.where(v.isin(top), "otra")
        d = pd.get_dummies(v, prefix=pref, prefix_sep="=").astype(float)
        d.index = refs
        partes.append(d)
        bloques[pref] = list(d.columns)
    for largo, col, pref in ((categorias, "categoria", "cat%"), (medios, "medio_pago", "pago%")):
        p = _participaciones(largo, col, pref, refs)
        if p.shape[1]:
            partes.append(p)
            bloques[pref] = list(p.columns)
    X = pd.concat(partes, axis=1)
    sd = X.std(ddof=0)
    X = X.loc[:, sd > 1e-12]
    Z = ((X - X.mean()) / X.std(ddof=0)).clip(-4, 4)
    W = Z.copy()
    for pref, cs in bloques.items():
        cs = [c for c in cs if c in W.columns]
        if cs:
            W[cs] = W[cs] / math.sqrt(len(cs))     # cada bloque de dummies pesa como una variable
    return Z, W


# ---------------------------------------------------------------- PCA y KMeans
def pca(W, n=3):
    A = W.values - W.values.mean(axis=0)
    U, S, Vt = np.linalg.svd(A, full_matrices=False)
    var = S ** 2
    ratio = var / var.sum() if var.sum() else var
    n = min(n, Vt.shape[0])
    V = Vt[:n].T.copy()
    for j in range(n):                       # signo fijo: la carga más grande queda positiva
        if V[np.argmax(np.abs(V[:, j])), j] < 0:
            V[:, j] *= -1
    scores = A @ V
    cargas = pd.DataFrame(V, index=W.columns, columns=[f"Eje {j + 1}" for j in range(n)])
    return scores, cargas, ratio[:n]


def reducir(W, umbral=VARIANZA_KMEANS):
    """Proyección sobre los componentes principales que suman `umbral` de la variación (mínimo 2)."""
    A = W.values - W.values.mean(axis=0)
    _, S, Vt = np.linalg.svd(A, full_matrices=False)
    acum = np.cumsum(S ** 2) / max(np.sum(S ** 2), 1e-12)
    n = int(min(len(S), max(2, np.searchsorted(acum, umbral) + 1)))
    return A @ Vt[:n].T


def _dist2(X, C):
    d = (X * X).sum(1)[:, None] - 2 * X @ C.T + (C * C).sum(1)[None, :]
    return np.maximum(d, 0)


def _kmeans_una(X, k, rng, max_iter):
    n = len(X)
    C = np.empty((k, X.shape[1]))
    C[0] = X[rng.integers(n)]
    d = _dist2(X, C[:1]).ravel()
    for j in range(1, k):
        p = d / d.sum() if d.sum() > 0 else np.full(n, 1 / n)
        C[j] = X[rng.choice(n, p=p)]
        d = np.minimum(d, _dist2(X, C[j:j + 1]).ravel())
    etiquetas = None
    for _ in range(max_iter):
        D = _dist2(X, C)
        nuevas = D.argmin(1)
        if etiquetas is not None and np.array_equal(nuevas, etiquetas):
            break
        etiquetas = nuevas
        for j in range(k):
            m = etiquetas == j
            if m.any():
                C[j] = X[m].mean(0)
            else:                                     # grupo vacío: toma el punto más lejano
                lejos = D[np.arange(n), etiquetas].argmax()
                C[j] = X[lejos]
                etiquetas[lejos] = j
    D = _dist2(X, C)
    etiquetas = D.argmin(1)
    return etiquetas, C, float(D[np.arange(n), etiquetas].sum())


def kmeans(X, k, semilla=SEMILLA, reinicios=10, max_iter=100):
    rng = np.random.default_rng(semilla)
    mejor = None
    for _ in range(reinicios):
        r = _kmeans_una(X, k, rng, max_iter)
        if mejor is None or r[2] < mejor[2] - 1e-9:
            mejor = r
    return mejor


def silueta(Dm, etiquetas):
    """Silueta media con una matriz de distancias ya calculada (sobre la muestra)."""
    ks = np.unique(etiquetas)
    if len(ks) < 2:
        return 0.0
    medias = np.stack([Dm[:, etiquetas == k].mean(1) for k in ks], axis=1)
    tam = np.array([(etiquetas == k).sum() for k in ks])
    pos = np.searchsorted(ks, etiquetas)
    propio = medias[np.arange(len(etiquetas)), pos] * tam[pos] / np.maximum(tam[pos] - 1, 1)
    otros = medias.copy()
    otros[np.arange(len(etiquetas)), pos] = np.inf
    b = otros.min(1)
    s = np.where(tam[pos] > 1, (b - propio) / np.maximum(np.maximum(propio, b), 1e-12), 0.0)
    return float(s.mean())


def elegir_k(X, k_min=K_MIN, k_max=K_MAX, semilla=SEMILLA):
    n = len(X)
    k_max = min(k_max, n - 1)
    rng = np.random.default_rng(semilla)
    idx = np.sort(rng.choice(n, size=min(n, MUESTRA_SILUETA), replace=False))
    Dm = np.sqrt(_dist2(X[idx], X[idx]))
    resultados = {}
    mejor = None
    for k in range(k_min, k_max + 1):
        et, C, _ = kmeans(X, k, semilla)
        s = silueta(Dm, et[idx])
        resultados[k] = s
        if mejor is None or s > mejor[1] + 1e-9:        # empate: se queda el k más pequeño
            mejor = (k, s, et, C)
    return mejor, resultados


# ---------------------------------------------------------------- perfiles
def _accion(z):
    g = lambda c: float(z.get(c, 0.0))  # noqa: E731
    if g("recencia_dias") > 0.5 and (g("tickets") > 0.3 or g("venta") > 0.3):
        return "Recupéralos ya: WhatsApp personal con una oferta de su categoría favorita y vigencia corta."
    if g("venta") > 0.5 and g("recencia_dias") < 0:
        return "Cuídalos: atención preferente, plan de puntos y primeros en conocer lo nuevo."
    if g("saldo_cartera") > 0.5:
        return "Revisa su cartera: acuerdo de pago y cupo de crédito según su historial."
    if g("pct_descuento") > 0.5 or g("pct_promocion") > 0.5:
        return "Son sensibles al precio: avísales de cada promoción en vez de dar descuentos generales."
    if g("tickets") > 0.3 and g("ticket_promedio") < -0.3:
        return "Compran seguido pero poco: combos y productos complementarios para subir el ticket."
    if g("n_categorias") < -0.3 or g("n_productos") < -0.3:
        return "Muéstrales otras categorías con una oferta cruzada."
    if g("recencia_dias") > 0.5:
        return "Campaña de reactivación de bajo costo; si no responden en 30 días, bájales prioridad."
    return "Mantén el contacto con la promoción del mes y mide quién responde."


def nombrar(zc):
    """Nombre en español con los 2–3 rasgos más distintivos (|z medio| ≥ 0,3)."""
    frases = []
    for col in zc.abs().sort_values(ascending=False).index:
        v = zc[col]
        if abs(v) < 0.3 or len(frases) == 3:
            break
        f = frase(col, v)
        if f and f not in frases:
            frases.append(f)
    if not frases:
        return "Clientes promedio"
    return "Clientes " + ", ".join(frases)


def _moda(s):
    s = s.dropna().astype(str)
    s = s[~s.str.lower().isin(NIVELES_VACIOS)]
    return s.value_counts().index[0] if len(s) else "Sin dato"


def segmentar(cli, categorias=None, medios=None, semilla=SEMILLA):
    """Segmenta los clientes con tickets > 0. Devuelve un dict, o None + motivo si no se puede."""
    base = cli.copy()
    base["cliente_ref"] = base["cliente_ref"].astype(str)
    if "tickets" in base.columns:
        base = base[pd.to_numeric(base["tickets"], errors="coerce").fillna(0) > 0]
    base = base.drop_duplicates("cliente_ref")
    if len(base) < MIN_CLIENTES:
        return None, f"Sin segmentación avanzada: se necesitan al menos {MIN_CLIENTES} clientes con compras."
    Z, W = construir_variables(base, categorias, medios)
    if W.shape[1] < 3:
        return None, "Sin segmentación avanzada: hay menos de 3 variables con variación."
    X = reducir(W)
    (k, sil, et, _), por_k = elegir_k(X, semilla=semilla)
    venta = pd.to_numeric(base.get("venta", pd.Series(0.0, index=base.index)), errors="coerce").fillna(0).values
    # numeración estable: grupo 1 = el de mayor venta
    orden = sorted(range(k), key=lambda j: (-venta[et == j].sum(), j))
    mapa = {old: new + 1 for new, old in enumerate(orden)}
    grupo = np.array([mapa[e] for e in et])
    etiquetas = pd.Series(grupo, index=base["cliente_ref"].values, name="cluster")
    scores, cargas, ratio = pca(W)

    zc = Z.groupby(grupo).mean()
    nombres, filas = {}, []
    venta_tot = venta.sum()
    tickets = pd.to_numeric(base.get("tickets"), errors="coerce").fillna(0).values
    for g in range(1, k + 1):
        m = grupo == g
        nombre = nombrar(zc.loc[g])
        while nombre in nombres.values():
            nombre += f" (grupo {g})"
        nombres[g] = nombre
        sub = base[m]
        rasgos = zc.loc[g].abs().sort_values(ascending=False).head(3).index
        filas.append({
            "Cluster": g, "Nombre": nombre, "Clientes": int(m.sum()), "% clientes": m.mean(),
            "Venta": venta[m].sum(), "% venta": venta[m].sum() / venta_tot if venta_tot else 0.0,
            "Ticket promedio": venta[m].sum() / tickets[m].sum() if tickets[m].sum() else 0.0,
            "Recencia media (días)": float(pd.to_numeric(sub["recencia_dias"], errors="coerce").mean())
            if "recencia_dias" in sub else np.nan,
            "Frecuencia media (tickets)": float(tickets[m].mean()),
            "Ciudad principal": _moda(sub["ciudad"]) if "ciudad" in sub else "Sin dato",
            "Categoría principal": _moda(sub["categoria_principal"]) if "categoria_principal" in sub else "Sin dato",
            "Rasgos (z medio)": "; ".join(f"{etiqueta(c)} {zc.loc[g, c]:+.1f}".replace(".", ",") for c in rasgos),
            "Acción sugerida": _accion(zc.loc[g]),
        })
    perfiles = pd.DataFrame(filas)
    perfil_z = zc.T.copy()
    perfil_z.columns = [f"{g} · {nombres[g]}" for g in perfil_z.columns]
    perfil_z.index = [etiqueta(c) for c in perfil_z.index]
    perfil_z.index.name = "Variable"
    cruce = None
    if "segmento" in base.columns:
        cruce = pd.crosstab(pd.Series(grupo, name="Cluster"), base["segmento"].fillna("Sin dato").values)
        cruce.columns.name = None
        cruce = cruce.reset_index()
    return {
        "k": k, "silueta": sil, "silueta_por_k": por_k, "etiquetas": etiquetas, "nombres": nombres,
        "perfiles": perfiles, "perfil_z": perfil_z.reset_index(), "cargas": cargas, "varianza": ratio,
        "scores": scores, "grupo": grupo, "lectura": lecturas(cargas, ratio), "base": base, "Z": Z,
        "cruce": cruce,
    }, None


def lecturas(cargas, ratio, n_lado=3):
    lados = [("a la derecha", "a la izquierda"), ("arriba", "abajo"), ("en un extremo", "en el otro")]
    out = []
    for j, col in enumerate(cargas.columns):
        c = cargas[col].sort_values()
        pos = _rasgos(c[c > 0.05].index[::-1], n_lado)
        neg = _rasgos(c[c < -0.05].index, n_lado)
        der, izq = lados[min(j, 2)]
        partes = []
        if pos:
            partes.append(f"{der}, clientes {_lista(pos)}")
        if neg:
            partes.append(f"{izq}, clientes {_lista(neg)}")
        pct = f"{ratio[j] * 100:.0f}".replace(".", ",")
        out.append(f"{col} ({pct} % de la variación): " + ("; ".join(partes) or "sin variables dominantes") + ".")
    return out


def _rasgos(cols, n):
    """Rasgos legibles sin repetir: «con más frecuencia», «que pagan con nequi», «de Armenia»."""
    out = []
    for col in cols:
        r = f"con más {ETIQUETAS[col]}" if col in ETIQUETAS else frase(col, 1)
        if r and r not in out:
            out.append(r)
        if len(out) == n:
            break
    return out


def _lista(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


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
    fig.savefig(ruta, dpi=DPI, facecolor="white", bbox_inches="tight")
    plt.close(fig)
    return ruta


def _titulo(g, nombre, ancho=30):
    return textwrap.fill(f"{g} · {nombre}", ancho)


RADAR = [("Frecuencia", "tickets", 1), ("Valor", "venta", 1), ("Recencia", "recencia_dias", -1),
         ("Ticket", "ticket_promedio", 1), ("Variedad", ("n_productos", "n_categorias"), 1),
         ("Fin de semana", "pct_fin_de_semana", 1), ("Descuento", "pct_descuento", 1),
         ("Crédito", "saldo_cartera", 1)]


def radar_valores(r):
    """Percentil 0–1 de cada eje por cliente; media por grupo. Recencia invertida (1 = compró hace poco)."""
    base = r["base"]
    ejes, vals = [], {}
    for nombre, col, signo in RADAR:
        col = next((c for c in (col if isinstance(col, tuple) else (col,)) if c in base.columns), None)
        if col is None:
            continue
        v = pd.to_numeric(base[col], errors="coerce") * signo
        if v.nunique(dropna=True) < 2:
            continue
        rk = v.rank(method="min")
        vals[nombre] = ((rk - 1) / max(rk.max() - 1, 1)).fillna(0.5).values
        ejes.append(nombre)
    if len(ejes) < 3:
        return None
    df = pd.DataFrame(vals)
    df["g"] = r["grupo"]
    return df.groupby("g")[ejes].mean(), df[ejes].mean()


def graf_radar(r, ruta):
    rv = radar_valores(r)
    if rv is None:
        return None
    medias, general = rv
    ejes = list(medias.columns)
    k = len(medias)
    nc = min(k, 4)
    nf = math.ceil(k / nc)
    ang = np.linspace(0, 2 * np.pi, len(ejes), endpoint=False).tolist()
    ang += ang[:1]
    fig, axs = plt.subplots(nf, nc, figsize=(3.4 * nc, 3.6 * nf), subplot_kw={"polar": True}, squeeze=False)
    for i, ax in enumerate(axs.ravel()):
        if i >= k:
            ax.set_visible(False)
            continue
        g = medias.index[i]
        v = medias.loc[g].tolist()
        gv = general.tolist()
        ax.plot(ang, gv + gv[:1], color="#999999", linewidth=0.8, linestyle="--")
        ax.plot(ang, v + v[:1], color=COLORES[g - 1], linewidth=1.8)
        ax.fill(ang, v + v[:1], color=COLORES[g - 1], alpha=0.25)
        ax.set_ylim(0, 1)
        ax.set_yticks([0.25, 0.5, 0.75], ["", "", ""])
        ax.set_xticks(ang[:-1], ejes, fontsize=7, color=TEXTO)
        ax.grid(color=GRIS_SUAVE, linewidth=0.6)
        ax.spines["polar"].set_color(GRIS_SUAVE)
        ax.set_title(_titulo(g, r["nombres"][g]), fontsize=8, color=TEXTO, pad=14)
    fig.suptitle("Perfil de cada segmento (0 = el más bajo, 1 = el más alto; línea punteada = promedio)",
                 color=TEXTO, fontsize=10, x=0.01, ha="left")
    fig.tight_layout()
    return _guardar(fig, ruta)


def graf_mapa(r, ruta, n_vectores=10):
    sc, grupo = r["scores"], r["grupo"]
    if sc.shape[1] < 2:
        return None
    rng = np.random.default_rng(SEMILLA)
    idx = np.sort(rng.choice(len(sc), size=min(len(sc), MUESTRA_MAPA), replace=False))
    fig, ax = plt.subplots(figsize=(10, 7.5))
    for g in range(1, r["k"] + 1):
        m = grupo[idx] == g
        ax.scatter(sc[idx][m, 0], sc[idx][m, 1], s=6, alpha=0.35, color=COLORES[g - 1], linewidths=0,
                   label=textwrap.shorten(f"{g} · {r['nombres'][g]}", 70, placeholder="…"))
    for g in range(1, r["k"] + 1):
        cx, cy = sc[grupo == g, 0].mean(), sc[grupo == g, 1].mean()
        ax.scatter([cx], [cy], s=260, color=COLORES[g - 1], edgecolors="white", linewidths=1.5, zorder=5)
        ax.text(cx, cy, str(g), ha="center", va="center", color="white", fontsize=9, fontweight="bold", zorder=6)
    L = r["cargas"].iloc[:, :2]
    norma = np.sqrt((L ** 2).sum(1)).sort_values(ascending=False).head(n_vectores)
    radio = np.percentile(np.sqrt((sc[idx, :2] ** 2).sum(1)), 95)
    esc = 0.9 * radio / max(norma.max(), 1e-12)
    for var in norma.index:
        x, y = L.loc[var].values * esc
        ax.annotate("", xy=(x, y), xytext=(0, 0),
                    arrowprops=dict(arrowstyle="-|>", color="#555555", linewidth=1.0), zorder=4)
        ax.text(x * 1.08, y * 1.08, etiqueta(var), fontsize=7.5, color=TEXTO, ha="center", va="center", zorder=7,
                bbox=dict(boxstyle="round,pad=0.15", facecolor="white", edgecolor="none", alpha=0.75))
    ax.axhline(0, color=GRIS_SUAVE, linewidth=0.6)
    ax.axvline(0, color=GRIS_SUAVE, linewidth=0.6)
    _estilo(ax)
    v = r["varianza"]
    ax.set_xlabel(f"Eje 1 ({v[0] * 100:.0f} % de la variación)".replace(".", ","), fontsize=9)
    ax.set_ylabel(f"Eje 2 ({v[1] * 100:.0f} % de la variación)".replace(".", ","), fontsize=9)
    ax.set_title("Mapa de clientes y variables: cada punto es un cliente, cada flecha una variable",
                 fontsize=11, loc="left")
    leg = ax.legend(frameon=False, fontsize=7.5, loc="upper center", bbox_to_anchor=(0.5, -0.09), ncol=2,
                    markerscale=3)
    for t in leg.get_texts():
        t.set_color(TEXTO)
    return _guardar(fig, ruta)


def graf_tamano(r, ruta):
    p = r["perfiles"][::-1]
    etq = [textwrap.shorten(f"{g} · {n}", 45, placeholder="…") for g, n in zip(p["Cluster"], p["Nombre"])]
    col = [COLORES[g - 1] for g in p["Cluster"]]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 0.6 * len(p) + 2), sharey=True)
    a1.barh(etq, p["Clientes"], color=col)
    a1.set_title("Clientes por segmento", fontsize=10, loc="left")
    a2.barh(etq, p["% venta"] * 100, color=col)
    a2.set_title("% de la venta por segmento", fontsize=10, loc="left")
    a2.xaxis.set_major_formatter(PercentFormatter(decimals=0))
    for ax, vals, fmt in ((a1, p["Clientes"].values, lambda v: f"{int(v):,}".replace(",", ".")),
                          (a2, p["% venta"].values * 100, lambda v: f"{v:.1f} %".replace(".", ","))):
        _estilo(ax)
        ax.grid(axis="x", color=GRIS_SUAVE, linewidth=0.5)
        ax.set_axisbelow(True)
        top = max(float(np.nanmax(vals)), 1)
        ax.set_xlim(min(0, float(np.nanmin(vals)) * 1.1), top * 1.2)
        for y, v in enumerate(vals):
            ax.text(max(v, 0) + top * 0.01, y, fmt(v), va="center", fontsize=7, color=TEXTO)
    fig.suptitle("Segmentos de comportamiento: tamaño y peso en la venta", color=TEXTO, fontsize=12,
                 x=0.01, ha="left")
    fig.tight_layout()
    return _guardar(fig, ruta)


def graficos(r, carpeta):
    rutas = [graf_radar(r, os.path.join(carpeta, "radar_segmentos.png")),
             graf_mapa(r, os.path.join(carpeta, "mapa_vectores.png")),
             graf_tamano(r, os.path.join(carpeta, "tamano_segmentos.png"))]
    return [x for x in rutas if x]


def tabla_componentes(r):
    cargas = r["cargas"].copy()
    cargas.index = [etiqueta(c) for c in cargas.index]
    cargas.index.name = "Variable"
    cargas = cargas.reindex(cargas.abs().max(axis=1).sort_values(ascending=False).index).reset_index()
    var = pd.DataFrame({"Eje": [f"Eje {j + 1}" for j in range(len(r["varianza"]))],
                        "% variación": r["varianza"], "% acumulado": np.cumsum(r["varianza"])})
    lect = pd.DataFrame({"Lectura": r["lectura"]})
    return [("Varianza explicada", var), ("Cómo leer los ejes", lect), ("Cargas de cada variable", cargas)]


def linea_segmentos(r):
    partes = [f"{g}) {r['nombres'][g]} ({f'{int(n):,}'.replace(',', '.')} clientes, "
              f"{f'{pv * 100:.1f}'.replace('.', ',')} % venta)"
              for g, n, pv in zip(r["perfiles"]["Cluster"], r["perfiles"]["Clientes"], r["perfiles"]["% venta"])]
    sil = f"{r['silueta']:.2f}".replace(".", ",")
    return f"k={r['k']}, silueta={sil}; " + "; ".join(partes)


# ---------------------------------------------------------------- consola
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("archivo")
    ap.add_argument("--salida", default=".")
    a = ap.parse_args(argv)
    os.makedirs(a.salida, exist_ok=True)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import perfil_clientes as pc

    leeme, cli, _, cats, meds = pc.leer(a.archivo)
    cli = pc.preparar(cli)
    corte = pc.fecha_corte(leeme, cli)
    if "ultima_compra" in cli.columns:
        cli["recencia_dias"] = (corte - cli["ultima_compra"]).dt.days
    r, nota = segmentar(cli, cats, meds)
    if r is None:
        print("NOTA: " + nota)
        return 0
    xlsx = os.path.join(a.salida, "Segmentacion_clientes.xlsx")
    with pd.ExcelWriter(xlsx, engine="openpyxl") as w:
        r["perfiles"].to_excel(w, sheet_name="Segmentos (clusters)", index=False)
        r["perfil_z"].to_excel(w, sheet_name="Perfil de variables", index=False)
        pc.escribir_bloques(w, "Componentes", tabla_componentes(r))
    archivos = [xlsx] + graficos(r, a.salida)
    print("SEGMENTOS: " + linea_segmentos(r))
    print("LECTURA: " + r["lectura"][0])
    print("ARCHIVOS: " + ", ".join(archivos))
    return 0


if __name__ == "__main__":
    sys.exit(main())

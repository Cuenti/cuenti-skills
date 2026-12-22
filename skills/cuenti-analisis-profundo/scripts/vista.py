"""Lo que el análisis le pregunta al detalle de ventas, contestado de dos formas con el mismo resultado:

- VistaPlana: sobre la tabla completa en memoria (el camino de siempre; usa exactamente las mismas funciones).
- VistaBloques: recorre el CSV del servidor por bloques de líneas (cada factura entera en un bloque) y guarda solo
  sumas por grupo, conteos y la serie de totales por factura. La memoria no depende de cuántas líneas tenga el
  periodo: sirve para periodos largos de empresas grandes (2026-12-12).

El análisis (analisis_cuenti, graficos_*, excel_cuenti, cuenti_lib.avisos) pregunta siempre a d.vista.
"""
import collections
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

import cuenti_lib as cl

VENTA = cl.VENTA
MEDIDAS = ("T.Neto antes de impuestos", "Cantidad", "T.Neto", "T.Costo", "T.Utilidad")
FILAS_DETALLE = 60000          # filas de la hoja «Detalle» del Excel de análisis
FILAS_BLOQUE = 20000


class VistaPlana:
    """Respuestas desde la tabla completa (archivo pequeño o export del usuario)."""

    def __init__(self, df):
        self.df = df

    @property
    def columnas(self):
        return self.df.columns

    def tiene(self, col):
        return col in self.df.columns and self.df[col].notna().any()

    def filas(self):
        return int(len(self.df))

    def nulos(self, col):
        return int(self.df[col].isna().sum())

    def nulos_pct(self, col):
        return self.df[col].isna().mean() * 100     # la misma cifra que el análisis siempre mostró

    def distintos(self, col):
        return self.df[col].nunique()

    def suma(self, col):
        return self.df[col].sum()

    def fecha_min(self):
        return self.df["Fecha"].min()

    def fecha_max(self):
        return self.df["Fecha"].max()

    def muestra(self):
        return cl.muestra(self.df)

    def indicadores(self):
        return cl.indicadores(self.df)

    def sin_costo(self):
        return cl.sin_costo(self.df)

    def sin_cobro(self):
        return cl.sin_cobro(self.df)

    def por_grupo(self, col, top=None):
        return cl.por_grupo(self.df, col, top)

    def costo_por(self, col):
        df = self.df
        return df["T.Costo"].groupby(df[col].fillna("(sin dato)").astype(str)).sum()

    def serie(self, clave):
        """Venta por «Día», «Mes» (periodo mensual), «Semana» (W-SUN), «Día de la semana» u «Hora»."""
        df = self.df
        if clave == "Mes":
            return df.groupby(df["Fecha"].dt.to_period("M"))[VENTA].sum()
        if clave == "Semana":
            return df.groupby(df["Fecha"].dt.to_period("W-SUN"))[VENTA].sum()
        return df.groupby(clave)[VENTA].sum()

    def mapa_calor(self):
        return self.df.pivot_table(index="Día de la semana", columns="Hora", values=VENTA, aggfunc="sum", fill_value=0)

    def pago_semana(self):
        df = self.df
        return pd.DataFrame({"Semana": df["Fecha"].dt.to_period("W-SUN").dt.start_time, "Medio de pago": df["Medio de pago"],
                             VENTA: df[VENTA]}).pivot_table(index="Semana", columns="Medio de pago", values=VENTA, aggfunc="sum", fill_value=0)

    def vendedores(self):
        return self.df.groupby("Vendedor").agg(Venta=(VENTA, "sum"), Documentos=("Documento", "nunique"))

    def crecimiento(self, col, mitad):
        df = self.df
        marca = np.where(df["Fecha"] <= mitad, 1, 2)
        base = pd.DataFrame({col: df[col].fillna("(sin dato)").astype(str), "_m": marca, VENTA: df[VENTA]})
        return base.pivot_table(index=col, columns="_m", values=VENTA, aggfunc="sum", fill_value=0)

    def canasta_datos(self, max_prod):
        """(frecuencia por producto, documentos con 2 a 15 productos del top como listas, total de documentos)."""
        df = self.df.loc[self.df[VENTA] > 0, ["Producto", "Documento"]]
        frec = df.groupby("Producto")["Documento"].nunique().sort_values(ascending=False)
        top = set(frec.head(max_prod).index)
        docs = df[df["Producto"].isin(top)].groupby("Documento")["Producto"].apply(lambda s: sorted(set(s)))
        docs = docs[docs.map(len).between(2, 15)]
        n_docs = df["Documento"].nunique() if len(df) else 0
        return frec, collections.Counter(itertools.chain.from_iterable(itertools.combinations(p, 2) for p in docs)), n_docs

    def totales_documento(self):
        return self.df.groupby("Documento")[VENTA].sum()

    def bajo_costo(self):
        df = self.df
        return df[(df["T.Utilidad"] < 0) & (df[VENTA] > 0)].groupby("Producto").agg(
            Líneas=(VENTA, "size"), Venta=(VENTA, "sum"), Pérdida=("T.Utilidad", "sum")).sort_values("Pérdida")

    def tabla_sin_cobro(self):
        df = self.df
        return df[(df[VENTA].fillna(0) == 0) & (df["T.Costo"].fillna(0) > 0)].groupby("Producto").agg(
            Líneas=(VENTA, "size"), Costo=("T.Costo", "sum")).sort_values("Costo", ascending=False)

    def hay_negativas(self):
        return bool((self.df[VENTA] < 0).any())

    def devoluciones(self):
        return self.df[self.df[VENTA] < 0]

    def primeras(self, n):
        return self.df.head(n)


# ---------------------------------------------------------------------------------------------- lectura por bloques
def _plan_columnas(archivo, meta, nombres):
    """Primera pasada: cómo convertir cada columna para que cada bloque tenga exactamente los valores y tipos de la
    tabla completa (la deducción de tipos de pandas depende de TODOS los valores de la columna)."""
    from pandas._libs.parsers import STR_NA_VALUES
    fechas, numeros = set(meta["fechas"]), set(meta["numeros"])
    tipos = {c: "float64" if c in numeros else "category" for c in nombres}
    est = {c: {"obj": False, "valores": set(), "vacia": False, "llena": False, "entera": True} for c in nombres}
    for crudo in pd.read_csv(archivo, dtype=tipos, keep_default_na=False, na_values=[""], float_precision="round_trip",
                             chunksize=FILAS_BLOQUE):
        for c in nombres:
            s, e = crudo[c], est[c]
            nan = bool(s.isna().any())
            e["vacia"] |= nan
            e["llena"] |= not s.isna().all()
            if c in numeros:
                v = s.to_numpy()
                e["entera"] &= (not nan) and bool(np.all(np.floor(v) == v)) and bool(np.all(np.abs(v) < 2 ** 53))
            elif c not in fechas and not e["obj"]:
                cats = list(s.cat.categories)
                if cats and cl._inferir(c, cats).dtype == object:
                    e["obj"], e["valores"] = True, set()
                else:
                    e["valores"].update(cats)
    plan = {}
    for c in nombres:
        e = est[c]
        if not e["llena"]:
            r = cl._inferir(c, [""])
            plan[c] = ("vacia", r.dtype, r.iloc[0])
        elif c in numeros:
            plan[c] = ("entero",) if e["entera"] else ("real",)
        elif c in fechas:
            plan[c] = ("fecha",)
        elif e["obj"]:
            plan[c] = ("texto", STR_NA_VALUES)
        else:                                   # todos los valores parecen números o booleanos: la conversión global
            vals = sorted(e["valores"])
            r = cl._inferir(c, vals + ([""] if e["vacia"] else []))
            plan[c] = ("convertida", dict(zip(vals, r.to_numpy()[:len(vals)])), r.dtype,
                       r.iloc[-1] if e["vacia"] else None)
    return tipos, plan


def _convertir(crudo, nombres, plan):
    out = {}
    n = len(crudo)
    for c in nombres:
        s, p = crudo[c], plan[c]
        if p[0] == "vacia":
            out[c] = pd.Series(np.full(n, p[2], dtype=p[1]), name=c)
        elif p[0] == "entero":
            out[c] = pd.Series(s.to_numpy().astype("int64"), name=c)
        elif p[0] == "real":
            out[c] = pd.Series(s.to_numpy(), name=c)
        elif p[0] == "fecha":
            cats = pd.to_datetime(s.cat.categories, format="%Y-%m-%d %H:%M:%S.%f").to_numpy()
            out[c] = pd.Series(np.append(cats, np.datetime64("NaT", "ns"))[s.cat.codes.to_numpy()].astype("datetime64[ns]"), name=c)
        elif p[0] == "texto":
            tabla = np.empty(len(s.cat.categories) + 1, dtype=object)
            tabla[:-1] = [np.nan if v in p[1] else v for v in s.cat.categories]
            tabla[-1] = np.nan
            out[c] = pd.Series(tabla[s.cat.codes.to_numpy()], name=c)
        else:
            _, mapa, dtype, vacio = p
            tabla = np.empty(len(s.cat.categories) + 1, dtype=dtype)
            tabla[:-1] = [mapa[v] for v in s.cat.categories]
            if vacio is not None:
                tabla[-1] = vacio
            out[c] = pd.Series(tabla[s.cat.codes.to_numpy()], name=c)
    return pd.DataFrame(out, copy=False)


def _bloques(archivo, nombres, plan, tipos):
    """Bloques ya convertidos y con las columnas derivadas, cortados donde cambia el documento: una factura nunca
    queda partida entre dos bloques (así los conteos de documentos por grupo se suman sin repetir)."""
    resto = None
    for crudo in pd.read_csv(archivo, dtype=tipos, keep_default_na=False, na_values=[""], float_precision="round_trip",
                             chunksize=FILAS_BLOQUE):
        b = _convertir(crudo, nombres, plan)
        b.columns = [str(c).strip() for c in b.columns]
        cl._numericas(b)
        cl._derivadas(b)
        if resto is not None:
            b = pd.concat([resto, b], ignore_index=True)
        doc = b["Documento"].to_numpy()
        corte = len(b)
        while corte > 0 and doc[corte - 1] == doc[-1]:
            corte -= 1
        resto = b.iloc[corte:].reset_index(drop=True)
        if corte:
            yield b.iloc[:corte].reset_index(drop=True)
    if resto is not None and len(resto):
        yield resto


def _devolver_memoria():
    import gc
    gc.collect()
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").malloc_trim(0)
    except (OSError, AttributeError):
        pass


def _limpiar(v):
    return cl.re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v


class VistaBloques:
    """Respuestas armadas recorriendo el CSV del servidor por bloques. Mismos resultados que VistaPlana (las sumas
    pueden diferir en el último decimal por el orden de la suma)."""

    def __init__(self, archivo, max_canasta=60):
        archivo = Path(archivo)
        meta = json.loads(archivo.with_suffix(".leeme.json").read_text(encoding="utf-8"))
        nombres = list(pd.read_csv(archivo, nrows=0).columns)
        tipos, plan = _plan_columnas(archivo, meta, nombres)
        self._args = (archivo, nombres, plan, tipos)
        self._pasada1(max_canasta)
        _devolver_memoria()
        self._pasada2()
        _devolver_memoria()

    # ------------------------------------------------------------------ pasada 1: unificación, fechas, frecuencias
    def _pasada1(self, max_canasta):
        conteos = {c: {} for c in cl.COLUMNAS_UNIFICAR}
        self.fmin = self.fmax = None
        self._cols, self._tipos_obj = None, {}
        frec = None
        docs_pos = 0
        sin_cobro = False
        for b in _bloques(*self._args):
            if self._cols is None:
                self._cols = list(b.columns)
            for col in cl.COLUMNAS_UNIFICAR:
                if col in b.columns and b[col].dtype == object:
                    self._tipos_obj[col] = True
                    limpia = b[col].map(cl._memo(_limpiar))
                    limpia = limpia.where(limpia != "", None)
                    cuenta = conteos[col]
                    for v in limpia:
                        if isinstance(v, str):
                            cuenta[v] = cuenta.get(v, 0) + 1
            if b["Fecha"].notna().any():
                lo, hi = b["Fecha"].min(), b["Fecha"].max()
                self.fmin = lo if self.fmin is None or lo < self.fmin else self.fmin
                self.fmax = hi if self.fmax is None or hi > self.fmax else self.fmax
            # la unificación no toca «Producto» ni «Documento» (solo espacios): la frecuencia del combo se puede contar ya
            pos = b.loc[b[VENTA] > 0, ["Producto", "Documento"]]
            pos = pos.assign(Producto=pos["Producto"].map(cl._memo(_limpiar)))
            f = pos.groupby("Producto")["Documento"].nunique()
            frec = f if frec is None else frec.add(f, fill_value=0)
            docs_pos += pos["Documento"].nunique() if len(pos) else 0
            if "T.Costo" in b.columns:
                sin_cobro |= bool(((b[VENTA].fillna(0) == 0) & (b["T.Costo"].fillna(0) > 0)).any())
        # la misma elección que cuenti_lib.unificar_texto: por clave (en orden), la escritura más frecuente
        self.elegido, self.unificadas = {}, []
        for col in cl.COLUMNAS_UNIFICAR:
            if not self._tipos_obj.get(col):
                continue
            por_clave = {}
            for v, n in conteos[col].items():
                por_clave.setdefault(cl._clave_texto(v), []).append((v, n))
            elegido = {}
            for clave in sorted(por_clave):
                vs = por_clave[clave]
                variantes = pd.Series([n for _, n in vs], index=[v for v, _ in vs]).sort_values(ascending=False)
                elegido[clave] = variantes.index[0]
                if len(variantes) > 1:
                    self.unificadas.append((col, list(variantes.index), variantes.index[0]))
            self.elegido[col] = elegido
        frec = (frec if frec is not None else pd.Series(dtype="int64")).astype("int64")
        frec.index.name = "Producto"
        frec.name = "Documento"
        self._frec = frec.sort_values(ascending=False)
        self._top = set(self._frec.head(max_canasta).index)
        self._docs_pos = int(docs_pos)
        self._hay_sin_cobro = sin_cobro

    def _unificar(self, b):
        for col in ("Producto", "Cliente", "Referencia"):
            if col in b.columns and b[col].dtype == object:
                b[col] = b[col].map(cl._memo(_limpiar))
        for col, elegido in self.elegido.items():
            if col not in b.columns or b[col].dtype != object:
                continue
            limpia = b[col].map(cl._memo(_limpiar))
            limpia = limpia.where(limpia != "", None)
            claves = limpia.map(cl._memo(lambda v: cl._clave_texto(v) if isinstance(v, str) else None))
            b[col] = [elegido.get(c) if c is not None else v for c, v in zip(claves, limpia)]
        return b

    # ------------------------------------------------------------------ pasada 2: sumas por grupo
    def _pasada2(self):
        def sumar(acc, k, parcial):
            acc[k] = parcial if k not in acc else acc[k].add(parcial, fill_value=0)

        mit = self.mitad()
        self.n = 0
        self._nulos = collections.Counter()
        self._notna = collections.Counter()
        self._sumas = collections.defaultdict(float)
        self._enteras = {}
        self._docs = 0
        self._grupos, self._costos, self._series, self._crec, self._otros = {}, {}, {}, {}, {}
        self._distintos = collections.defaultdict(set)
        self._pares = collections.Counter()
        self._tickets = []
        self._neg = []
        self._neg_n = 0
        self._primeras = []
        self._n_primeras = 0
        sc = {"filas": 0, "total": 0, "venta_marca": 0.0, "venta_pos": 0.0, "venta_con": 0.0, "costo_con": 0.0}
        sg = {"filas": 0, "costo": 0.0, "productos": set()}
        for b in _bloques(*self._args):
            b = self._unificar(b)
            self.n += len(b)
            if self._n_primeras < FILAS_DETALLE:
                self._primeras.append(b.head(FILAS_DETALLE - self._n_primeras))
                self._n_primeras += len(self._primeras[-1])
            for c in b.columns:
                self._nulos[c] += int(b[c].isna().sum())
                self._notna[c] += int(b[c].notna().sum())
            for c in MEDIDAS:
                if c in b.columns:
                    if b[c].dtype.kind == "i":
                        self._enteras[c] = self._enteras.get(c, 0) + int(b[c].sum())
                    else:
                        self._sumas[c] += float(b[c].sum())
            self._docs += int(b["Documento"].nunique())
            for c in ("Vendedor", "Medio de pago"):
                if c in b.columns:
                    self._distintos[c].update(b[c].dropna().unique())
            costo = "T.Costo" in b.columns
            for col in set(cl.COLUMNAS_UNIFICAR + ["Producto", "Referencia"]) & set(b.columns):
                clave = b[col].fillna("(sin dato)").astype(str)
                g = b.groupby(clave)
                parcial = pd.DataFrame({"Venta": g[VENTA].sum(), "Documentos": g["Documento"].nunique()})
                if "Cantidad" in b.columns:
                    parcial["Cantidad"] = g["Cantidad"].sum()
                if costo:
                    parcial["Costo"] = g["T.Costo"].sum()
                sumar(self._grupos, col, parcial)
            for clave, s in (("Día", b.groupby("Día")[VENTA].sum()),
                             ("Mes", b.groupby(b["Fecha"].dt.to_period("M"))[VENTA].sum()),
                             ("Semana", b.groupby(b["Fecha"].dt.to_period("W-SUN"))[VENTA].sum()),
                             ("Día de la semana", b.groupby("Día de la semana")[VENTA].sum()),
                             ("Hora", b.groupby("Hora")[VENTA].sum())):
                sumar(self._series, clave, s)
            sumar(self._otros, "calor", b.pivot_table(index="Día de la semana", columns="Hora", values=VENTA, aggfunc="sum", fill_value=0))
            if "Medio de pago" in b.columns:
                sumar(self._otros, "pago_semana", pd.DataFrame({"Semana": b["Fecha"].dt.to_period("W-SUN").dt.start_time,
                      "Medio de pago": b["Medio de pago"], VENTA: b[VENTA]}).pivot_table(
                      index="Semana", columns="Medio de pago", values=VENTA, aggfunc="sum", fill_value=0))
            if "Vendedor" in b.columns:
                sumar(self._otros, "vendedores", b.groupby("Vendedor").agg(Venta=(VENTA, "sum"), Documentos=("Documento", "nunique")))
            if mit is not None:
                marca = np.where(b["Fecha"] <= mit, 1, 2)
                for col in ("Producto", "Categoría", "Ciudad", "Departamento", "Marca"):
                    if col in b.columns:
                        base = pd.DataFrame({col: b[col].fillna("(sin dato)").astype(str), "_m": marca, VENTA: b[VENTA]})
                        sumar(self._crec, col, base.pivot_table(index=col, columns="_m", values=VENTA, aggfunc="sum", fill_value=0))
            # combos: documentos con productos del top
            pos = b.loc[b[VENTA] > 0, ["Producto", "Documento"]]
            docs = pos[pos["Producto"].isin(self._top)].groupby("Documento")["Producto"].apply(lambda s: sorted(set(s)))
            docs = docs[docs.map(len).between(2, 15)]
            self._pares.update(itertools.chain.from_iterable(itertools.combinations(p, 2) for p in docs))
            self._tickets.append(b.groupby("Documento")[VENTA].sum().to_numpy())   # solo los valores: el número no se usa
            if "T.Utilidad" in b.columns and "Producto" in b.columns:
                sumar(self._otros, "bajo_costo", b[(b["T.Utilidad"] < 0) & (b[VENTA] > 0)].groupby("Producto").agg(
                    Líneas=(VENTA, "size"), Venta=(VENTA, "sum"), Pérdida=("T.Utilidad", "sum")))
            if costo:
                marca = (b[VENTA].fillna(0) == 0) & (b["T.Costo"].fillna(0) > 0)
                sg["filas"] += int(marca.sum())
                sg["costo"] += float(b.loc[marca, "T.Costo"].sum())
                if "Producto" in b.columns:
                    sg["productos"].update(b.loc[marca, "Producto"].dropna().unique())
                    sumar(self._otros, "sin_cobro", b[marca].groupby("Producto").agg(Líneas=(VENTA, "size"), Costo=("T.Costo", "sum")))
                u = b.groupby("Documento").agg(**{VENTA: (VENTA, "sum"), "T.Costo": ("T.Costo", "sum")}) if self._hay_sin_cobro else b
                m2 = (u["T.Costo"].fillna(0) <= 0) & (u[VENTA] > 0)
                sc["filas"] += int(m2.sum())
                sc["total"] += int(len(u))
                sc["venta_marca"] += float(u.loc[m2, VENTA].sum())
                sc["venta_pos"] += float(u.loc[u[VENTA] > 0, VENTA].sum())
                sc["venta_con"] += float(u.loc[~m2, VENTA].sum())
                sc["costo_con"] += float(u.loc[~m2, "T.Costo"].sum())
            neg = b[VENTA] < 0
            if neg.any():
                self._neg_n += int(neg.sum())
                self._neg.append(b.loc[neg, [c for c in ("Fecha", "Documento", "Producto", VENTA) if c in b.columns]])
        self._sc, self._sg = sc, sg

    # ------------------------------------------------------------------ respuestas
    @property
    def columnas(self):
        return self._cols

    def tiene(self, col):
        return col in self._cols and self._notna[col] > 0

    def filas(self):
        return self.n

    def nulos(self, col):
        return self._nulos[col]

    def nulos_pct(self, col):
        return self._nulos[col] / self.n * 100 if self.n else float("nan")

    def distintos(self, col):
        return len(self._distintos[col])

    def suma(self, col):
        return self._enteras[col] if col in self._enteras else self._sumas[col]

    def fecha_min(self):
        return self.fmin

    def fecha_max(self):
        return self.fmax

    def mitad(self):
        if self.fmin is None or (self.fmax - self.fmin).days < 13:
            return None
        return self.fmin + (self.fmax - self.fmin) / 2

    def muestra(self):
        dias = (self.fmax.normalize() - self.fmin.normalize()).days + 1 if self.fmin is not None else 0
        docs = self._docs
        return {"documentos": docs, "dias": int(dias), "tendencias": dias >= 14 and docs >= 30,
                "dias_semana": dias >= 21 and docs >= 30, "horas": docs >= 30}

    def indicadores(self):
        venta = self.suma(VENTA) if VENTA in self._cols else 0.0
        res = {"filas": self.n, "venta": float(venta)}
        if "Documento" in self._cols:
            res["documentos"] = self._docs
            res["ticket"] = float(venta / res["documentos"]) if res["documentos"] else 0.0
        if "Cantidad" in self._cols:
            res["cantidad"] = float(self.suma("Cantidad"))
        if "T.Neto" in self._cols:
            res["neto"] = float(self.suma("T.Neto"))
            res["desglose"] = cl.desglose(venta, res["neto"], *(self.suma(c) if c in self._cols else 0.0 for c in ("Domicilio", "Propina")))
        if self.tiene("T.Costo"):
            res["costo"] = float(self.suma("T.Costo"))
            res["utilidad"] = float(venta - res["costo"])
            res["margen"] = float(res["utilidad"] / venta * 100) if venta else 0.0
        return res

    def sin_cobro(self):
        sg = self._sg
        if "T.Costo" not in self._cols or not sg["filas"]:
            return None
        venta_total = float(self.suma(VENTA))
        return {"filas": sg["filas"], "costo": sg["costo"], "pct_venta": sg["costo"] / venta_total * 100 if venta_total > 0 else None,
                "productos": len(sg["productos"]) if "Producto" in self._cols else None, "por_linea": "Producto" in self._cols}

    def sin_costo(self):
        if not self.tiene("T.Costo"):
            return None
        sc = self._sc
        unidad = "documentos" if self._hay_sin_cobro or "Producto" not in self._cols else "líneas de factura"
        return {"filas": sc["filas"], "total": sc["total"], "unidad": unidad, "venta": sc["venta_marca"],
                "pct_venta": float(sc["venta_marca"] / sc["venta_pos"] * 100) if sc["venta_pos"] else 0.0,
                "margen_con_costo": float((sc["venta_con"] - sc["costo_con"]) / sc["venta_con"] * 100) if sc["venta_con"] > 0 else None}

    def por_grupo(self, col, top=None):
        """Lo mismo que cuenti_lib.por_grupo, desde las sumas por grupo."""
        if col not in self._grupos:
            return pd.DataFrame()
        g = self._grupos[col]
        g.index.name = col
        r = g["Venta"].to_frame("Venta")
        r["Documentos"] = g["Documentos"].astype("int64")
        if "Cantidad" in g:
            r["Cantidad"] = g["Cantidad"].astype("int64") if "Cantidad" in self._enteras else g["Cantidad"]
        if "Costo" in g and self.tiene("T.Costo"):
            r["Margen %"] = (r["Venta"] - g["Costo"]) / r["Venta"].where(r["Venta"] != 0) * 100
        r["Participación %"] = r["Venta"] / r["Venta"].sum() * 100 if r["Venta"].sum() else 0
        r = r.sort_values("Venta", ascending=False)
        return r.head(top) if top else r

    def costo_por(self, col):
        s = self._grupos[col]["Costo"].copy()
        s.index.name = col
        return s

    def serie(self, clave):
        s = self._series[clave].copy()
        s.name = VENTA
        s.index.name = "Fecha" if clave in ("Mes", "Semana") else clave
        return s

    def mapa_calor(self):
        return self._otros["calor"].fillna(0)

    def pago_semana(self):
        return self._otros.get("pago_semana", pd.DataFrame()).fillna(0)

    def vendedores(self):
        g = self._otros["vendedores"].copy()
        g["Documentos"] = g["Documentos"].astype("int64")
        return g

    def crecimiento(self, col, mitad):
        return self._crec[col].fillna(0)

    def canasta_datos(self, max_prod):
        return self._frec, self._pares, self._docs_pos

    def totales_documento(self):
        return pd.Series(np.concatenate(self._tickets) if self._tickets else np.array([], dtype=float), name=VENTA)

    def bajo_costo(self):
        t = self._otros.get("bajo_costo")
        if t is None:
            return pd.DataFrame(columns=["Líneas", "Venta", "Pérdida"])
        t = t.copy()
        t["Líneas"] = t["Líneas"].astype("int64")
        return t.sort_values("Pérdida")

    def tabla_sin_cobro(self):
        t = self._otros.get("sin_cobro")
        if t is None:
            return pd.DataFrame(columns=["Líneas", "Costo"])
        t = t.copy()
        t["Líneas"] = t["Líneas"].astype("int64")
        return t.sort_values("Costo", ascending=False)

    def hay_negativas(self):
        return self._neg_n > 0

    def devoluciones(self):
        return pd.concat(self._neg, ignore_index=True) if self._neg else pd.DataFrame(columns=[VENTA])

    def primeras(self, n):
        if isinstance(self._primeras, list):          # se arma una vez: la hoja «Detalle» y d.detalle comparten la tabla
            self._primeras = pd.concat(self._primeras, ignore_index=True) if self._primeras else pd.DataFrame(columns=self._cols)
        return self._primeras.head(n)


def cargar_bloques(archivo):
    """Datos para el análisis de un CSV del servidor sin cargar sus líneas: contexto y columnas del «Léeme», la vista
    por bloques y una tabla pequeña (las primeras líneas) para la hoja «Detalle» del Excel."""
    archivo = Path(archivo)
    meta = json.loads(archivo.with_suffix(".leeme.json").read_text(encoding="utf-8"))
    from pandas.io.parsers import TextParser
    filas = [list(f) + [""] * (2 - len(f)) for f in meta["leeme"]]
    contexto, columnas = cl._interpretar_leeme(TextParser(filas, header=None, skip_blank_lines=False).read())
    v = VistaBloques(archivo)
    d = cl.Datos(contexto, columnas, v.primeras(FILAS_DETALLE), None, "productos" if "Producto" in v.columnas else "documentos")
    d.unificadas = v.unificadas
    d.vista = v
    return d

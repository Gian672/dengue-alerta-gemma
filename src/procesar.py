"""Convierte los datos crudos en un panel semana-epidemiológica × distrito.

Entrada (data/raw/):
  dengue.csv            casos individuales del CDC-MINSA (obligatorio)
  distritos.csv         ubigeo, distrito, provincia, departamento, lat, lon (obligatorio)
  clima_nasa_power.csv  clima diario por distrito (de src.descargar_datos)
  oni.csv               ONI mensual (de src.descargar_datos)
  icen.csv              anio, mes, icen (opcional, IGP)
  poblacion.csv         ubigeo, anio, poblacion (opcional, INEI)

Salida: data/processed/panel.csv con una fila por distrito y semana.
"""
import argparse
import unicodedata

import numpy as np
import pandas as pd
from epiweeks import Week

from .config import DATA_RAW, PANEL

# Nombres posibles de cada columna en el CSV del MINSA (por si cambian).
CANDIDATAS = {
    "anio": ["ano", "anio", "year", "ano_epi"],
    "semana": ["semana", "se", "semana_epi", "semana_epidemiologica"],
    "ubigeo": ["ubigeo", "ubigeo_distrito", "cod_ubigeo", "ubigeo_dist"],
    "enfermedad": ["enfermedad", "diagnostic", "diagnostico", "diresa_enfermedad"],
    "departamento": ["departamento", "dpto", "departamen"],
    "tipo_dx": ["tipo_dx", "tipo_diagnostico", "tipodx"],
}


def _norm(texto: str) -> str:
    t = unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode()
    return t.strip().lower().replace(" ", "_")


def _leer_csv(ruta):
    for enc in ("utf-8", "latin-1"):
        try:
            with open(ruta, encoding=enc) as f:
                cabecera = f.readline()
            sep = ";" if cabecera.count(";") > cabecera.count(",") else ","
            return pd.read_csv(ruta, sep=sep, encoding=enc, dtype=str, low_memory=False)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No se pudo leer {ruta}")


def _buscar(df, clave, obligatoria=True):
    for c in CANDIDATAS[clave]:
        if c in df.columns:
            return c
    if obligatoria:
        raise KeyError(
            f"No encontré la columna '{clave}'. Columnas disponibles: {list(df.columns)}. "
            f"Agrega el nombre correcto a CANDIDATAS en src/procesar.py")
    return None


def cargar_dengue(departamento=None) -> pd.DataFrame:
    ruta = DATA_RAW / "dengue.csv"
    if not ruta.exists():  # aceptar el nombre original del MINSA
        candidatos = sorted(DATA_RAW.glob("*dengue*.csv"))
        if not candidatos:
            raise FileNotFoundError("Pon el CSV de dengue del MINSA en data/raw/ (ver docs/DATOS.md)")
        ruta = candidatos[-1]
    print(f"Leyendo {ruta.name}...")
    df = _leer_csv(ruta)
    df.columns = [_norm(c) for c in df.columns]
    c_anio, c_sem, c_ubi = _buscar(df, "anio"), _buscar(df, "semana"), _buscar(df, "ubigeo")
    c_enf = _buscar(df, "enfermedad", obligatoria=False)
    c_dep = _buscar(df, "departamento", obligatoria=False)
    if c_enf:  # por si el archivo trae otras enfermedades
        df = df[df[c_enf].str.contains("DENGUE", case=False, na=False)]
    c_tdx = _buscar(df, "tipo_dx", obligatoria=False)
    if c_tdx:  # contar confirmados (C) y probables (P), como el CDC; sin sospechosos (S)
        antes = len(df)
        df = df[df[c_tdx].str.strip().str.upper().isin(["C", "P"])]
        print(f"Filtro tipo_dx C/P: {antes:,} -> {len(df):,} filas")
    if departamento and c_dep:
        df = df[df[c_dep].map(_norm) == _norm(departamento)]
    out = pd.DataFrame({
        "ubigeo": df[c_ubi].str.zfill(6),
        "anio": pd.to_numeric(df[c_anio], errors="coerce"),
        "semana": pd.to_numeric(df[c_sem], errors="coerce"),
    }).dropna()
    out = out.astype({"anio": int, "semana": int})
    casos = out.groupby(["ubigeo", "anio", "semana"]).size().rename("casos").reset_index()
    print(f"Dengue: {len(out):,} casos en {casos['ubigeo'].nunique()} distritos")
    return casos


def calendario(anio_ini: int, anio_fin: int) -> pd.DataFrame:
    """Todas las semanas epidemiológicas (domingo a sábado, igual que MINSA)."""
    filas = []
    for a in range(anio_ini, anio_fin + 1):
        w = Week(a, 1)
        while w.year == a:
            filas.append({"anio": a, "semana": w.week, "fecha": pd.Timestamp(w.startdate())})
            w += 1
    return pd.DataFrame(filas)


def semana_de(fechas: pd.Series) -> pd.DataFrame:
    w = fechas.map(lambda d: Week.fromdate(d.date()))
    return pd.DataFrame({"anio": w.map(lambda x: x.year), "semana": w.map(lambda x: x.week)})


def convertir_indices_igp():
    """Convierte los .txt del IGP (ICEN e índices E y C) a CSV simples."""
    for txt, salida, cols in (("icen.txt", "icen.csv", ["icen"]),
                              ("indices_ec.txt", "indices_ec.csv", ["e_index", "c_index"])):
        ruta = DATA_RAW / txt
        if not ruta.exists():
            continue
        filas = []
        for linea in ruta.read_text(encoding="latin-1").splitlines():
            partes = linea.split()
            if len(partes) == 2 + len(cols) and partes[0].isdigit() and partes[1].isdigit():
                try:
                    filas.append([int(partes[0]), int(partes[1])] + [float(x) for x in partes[2:]])
                except ValueError:
                    continue
        if filas:
            pd.DataFrame(filas, columns=["anio", "mes"] + cols).to_csv(DATA_RAW / salida, index=False)
            print(f"{txt}: {len(filas)} meses -> data/raw/{salida}")


def construir_panel(departamento=None) -> pd.DataFrame:
    distritos = pd.read_csv(DATA_RAW / "distritos.csv", dtype={"ubigeo": str})
    distritos["ubigeo"] = distritos["ubigeo"].str.zfill(6)
    casos = cargar_dengue(departamento)
    casos = casos[casos["ubigeo"].isin(distritos["ubigeo"])]

    cal = calendario(casos["anio"].min(), casos["anio"].max())
    # Cortar en la última semana con datos: las semanas futuras NO son "cero casos"
    ultima = casos.sort_values(["anio", "semana"]).iloc[-1]
    fecha_ultima = cal.loc[(cal["anio"] == ultima["anio"]) & (cal["semana"] == ultima["semana"]),
                           "fecha"].iloc[0]
    cal = cal[cal["fecha"] <= fecha_ultima]
    panel = distritos.merge(cal, how="cross")
    panel = panel.merge(casos, on=["ubigeo", "anio", "semana"], how="left")
    panel["casos"] = panel["casos"].fillna(0).astype(int)  # semana sin notificación = 0

    # Clima diario -> semanal
    ruta_clima = DATA_RAW / "clima_nasa_power.csv"
    if ruta_clima.exists():
        cl = pd.read_csv(ruta_clima, dtype={"ubigeo": str}, parse_dates=["fecha"])
        cl["ubigeo"] = cl["ubigeo"].str.zfill(6)
        cl[["anio", "semana"]] = semana_de(cl["fecha"])
        cl = cl.groupby(["ubigeo", "anio", "semana"]).agg(
            precip_mm=("precip_mm", "sum"), temp_c=("temp_c", "mean"),
            hum_rel=("hum_rel", "mean")).reset_index()
        panel = panel.merge(cl, on=["ubigeo", "anio", "semana"], how="left")
    else:
        print("⚠ Sin clima: corre `python -m src.descargar_datos` para incluirlo")
        panel[["precip_mm", "temp_c", "hum_rel"]] = np.nan

    # Índices de El Niño (mensuales) -> por mes de inicio de la semana
    panel["mes"] = panel["fecha"].dt.month
    panel["anio_cal"] = panel["fecha"].dt.year
    convertir_indices_igp()
    for nombre, cols in (("oni", ["oni"]), ("icen", ["icen"]),
                         ("indices_ec", ["e_index", "c_index"])):
        ruta = DATA_RAW / f"{nombre}.csv"
        if ruta.exists():
            idx = pd.read_csv(ruta)[["anio", "mes"] + cols]
            idx = idx.rename(columns={"anio": "anio_cal"})
            panel = panel.merge(idx, on=["anio_cal", "mes"], how="left")
        else:
            panel[cols] = np.nan

    # Población (opcional): para calcular incidencia
    ruta_pob = DATA_RAW / "poblacion.csv"
    if ruta_pob.exists():
        pob = pd.read_csv(ruta_pob, dtype={"ubigeo": str})
        pob["ubigeo"] = pob["ubigeo"].str.zfill(6)
        panel = panel.merge(pob, on=["ubigeo", "anio"], how="left")
        panel["poblacion"] = panel.groupby("ubigeo")["poblacion"].transform(
            lambda s: s.ffill().bfill())
    else:
        panel["poblacion"] = np.nan

    panel = panel.drop(columns=["mes", "anio_cal"]).sort_values(["ubigeo", "fecha"])
    panel.to_csv(PANEL, index=False)
    print(f"Panel: {len(panel):,} filas ({panel['ubigeo'].nunique()} distritos) -> {PANEL}")
    return panel


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--departamento", default=None, help="ej. PIURA")
    construir_panel(ap.parse_args().departamento)

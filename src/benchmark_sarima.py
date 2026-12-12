"""Benchmark econométrico clásico: SARIMA y SARIMAX, por provincia.

Por qué con términos de Fourier y no SARIMA(·)(·)₅₂ "puro":
con datos SEMANALES el período estacional es 52, y un SARIMA con s=52 es
lentísimo e inestable de estimar. La alternativa estándar en la literatura de
pronóstico (Hyndman & Athanasopoulos, "Forecasting: Principles and Practice",
sección de regresión armónica dinámica) es modelar la estacionalidad anual con
términos de Fourier y la dinámica de corto plazo con un ARIMA:

    SARIMA  ≈  ARIMA(1,0,1) + Fourier(K=2)                 sobre log(1 + casos)
    SARIMAX ≈  ARIMA(1,0,1) + Fourier(K=2) + lluvia + ICEN  (clima rezagado)

Reglas para que la comparación sea justa (las mismas del modelo principal):
- mismo horizonte (suma de las próximas 4 semanas),
- mismo retraso de notificación,
- mismo backtest año por año con purga.

Uso:
    python -m src.benchmark_sarima                  # todos los años del backtest
    python -m src.benchmark_sarima --anios 2017,2023
"""
import argparse
import json
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from .config import (DATA_PROC, HORIZONTE, PANEL, PRED_BACKTEST, REPORTS,
                     RETRASO_NOTIFICACION)

K_FOURIER = 2
PRED_SARIMA = DATA_PROC / "predicciones_sarima.csv"
REPORTE = REPORTS / "benchmark_sarima.json"


def _por_provincia(panel: pd.DataFrame) -> pd.DataFrame:
    g = panel.groupby(["provincia", "fecha"])
    df = g.agg(casos=("casos", "sum"), semana=("semana", "first"), anio=("anio", "first"),
               precip_mm=("precip_mm", "mean"), icen=("icen", "mean")).reset_index()
    df = df.sort_values(["provincia", "fecha"])
    gp = df.groupby("provincia", group_keys=False)
    df["y"] = gp["casos"].transform(lambda s: s.rolling(HORIZONTE).sum().shift(-HORIZONTE))
    # Clima rezagado lo suficiente para que, al pronosticar t+1..t+4, ya sea conocido en t.
    rezago = HORIZONTE + RETRASO_NOTIFICACION
    df["x_lluvia"] = gp["precip_mm"].transform(lambda s: s.rolling(4, min_periods=1).sum()
                                               .shift(rezago))
    df["x_icen"] = gp["icen"].transform(lambda s: s.shift(max(8, rezago)))
    for k in range(1, K_FOURIER + 1):
        df[f"sin{k}"] = np.sin(2 * np.pi * k * df["semana"] / 52.18)
        df[f"cos{k}"] = np.cos(2 * np.pi * k * df["semana"] / 52.18)
    return df


def _pronosticos(serie: pd.DataFrame, exog_cols, anio: int) -> pd.DataFrame | None:
    """Ajusta con datos previos al año y pronostica cada semana del año (h=4)."""
    serie = serie.reset_index(drop=True)
    z = np.log1p(serie["casos"].astype(float))
    X = serie[exog_cols].astype(float)
    if X.isna().all().any():
        return None
    X = X.ffill().bfill()
    inicio = serie.loc[serie["anio"] == anio, "fecha"].min()
    if pd.isna(inicio):
        return None
    corte = inicio - pd.Timedelta(weeks=HORIZONTE + RETRASO_NOTIFICACION)
    n_train = int((serie["fecha"] < corte).sum())
    if n_train < 156:  # al menos 3 años
        return None
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mod = SARIMAX(z[:n_train], exog=X[:n_train], order=(1, 0, 1), trend="c")
        res = mod.fit(disp=False, maxiter=200)
        fin = int(serie.index[serie["anio"] <= anio].max()) + 1
        fin = min(fin + HORIZONTE, len(serie))
        res_full = res.apply(z[:fin], exog=X[:fin], refit=False)
        filas = []
        for t in serie.index[(serie["anio"] == anio) & serie["y"].notna()]:
            origen = t - RETRASO_NOTIFICACION  # último dato de casos conocido
            if t + HORIZONTE >= fin or origen < n_train // 2:
                continue
            pr = res_full.get_prediction(start=origen + 1, end=t + HORIZONTE, dynamic=True)
            media = np.asarray(pr.predicted_mean)[-HORIZONTE:]
            filas.append({"provincia": serie.loc[t, "provincia"], "fecha": serie.loc[t, "fecha"],
                          "anio": anio, "pred": float(np.clip(np.expm1(media), 0, None).sum())})
    return pd.DataFrame(filas) if filas else None


def correr(anios=None) -> dict:
    panel = pd.read_csv(PANEL, dtype={"ubigeo": str}, parse_dates=["fecha"])
    prov = _por_provincia(panel)
    back = pd.read_csv(PRED_BACKTEST, dtype={"ubigeo": str}, parse_dates=["fecha"])
    anios = anios or sorted(back["anio"].unique())
    fourier = [c for c in prov.columns if c[:3] in ("sin", "cos")]
    hay_clima = prov["x_lluvia"].notna().any()
    hay_icen = prov["x_icen"].notna().any()
    especs = {"sarima": fourier}
    if hay_clima or hay_icen:
        especs["sarimax"] = fourier + (["x_lluvia"] if hay_clima else []) + \
            (["x_icen"] if hay_icen else [])

    resultados = []
    for nombre, cols in especs.items():
        for anio in anios:
            for p, serie in prov.groupby("provincia"):
                try:
                    r = _pronosticos(serie, cols, int(anio))
                except Exception as e:  # noqa: BLE001
                    print(f"  ⚠ {nombre} {p} {anio}: {e}")
                    r = None
                if r is not None:
                    resultados.append(r.assign(modelo=nombre))
            print(f"  {nombre} {anio} OK", flush=True)
    sar = pd.concat(resultados, ignore_index=True)
    sar = sar.pivot_table(index=["provincia", "fecha", "anio"], columns="modelo",
                          values="pred").reset_index()

    # Modelo principal agregado a provincia. Sumar MEDIANAS distritales subestima el total
    # (las distribuciones son asimétricas), así que también usamos la MEDIA aproximada con
    # la regla de Swanson (0.3·p10 + 0.4·p50 + 0.3·p90), que sí se puede sumar.
    back["media_swanson"] = 0.3 * back["q10"] + 0.4 * back["q50"] + 0.3 * back["q90"]
    ml = back.groupby(["provincia", "fecha"])[["y", "q50", "media_swanson",
                                               "bench_persistencia"]].sum(min_count=1)
    comp = sar.merge(ml.reset_index(), on=["provincia", "fecha"], how="inner").dropna(subset=["y"])
    comp.to_csv(PRED_SARIMA, index=False)

    def mae(c):
        return float(np.mean(np.abs(comp["y"] - comp[c])))

    rep = {"nivel": "provincia", "semanas_comparadas": int(len(comp)),
           "anios": [int(a) for a in sorted(comp["anio"].unique())],
           "mae": {"modelo_ml": mae("media_swanson"), "modelo_ml_suma_medianas": mae("q50"),
                   "persistencia": mae("bench_persistencia")}}
    for nombre in especs:
        if nombre in comp:
            rep["mae"][nombre] = mae(nombre)
            rep[f"mejora_vs_{nombre}"] = 1 - rep["mae"]["modelo_ml"] / rep["mae"][nombre]
            # misma comparación usando la suma de medianas (estimador más simple)
            rep[f"mejora_vs_{nombre}_con_mediana"] = 1 - rep["mae"]["modelo_ml_suma_medianas"] / rep["mae"][nombre]
    rep["especificacion"] = {
        "sarima": "ARIMA(1,0,1) + Fourier K=2 (estacionalidad anual) sobre log(1+casos)",
        "sarimax": "SARIMA + lluvia 4 semanas e ICEN, ambos rezagados (conocidos al pronosticar)",
    }
    REPORTE.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    return rep


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--anios", default=None, help="ej. 2017,2023 (por defecto: todos)")
    a = ap.parse_args()
    anios = [int(x) for x in a.anios.split(",")] if a.anios else None
    print(json.dumps(correr(anios), indent=2, ensure_ascii=False))

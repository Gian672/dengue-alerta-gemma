"""Métodos estadísticos adicionales sobre el backtest (2003-2025) y la validación 2026.

1. Binomial negativa (GLM): el modelo clásico de la epidemiología para conteos,
   reentrenado cada año (walk-forward), como segundo benchmark.
2. Combinación de pronósticos de Bates-Granger: pondera el modelo y la persistencia
   según su error reciente (solo errores ya observables: respeta el retraso).
3. Prueba de Diebold-Mariano (varianza HAC de Newey-West): ¿la mejora es
   estadísticamente significativa o suerte?
4. Bootstrap por bloques móviles: intervalo de confianza 95% de la mejora.
5. Brier skill score y diagrama de confiabilidad de la probabilidad de brote.
    python -m src.estadistica        (después de src.validacion_2026)
"""
import json

import numpy as np
import pandas as pd
from scipy import stats

from . import features
from .config import (DATA_RAW, HORIZONTE, PANEL, PRED_BACKTEST, REPORTS,
                     RETRASO_NOTIFICACION, UMBRAL_ALERTA)
from .validacion_2026 import PRED_2026, panel_2026

SALIDA = REPORTS / "estadistica.json"
REZAGO = HORIZONTE + RETRASO_NOTIFICACION


def _X(df):
    X = pd.DataFrame({
        "l_m4": np.log1p(df["media4"].fillna(0)),
        "l_anio_pasado": np.log1p(df["mismo_periodo_anio_pasado"].fillna(0)),
        "sem_sin": df["sem_sin"], "sem_cos": df["sem_cos"],
    }, index=df.index)
    X = X.replace([np.inf, -np.inf], np.nan)
    X = X.fillna(X.mean()).fillna(0)
    X.insert(0, "const", 1.0)
    return X


def binomial_negativa(df: pd.DataFrame, anios) -> pd.Series:
    import statsmodels.api as sm
    out = pd.Series(np.nan, index=df.index)
    for Y in anios:
        inicio = df.loc[df["anio"] == Y, "fecha"].min()
        tr = df[(df["fecha"] < inicio - pd.Timedelta(weeks=REZAGO)) & df["y"].notna()]
        te = df[df["anio"] == Y]
        m = sm.GLM(tr["y"], _X(tr), family=sm.families.NegativeBinomial(alpha=1.0)).fit(maxiter=50)
        # tope: nunca más del doble del máximo histórico del distrito (evita explosiones del exp)
        tope = te["ubigeo"].map(tr.groupby("ubigeo")["y"].max()).fillna(tr["y"].max()) + 10
        out.loc[te.index] = np.minimum(m.predict(_X(te)), tope)
    return out


def bates_granger(p: pd.DataFrame, halflife=8) -> pd.Series:
    """w = (1/MSE_modelo) / (1/MSE_modelo + 1/MSE_persistencia), con errores ya conocidos."""
    p = p.sort_values(["ubigeo", "fecha"]).copy()
    p["e_m"] = (p["y"] - p["q50"]) ** 2
    p["e_p"] = (p["y"] - p["bench_persistencia"]) ** 2
    g = p.groupby("ubigeo", group_keys=False)
    for c in ("e_m", "e_p"):   # error del pronóstico hecho hace REZAGO semanas (ya observable)
        p[c + "_ok"] = g[c].transform(lambda s: s.shift(REZAGO).ewm(halflife=halflife).mean())
    w = (1 / (p["e_m_ok"] + 1)) / (1 / (p["e_m_ok"] + 1) + 1 / (p["e_p_ok"] + 1))
    w = w.fillna(0.5)
    p["w_modelo"] = w
    p["comb"] = w * p["q50"] + (1 - w) * p["bench_persistencia"].fillna(p["q50"])
    return p


def diebold_mariano(e1, e2, h=HORIZONTE):
    """H0: igual precisión. d = |e1| - |e2| (semanal, región). Varianza HAC con h-1 rezagos."""
    d = np.asarray(e1) - np.asarray(e2)
    d = d[~np.isnan(d)]
    n, dbar = len(d), d.mean()
    gam = [np.mean((d[k:] - dbar) * (d[:n - k] - dbar)) for k in range(h)]
    var = (gam[0] + 2 * sum((1 - k / h) * gam[k] for k in range(1, h))) / n
    dm = dbar / np.sqrt(var)
    dm *= np.sqrt((n + 1 - 2 * h + h * (h - 1) / n) / n)   # corrección Harvey et al. (1997)
    return {"estadistico": float(dm), "p_valor": float(2 * stats.t.sf(abs(dm), df=n - 1)), "n_semanas": int(n)}


def bootstrap_mejora(err_m, err_p, bloque=8, B=2000, seed=0):
    rng = np.random.default_rng(seed)
    a, b = np.asarray(err_m), np.asarray(err_p)
    n = len(a); k = int(np.ceil(n / bloque)); res = []
    for _ in range(B):
        idx = np.concatenate([np.arange(s, s + bloque) for s in rng.integers(0, n - bloque + 1, k)])[:n]
        res.append(1 - a[idx].mean() / b[idx].mean())
    return [float(np.percentile(res, 2.5)), float(np.percentile(res, 97.5))]


def _bloque(p: pd.DataFrame, nombre: str) -> dict:
    ev = p[p["y"].notna()]
    reg = ev.groupby("fecha")[["y", "q50", "bench_persistencia", "nb", "comb"]].sum()
    mae = {c: float(np.mean(np.abs(ev["y"] - ev[c]))) for c in ("q50", "bench_persistencia", "nb", "comb")}
    abs_sem = {c: ev.assign(a=(ev["y"] - ev[c]).abs()).groupby("fecha")["a"].mean()
               for c in ("q50", "bench_persistencia", "comb")}
    brote = ev["brote_real"].dropna()
    pb = ev.loc[brote.index, "prob_brote"]
    clim = brote.mean()
    bins = pd.cut(pb, [0, .05, .1, .2, .35, .5, .7, 1.0], include_lowest=True)
    return {
        "periodo": nombre,
        "mae": {"modelo_ml": mae["q50"], "persistencia": mae["bench_persistencia"],
                "binomial_negativa": mae["nb"], "combinacion_bates_granger": mae["comb"]},
        "mejora_ml_vs_persistencia": 1 - mae["q50"] / mae["bench_persistencia"],
        "mejora_ml_vs_binomial_negativa": 1 - mae["q50"] / mae["nb"],
        "mejora_combinacion_vs_persistencia": 1 - mae["comb"] / mae["bench_persistencia"],
        "ic95_bootstrap_mejora_ml": bootstrap_mejora(abs_sem["q50"], abs_sem["bench_persistencia"]),
        "ic95_bootstrap_mejora_combinacion": bootstrap_mejora(abs_sem["comb"], abs_sem["bench_persistencia"]),
        "diebold_mariano_ml_vs_persistencia": diebold_mariano(abs_sem["q50"], abs_sem["bench_persistencia"]),
        "diebold_mariano_combinacion_vs_persistencia": diebold_mariano(abs_sem["comb"], abs_sem["bench_persistencia"]),
        "peso_medio_del_modelo": float(ev["w_modelo"].mean()),
        "brier": float(np.mean((pb - brote) ** 2)),
        "brier_skill_score": float(1 - np.mean((pb - brote) ** 2) / np.mean((clim - brote) ** 2)),
        "confiabilidad": (pd.DataFrame({"p": pb, "o": brote, "bin": bins}).groupby("bin", observed=True)
                          .agg(prob_media=("p", "mean"), frecuencia_real=("o", "mean"), n=("o", "size"))
                          .round(3).reset_index().astype({"bin": str}).to_dict("records")),
    }


def main():
    panel = pd.read_csv(PANEL, dtype={"ubigeo": str}, parse_dates=["fecha"])
    p26, _ = panel_2026(panel)
    df = features.construir(pd.concat([panel, p26], ignore_index=True))
    back = pd.read_csv(PRED_BACKTEST, dtype={"ubigeo": str}, parse_dates=["fecha"])
    p2026 = pd.read_csv(PRED_2026, dtype={"ubigeo": str}, parse_dates=["fecha"])
    pred = pd.concat([back[p2026.columns.intersection(back.columns)], p2026], ignore_index=True)

    anios = sorted(pred["anio"].unique())
    df["nb"] = binomial_negativa(df, anios)
    pred = pred.merge(df[["ubigeo", "fecha", "nb"]], on=["ubigeo", "fecha"], how="left")
    pred = bates_granger(pred)

    rep = {"metodos": __doc__.strip().split("\n\n")[1],
           "backtest_2003_2025": _bloque(pred[pred["anio"] <= 2025], "2003-2025 (backtest walk-forward)"),
           "validacion_2026": _bloque(pred[pred["anio"] == 2026], "2026 (datos reales CDC, fuera de muestra)")}
    hoy = pred[pred["fecha"] == pred["fecha"].max()]
    rep["pronostico_hoy_combinado"] = {"fecha_origen": str(hoy["fecha"].iloc[0].date()),
                                       "casos_region_modelo": round(float(hoy["q50"].sum())),
                                       "casos_region_combinacion": round(float(hoy["comb"].sum())),
                                       "casos_region_binomial_negativa": round(float(hoy["nb"].sum()))}
    SALIDA.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    pred.to_csv(DATA_RAW.parent / "processed" / "predicciones_combinadas.csv", index=False)
    print(json.dumps({k: v for k, v in rep.items() if k != "metodos"}, indent=1, ensure_ascii=False)[:6000])


if __name__ == "__main__":
    main()

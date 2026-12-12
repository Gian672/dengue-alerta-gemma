"""Pronóstico operativo con los casos más recientes (CDC 2026).

El pipeline principal pronostica desde la última semana del archivo abierto 2000-2025.
Este paso agrega los casos 2026 por distrito y semana (sala situacional del CDC,
data/raw/casos_2026_piura_sala_diaria.csv), REENTRENA el modelo con todo lo que ya
se conoce y deja el pronóstico de hoy en data/processed/pronostico_actual.csv, que es
lo que usan Gemma, el boletín, el optimizador, el Monte Carlo y el dashboard.

Clima 2026: si existe data/raw/clima_nasa_power_2026.csv (NASA POWER desde el
28/12/2025, se baja con `python -m src.descargar_datos --clima-2026`), el modelo usa las mismas
23 variables que el backtest. Si no existe, se entrena sin las 5 variables de clima.

A diferencia de src/validacion_2026.py (modelo congelado en 2025, para medir qué tan
bien habría funcionado), aquí el modelo sí aprende de 2026.

    python -m src.actualizar      # después de src.pipeline
"""
import json

import numpy as np
import pandas as pd

from . import calibracion, features, modelo
from .config import (DATA_RAW, HORIZONTE, PANEL, PANEL_OPERATIVO, PRED_BACKTEST, PRON_ACTUAL,
                     REPORTS, RETRASO_NOTIFICACION, UMBRAL_ALERTA)
from .procesar import semana_de
from .validacion_2026 import CLIMA, CSV_2026, SE1_2026, panel_2026

SALIDA = REPORTS / "pronostico_operativo.json"
CLIMA_2026 = DATA_RAW / "clima_nasa_power_2026.csv"


def _agregar_clima_2026(total: pd.DataFrame) -> tuple[pd.DataFrame, str | None]:
    """Clima diario NASA 2026 -> semanas epidemiológicas, igual que procesar.py.
    También completa la SE53-2025, que en el archivo 2000-2025 solo tiene 4 días."""
    if not CLIMA_2026.exists():
        return total, None
    cl = pd.read_csv(CLIMA_2026, dtype={"ubigeo": str}, parse_dates=["fecha"])
    cl["ubigeo"] = cl["ubigeo"].str.zfill(6)
    cl = cl.dropna(subset=["precip_mm", "temp_c", "hum_rel"]).reset_index(drop=True)
    cl[["anio", "semana"]] = semana_de(cl["fecha"])
    sem = cl.groupby(["ubigeo", "anio", "semana"]).agg(
        precip_mm=("precip_mm", "sum"), temp_c=("temp_c", "mean"),
        hum_rel=("hum_rel", "mean"), dias=("fecha", "nunique")).reset_index()
    # Semana con menos de 7 días publicados (la más reciente): lluvia escalada a 7 días
    sem["precip_mm"] = sem["precip_mm"] * 7 / sem["dias"]
    t = total.merge(sem, on=["ubigeo", "anio", "semana"], how="left", suffixes=("", "_26"))
    for c in ("precip_mm", "temp_c", "hum_rel"):
        t[c] = t[f"{c}_26"].combine_first(t[c])
    return t.drop(columns=[c for c in t.columns if c.endswith("_26")] + ["dias"]), \
        str(cl["fecha"].max().date())


def main():
    if not CSV_2026.exists():
        print(f"No hay {CSV_2026.name}: el pronóstico actual sigue siendo el del panel 2000-2025.")
        return None
    panel = pd.read_csv(PANEL, dtype={"ubigeo": str}, parse_dates=["fecha"])
    p26, n_sem = panel_2026(panel)
    total = pd.concat([panel, p26], ignore_index=True)
    total, clima_hasta = _agregar_clima_2026(total)
    total.to_csv(PANEL_OPERATIVO, index=False)   # historia que consultan las herramientas de Gemma
    df = features.construir(total)

    # La última semana publicada viene cortada a mitad de semana: un objetivo (casos de
    # t+1 a t+4) solo se usa si esas 4 semanas ya están completas. La semana parcial no
    # entra como predictor porque features.py usa los casos hasta t - RETRASO_NOTIFICACION.
    ultima_completa = SE1_2026 + pd.Timedelta(weeks=n_sem - 2)
    df.loc[df["fecha"] + pd.Timedelta(weeks=HORIZONTE) > ultima_completa, "y"] = np.nan

    # Con clima 2026 completo hasta la semana de hoy: las 23 variables del backtest.
    # Si falta clima en la semana que se pronostica: casos + El Niño + calendario.
    hoy = df[df["fecha"] == df["fecha"].max()]
    con_clima = clima_hasta is not None and bool(hoy[CLIMA].notna().all().all())
    feats_originales = modelo.FEATURES
    modelo.FEATURES = (list(features.FEATURES) if con_clima
                       else [f for f in features.FEATURES if f not in CLIMA])
    try:
        pron = modelo.pronostico_actual(df)   # reentrena con todos los objetivos ya conocidos
    finally:
        modelo.FEATURES = feats_originales
    ultimo_origen = df.loc[df["y"].notna(), "fecha"].max()

    # Rangos 80% y 50%: misma calibración conformal que el pipeline (ajustes del backtest).
    back = pd.read_csv(PRED_BACKTEST, dtype={"ubigeo": str}, parse_dates=["fecha"])
    pron, _ = calibracion.calibrar_actual(pron, calibracion.calibrar_backtest(back))
    pron = (pron.drop(columns=[c for c in pron.columns if c.startswith("_")])
            .sort_values("prob_brote", ascending=False))
    pron.to_csv(PRON_ACTUAL, index=False)

    fecha = pron["fecha"].max()
    rep = {
        "fuente_casos": "CDC-MINSA 2000-2025 (datos abiertos) + 2026 (sala situacional diaria, "
                        f"SE1-SE{n_sem}; la SE{n_sem} está incompleta)",
        "desde_semana": f"SE{n_sem}-2026 ({fecha.date()})",
        "semanas_pronosticadas": f"{(fecha + pd.Timedelta(weeks=1)).date()} a "
                                 f"{(fecha + pd.Timedelta(weeks=HORIZONTE, days=6)).date()}",
        "casos_usados_hasta_semana_que_inicia": str((fecha - pd.Timedelta(weeks=RETRASO_NOTIFICACION)).date()),
        "entrenado_con_objetivos_hasta": str(ultimo_origen.date()),
        "variables": (f"las {len(features.FEATURES)} del backtest: casos + clima NASA (hasta "
                      f"{clima_hasta}) + El Niño + calendario" if con_clima else
                      "casos + El Niño + calendario (sin clima NASA 2026)"),
        "calibracion": ("ajustes conformales del backtest" if con_clima else
                        "ajustes conformales del backtest con clima (aproximación)"),
        "suma_medianas_distritales": round(float(pron["q50"].sum())),
        "nota_suma": "suma de medianas por distrito; no es un intervalo regional",
        "distritos_en_alerta": int((pron["prob_brote"] >= UMBRAL_ALERTA).sum()),
        "top": pron.head(10)[["distrito", "provincia", "prob_brote", "q50", "q10", "q90"]]
        .round(2).to_dict("records"),
    }
    SALIDA.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(rep, indent=2, ensure_ascii=False))
    return rep


if __name__ == "__main__":
    main()

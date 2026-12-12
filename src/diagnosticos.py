"""Diagnósticos del backtest de Piura. Con --ensamble se reentrenan todos los años."""
import argparse
import json

import pandas as pd
from sklearn.inspection import permutation_importance

from . import features, modelo
from .config import PANEL, PRED_BACKTEST, REPORTS, UMBRAL_ALERTA

GRUPOS = {
    "Casos recientes (contagio)": ["lag1", "lag2", "lag4", "media4", "media8",
                                  "media12", "tendencia", "incidencia4"],
    "Temperatura y humedad": ["temp4", "hum4"],
    "Época del año (Fourier)": ["sem_sin", "sem_cos"],
    "El Niño (ICEN, ONI, E, C)": ["icen", "icen_lag2m", "oni", "e_index", "e_index_lag2m", "c_index"],
    "Lluvia": ["lluvia4", "lluvia8", "lluvia_anomalia"],
    "Mismo periodo del año pasado": ["mismo_periodo_anio_pasado"],
    "Tamaño del distrito": ["log_poblacion"],
}


def guardar(nombre, datos):
    texto = json.dumps(datos, indent=2, ensure_ascii=False)
    (REPORTS / nombre).write_text(texto, encoding="utf-8")
    print(texto)


def importancia(df, anio=2023):
    train, test = next((tr, te) for a, tr, te in modelo.particiones(df) if a == anio)
    _, clf, umbral = modelo.entrenar(train)
    real = test["y"] > test["ubigeo"].map(umbral).fillna(modelo.MIN_CASOS_BROTE)
    resultado = permutation_importance(clf, test[features.FEATURES], real, scoring="roc_auc",
                                        n_repeats=5, random_state=0)
    caidas = pd.Series(resultado.importances_mean, index=features.FEATURES).clip(lower=0)
    grupos = {g: round(100 * caidas[cols].sum() / caidas.sum(), 1) for g, cols in GRUPOS.items()}
    guardar("importancia_variables.json", {
        "anio_evaluado": anio,
        "metrica": "Caída media positiva del AUC por variable (5 permutaciones, semilla 0)",
        "por_grupo_pct": grupos,
        "top_variables": caidas.nlargest(10).round(4).to_dict(),
    })


def replay(back):
    d = back[back["fecha"] == "2023-03-05"]
    if d.empty:
        raise ValueError("El backtest no contiene el 05/03/2023")
    top = d.nlargest(10, "y")
    real = d["brote_real"] == 1
    guardar("replay_2023.json", {
        "fecha": "2023-03-05",
        "sumas": {k: round(d[k].sum()) for k in ("q10", "q50", "q90", "q90_modelo", "y")},
        "chulucanas": {k: round(d.loc[d.distrito == "CHULUCANAS", k].item())
                       for k in ("q10", "q50", "q90")},
        "fuera_top10": top.loc[~top.y.between(top.q10, top.q90),
                               ["distrito", "y", "q10", "q90"]].round(2).to_dict("records"),
        "brotes": int(real.sum()),
        "alertados": int((real & (d["prob_brote"] >= UMBRAL_ALERTA)).sum()),
        "top10_dentro": int(top.y.between(top.q10, top.q90).sum()),
        "top10_dentro_original": int(top.y.between(top.q10_modelo, top.q90_modelo).sum()),
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ensamble", action="store_true")
    args = parser.parse_args()
    back = pd.read_csv(PRED_BACKTEST)
    replay(back)
    region = back[back.anio == 2017].groupby("fecha")[["y", "q50"]].sum()
    fecha = region.y.idxmax()
    guardar("pico_2017.json", {"fecha_origen": fecha, "casos": round(region.at[fecha, "y"]),
                               "mediana": round(region.at[fecha, "q50"])})
    df = features.construir(pd.read_csv(PANEL, dtype={"ubigeo": str}))
    importancia(df)
    if args.ensamble:
        p = modelo.backtest(df, guardar=False, componentes=True)
        guardar("ensamble.json", {k: float((p.y - p[k]).abs().mean())
                                  for k in ["q50", "q50_nivel", "q50_crecimiento"]})

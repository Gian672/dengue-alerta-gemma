"""Validación fuera de muestra en 2026 con datos REALES del CDC (sala situacional diaria).

El modelo se entrena solo con datos hasta 2025 (como si lo hubiéramos instalado el
1 de enero de 2026) y se compara semana a semana con los casos que el CDC publicó
para 2026. Al final pronostica las 4 semanas siguientes al último dato con el modelo congelado.

Fuente 2026: CDC-MINSA, Sala situacional diaria de dengue, "Matrices semanales",
departamento PIURA (casos confirmados + probables por distrito y semana epidemiológica).
    python -m src.validacion_2026
"""
import json
import unicodedata

import numpy as np
import pandas as pd

from . import features, modelo
from .config import (DATA_RAW, DOCS, HORIZONTE, PANEL, REPORTS, RETRASO_NOTIFICACION,
                     UMBRAL_ALERTA)

CSV_2026 = DATA_RAW / "casos_2026_piura_sala_diaria.csv"
SE1_2026 = pd.Timestamp("2026-01-04")          # SE 1-2026: 4 al 10 de enero
CLIMA = ["lluvia4", "lluvia8", "lluvia_anomalia", "temp4", "hum4"]  # Se excluye el clima en la validación congelada
SALIDA = REPORTS / "validacion_2026.json"
PRED_2026 = DATA_RAW.parent / "processed" / "predicciones_2026.csv"


def _norm(x: str) -> str:
    return unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().upper().strip()


def panel_2026(panel: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    ancho = pd.read_csv(CSV_2026)
    semanas = [c for c in ancho.columns if c != "distrito"]
    if "distrito" not in ancho or not semanas or semanas != [str(i) for i in range(1, len(semanas) + 1)]:
        raise ValueError("El CSV 2026 debe contener distrito y semanas consecutivas de 1 a N.")
    largo = ancho.melt(id_vars="distrito", var_name="semana", value_name="casos")
    largo["semana"] = largo["semana"].astype(int)
    largo["key"] = largo["distrito"].map(_norm)
    base = (panel.sort_values("fecha").groupby("ubigeo").tail(1)
            [["ubigeo", "distrito", "provincia", "departamento", "lat", "lon", "poblacion"]])
    base["key"] = base["distrito"].map(_norm)
    # Nombres repetidos (p. ej. SALITRAL en Morropón y en Sullana): se distinguen por provincia
    dup = base["key"].duplicated(keep=False)
    base.loc[dup, "key"] = base.loc[dup, "key"] + " (" + base.loc[dup, "provincia"].map(_norm) + ")"
    filas = base.merge(pd.DataFrame({"semana": range(1, len(semanas) + 1)}), how="cross")
    filas = filas.merge(largo[["key", "semana", "casos"]], on=["key", "semana"], how="left")
    filas["casos"] = filas["casos"].fillna(0)   # distritos sin notificación en la matriz = 0
    filas["anio"] = 2026
    filas["fecha"] = SE1_2026 + pd.to_timedelta((filas["semana"] - 1) * 7, unit="D")
    for c in ("precip_mm", "temp_c", "hum_rel"):
        filas[c] = np.nan
    # Índices de El Niño publicados (mensuales); el rezago de publicación lo aplica features.py
    mes = filas["fecha"].dt.to_period("M")
    for nombre, cols in (("oni", ["oni"]), ("icen", ["icen"]), ("indices_ec", ["e_index", "c_index"])):
        idx = pd.read_csv(DATA_RAW / f"{nombre}.csv")
        idx["p"] = pd.PeriodIndex.from_fields(year=idx["anio"], month=idx["mes"], freq="M")
        idx = idx.set_index("p")[cols].sort_index()
        rango = pd.period_range(idx.index.min(), mes.max(), freq="M")
        idx = idx.reindex(rango).ffill()
        for c in cols:
            filas[c] = mes.map(idx[c]).astype(float).to_numpy()
    return filas.drop(columns="key")[panel.columns], len(semanas)


def main():
    panel = pd.read_csv(PANEL, dtype={"ubigeo": str}, parse_dates=["fecha"])
    p26, n_sem = panel_2026(panel)
    total = pd.concat([panel, p26], ignore_index=True)
    df = features.construir(total)

    # La última semana publicada está incompleta (corte a mitad de semana): el objetivo
    # solo se evalúa donde las 4 semanas siguientes ya están completas.
    ultima_completa = SE1_2026 + pd.Timedelta(weeks=n_sem - 2)
    df.loc[df["fecha"] + pd.Timedelta(weeks=HORIZONTE) > ultima_completa, "y"] = np.nan

    feats = [f for f in features.FEATURES if f not in CLIMA]
    modelo.FEATURES = feats      # Validación congelada sin clima de 2026
    corte = SE1_2026 - pd.Timedelta(weeks=HORIZONTE + RETRASO_NOTIFICACION)
    train = df[(df["fecha"] < corte) & df["y"].notna()]
    modelos, clf, umbral = modelo.entrenar(train)

    test = df[df["anio"] == 2026]
    pred = modelo.predecir(modelos, clf, umbral, test)
    pred.to_csv(PRED_2026, index=False)
    ev = pred[pred["y"].notna()]

    alerta = ev["prob_brote"] >= UMBRAL_ALERTA
    brote = ev["brote_real"] == 1
    mae = float(np.mean(np.abs(ev["y"] - ev["q50"])))
    mae_p = float(np.mean(np.abs(ev["y"] - ev["bench_persistencia"])))
    reg = ev.groupby("fecha")[["y", "q10", "q50", "q90", "bench_persistencia"]].sum()
    por_d = ev.assign(a=alerta.astype(int)).groupby("ubigeo").agg(
        distrito=("distrito", "first"), b=("brote_real", "max"), a=("a", "max"))
    rep = {
        "fuente": "CDC-MINSA, Sala situacional diaria de dengue (Matrices semanales, PIURA), corte 11-12-2026",
        "casos_2026_piura": int(p26["casos"].sum()),
        "semanas_publicadas": n_sem,
        "entrenado_hasta": str(corte.date()),
        "variables": "casos + El Niño + calendario (sin clima de 2026 en esta validación)",
        "semanas_distrito_evaluadas": int(len(ev)),
        "mae_modelo": mae, "mae_persistencia": mae_p, "mejora_vs_persistencia": 1 - mae / mae_p,
        "cobertura_80": float(((ev["y"] >= ev["q10"]) & (ev["y"] <= ev["q90"])).mean()),
        "auc_brote": float(__import__("sklearn.metrics", fromlist=["x"]).roc_auc_score(brote, ev["prob_brote"]))
        if brote.nunique() > 1 else None,
        "precision_alerta": float((alerta & brote).sum() / max(alerta.sum(), 1)),
        "recall_alerta": float((alerta & brote).sum() / max(brote.sum(), 1)),
        "distritos_con_brote": int((por_d["b"] == 1).sum()),
        "distritos_con_brote_alertados": int(((por_d["b"] == 1) & (por_d["a"] == 1)).sum()),
        "distritos_alertados_sin_brote": int(((por_d["b"] != 1) & (por_d["a"] == 1)).sum()),
        "anticipacion": modelo._anticipacion(pred.assign(anio=2026), 2026),
        "region": {
            "mae_modelo": float(np.mean(np.abs(reg["y"] - reg["q50"]))),
            "mae_persistencia": float(np.mean(np.abs(reg["y"] - reg["bench_persistencia"]))),
            "cobertura_80": float(((reg["y"] >= reg["q10"]) & (reg["y"] <= reg["q90"])).mean()),
        },
    }
    # Pronóstico de HOY: desde la última semana publicada, próximas 4 semanas
    hoy = pred[pred["fecha"] == pred["fecha"].max()]
    rep["pronostico_hoy"] = {
        "desde_semana": f"SE{n_sem}-2026 ({hoy['fecha'].iloc[0].date()})",
        "casos_region_q50": round(float(hoy["q50"].sum())),
        "casos_region_q10_q90": [round(float(hoy["q10"].sum())), round(float(hoy["q90"].sum()))],
        "distritos_en_alerta": int((hoy["prob_brote"] >= UMBRAL_ALERTA).sum()),
        "top": hoy.sort_values("prob_brote", ascending=False).head(8)[
            ["distrito", "prob_brote", "q50", "q90"]].round(2).to_dict("records"),
    }
    SALIDA.write_text(json.dumps(rep, indent=2, ensure_ascii=False), encoding="utf-8")

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.fill_between(reg.index, reg["q10"], reg["q90"], alpha=0.25, label="Rango 80% del modelo")
    ax.plot(reg.index, reg["y"], "k", lw=1.8, label="Casos reales (CDC 2026)")
    ax.plot(reg.index, reg["q50"], lw=1.4, label="Pronóstico (mediana)")
    ax.plot(reg.index, reg["bench_persistencia"], ls="--", lw=1, label="Persistencia")
    ax.set_title("Piura 2026: pronóstico a 4 semanas (entrenado solo hasta 2025) vs. realidad")
    ax.set_ylabel("Casos en las 4 semanas siguientes")
    ax.legend(fontsize=8, loc="upper left"); ax.grid(alpha=.3); fig.tight_layout()
    fig.savefig(DOCS / "validacion_2026.png", dpi=130); plt.close(fig)
    print(json.dumps(rep, indent=2, ensure_ascii=False, default=str))
    return rep


if __name__ == "__main__":
    main()

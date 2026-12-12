"""Modelo de pronóstico probabilístico + backtest walk-forward.

- Regresión por cuantiles (10%, 50%, 90%) -> intervalo de casos esperados.
- Clasificador -> probabilidad de brote en las próximas H semanas.
- Backtest walk-forward con "purga": para evaluar el año Y se entrena solo con
  datos que se conocían antes de que empiece Y.
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.ensemble import (HistGradientBoostingClassifier,  # noqa: E402
                              HistGradientBoostingRegressor)
from sklearn.metrics import brier_score_loss, roc_auc_score  # noqa: E402

from .config import (ANIOS_MIN_ENTRENAMIENTO, DOCS, HORIZONTE, METRICAS,  # noqa: E402
                     MIN_CASOS_BROTE, PERCENTIL_BROTE, PRED_BACKTEST,
                     ENSAMBLE, PRON_ACTUAL, QUANTILES, RETRASO_NOTIFICACION,
                     UMBRAL_ALERTA)
from .features import FEATURES  # noqa: E402


def _reg(q):
    return HistGradientBoostingRegressor(loss="quantile", quantile=q, max_iter=300,
                                         learning_rate=0.05, max_leaf_nodes=31,
                                         min_samples_leaf=40, random_state=0)


def umbrales_brote(train: pd.DataFrame) -> pd.Series:
    """Umbral de brote por distrito, calculado SOLO con datos de entrenamiento."""
    u = train.groupby("ubigeo")["y"].quantile(PERCENTIL_BROTE)
    return u.clip(lower=MIN_CASOS_BROTE)


def _base(df):
    """Casos de las últimas H semanas observadas (punto de partida del crecimiento)."""
    return df["bench_persistencia"].fillna(0).clip(lower=0).to_numpy()


def entrenar(train: pd.DataFrame, variables=None):
    X = train[FEATURES if variables is None else variables]
    objetivos = {"nivel": train["y"],
                 "crecimiento": np.log1p(train["y"]) - np.log1p(_base(train))}
    modelos = {(tipo, q): _reg(q).fit(X, objetivos[tipo]) for tipo in ENSAMBLE for q in QUANTILES}
    umbral = umbrales_brote(train)
    brote = (train["y"] > train["ubigeo"].map(umbral).fillna(MIN_CASOS_BROTE)).astype(int)
    clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05,
                                         min_samples_leaf=40, random_state=0).fit(X, brote)
    return modelos, clf, umbral


def predecir(modelos, clf, umbral, df: pd.DataFrame, *, componentes=False) -> pd.DataFrame:
    out = df[["ubigeo", "distrito", "provincia", "lat", "lon", "anio", "semana",
              "fecha", "y", "bench_persistencia", "bench_estacional"]].copy()
    X = df[list(clf.feature_names_in_)]
    preds = []
    for tipo in ENSAMBLE:
        qs = np.column_stack([modelos[(tipo, q)].predict(X) for q in QUANTILES])
        if tipo == "crecimiento":  # los cuantiles se conservan bajo transformaciones monótonas
            qs = np.expm1(qs + np.log1p(_base(df))[:, None])
        preds.append(np.sort(np.clip(qs, 0, None), axis=1))
        if componentes:
            out[f"q50_{tipo}"] = preds[-1][:, QUANTILES.index(0.5)]
    qs = np.mean(preds, axis=0)  # cuantiles ordenados y no negativos
    for i, q in enumerate(QUANTILES):
        out[f"q{int(q * 100)}"] = qs[:, i]
    out["prob_brote"] = clf.predict_proba(X)[:, 1]
    out["umbral_brote"] = df["ubigeo"].map(umbral).fillna(MIN_CASOS_BROTE).to_numpy()
    out["brote_real"] = (out["y"] > out["umbral_brote"]).astype(float)
    out.loc[out["y"].isna(), "brote_real"] = np.nan
    return out


def particiones(df: pd.DataFrame):
    """Walk-forward: reentrena cada año con todo lo conocido hasta ese momento."""
    anios = sorted(df["anio"].unique())
    for Y in anios[ANIOS_MIN_ENTRENAMIENTO:]:
        inicio = df.loc[df["anio"] == Y, "fecha"].min()
        # Purga: la etiqueta de la semana t usa casos hasta t+H; quitamos las
        # filas cuyo objetivo "mira" dentro del año de prueba.
        corte = inicio - pd.Timedelta(weeks=HORIZONTE + RETRASO_NOTIFICACION)
        train = df[(df["fecha"] < corte) & df["y"].notna()]
        test = df[(df["anio"] == Y) & df["y"].notna()]
        if test.empty or train.empty:
            continue
        yield Y, train, test


def backtest(df: pd.DataFrame, *, variables=None, guardar=True, componentes=False) -> pd.DataFrame:
    preds = []
    for Y, train, test in particiones(df):
        modelos, clf, umbral = entrenar(train, variables)
        preds.append(predecir(modelos, clf, umbral, test, componentes=componentes))
        print(f"  backtest {Y}: entrenado con {len(train):,} filas, probado en {len(test):,}")
    pred = pd.concat(preds, ignore_index=True)
    if guardar:
        pred.to_csv(PRED_BACKTEST, index=False)
    return pred


def _pinball(y, q_pred, q):
    d = y - q_pred
    return np.mean(np.maximum(q * d, (q - 1) * d))


def _anticipacion(pred: pd.DataFrame, anio: int, casos=None) -> dict:
    """Anticipación del primer brote por distrito, con emisiones del año evaluado.

    S es la primera fila con brote_real=1: la suma observada de S+1 a S+H
    supera el umbral distrital. El inicio B es la primera semana con casos
    dentro de esa ventana. Con solo etiquetas agregadas se aproxima B por
    S+1 (inicio de la ventana). Los informes usan los conteos semanales.
    t+1 <= B <= t+H equivale a B-H <= t <= B-1, ambos inclusive
    (S-H+1 a S si B=S+1). Se toma el primer aviso válido y se mide B-t,
    entre 1 y H semanas. La mediana excluye distritos sin aviso válido.
    """
    p = pred[pred["anio"] == anio].sort_values("fecha")
    semana = pd.Timedelta(weeks=1)
    horizonte = HORIZONTE * semana
    if casos is None and "casos" in pred:
        casos = pred
    if casos is not None:
        positivos = casos.loc[casos["casos"] > 0, ["ubigeo", "fecha"]]
    adelantos, perdidos = [], 0
    for ubigeo, d in p.groupby("ubigeo"):
        reales = d.loc[d["brote_real"] == 1, "fecha"]
        if reales.empty:
            continue
        s = reales.min()
        inicio = s + semana
        if casos is not None:
            fechas = positivos.loc[positivos["ubigeo"] == ubigeo, "fecha"]
            inicio = fechas[fechas.between(inicio, s + horizonte)].min()
            if pd.isna(inicio):
                raise ValueError(f"Sin casos observados para el brote de {ubigeo} en {s}")
        ventana = d["fecha"].between(inicio - horizonte, inicio - semana)
        alertas = d.loc[(d["prob_brote"] >= UMBRAL_ALERTA) & ventana, "fecha"]
        if alertas.empty:
            perdidos += 1
        else:
            adelantos.append((inicio - alertas.min()) / semana)
    return {
        "anio": int(anio),
        "maximo_posible": HORIZONTE,
        "distritos_con_brote": len(adelantos) + perdidos,
        "alertados_a_tiempo": len(adelantos),
        "semanas_anticipacion_mediana": float(np.median(adelantos)) if adelantos else None,
    }


def metricas(pred: pd.DataFrame, salida=METRICAS, *, casos=None) -> dict:
    p = pred.dropna(subset=["y"])
    y = p["y"].to_numpy()
    mae = lambda col: float(np.nanmean(np.abs(y - p[col].to_numpy())))  # noqa: E731
    m = {
        "mae_modelo_q50": mae("q50"),
        "mae_bench_persistencia": mae("bench_persistencia"),
        "mae_bench_estacional": mae("bench_estacional"),
    }
    m["skill_vs_persistencia"] = 1 - m["mae_modelo_q50"] / m["mae_bench_persistencia"]
    m["skill_vs_estacional"] = 1 - m["mae_modelo_q50"] / m["mae_bench_estacional"]
    m["cobertura_intervalo_80"] = float(np.mean((y >= p["q10"]) & (y <= p["q90"])))
    m["pinball_promedio"] = float(np.mean([_pinball(y, p[f"q{int(q * 100)}"].to_numpy(), q)
                                           for q in QUANTILES]))
    b = p.dropna(subset=["brote_real"])
    if b["brote_real"].nunique() == 2:
        alerta = b["prob_brote"] >= UMBRAL_ALERTA
        real = b["brote_real"] == 1
        m["auc_brote"] = float(roc_auc_score(b["brote_real"], b["prob_brote"]))
        m["brier_brote"] = float(brier_score_loss(b["brote_real"], b["prob_brote"]))
        m["precision_alerta"] = float((alerta & real).sum() / max(alerta.sum(), 1))
        m["recall_alerta"] = float((alerta & real).sum() / max(real.sum(), 1))
        m["falsas_alarmas_por_cada_100_alertas"] = 100 * (1 - m["precision_alerta"])
    # Año con más casos del periodo de prueba = el "examen" más duro
    peor = int(p.groupby("anio")["y"].sum().idxmax())
    m["anio_mayor_brote"] = peor
    m["anticipacion"] = _anticipacion(pred, peor, casos)
    m["por_anio"] = {
        int(a): {"mae_modelo": float(np.mean(np.abs(g["y"] - g["q50"]))),
                 "mae_persistencia": float(np.nanmean(np.abs(g["y"] - g["bench_persistencia"])))}
        for a, g in p.groupby("anio")}
    salida.write_text(json.dumps(m, indent=2, ensure_ascii=False), encoding="utf-8")
    return m


def grafico_backtest(pred: pd.DataFrame):
    agg = pred.dropna(subset=["y"]).groupby("fecha")[
        ["y", "q10", "q50", "q90", "bench_persistencia"]].sum()
    fig, ax = plt.subplots(figsize=(12, 4.5))
    ax.fill_between(agg.index, agg["q10"], agg["q90"], alpha=0.25, label="Intervalo 10–90% (aprox.)")
    ax.plot(agg.index, agg["y"], color="black", lw=1.4, label="Casos reales (próx. 4 semanas)")
    ax.plot(agg.index, agg["q50"], lw=1.4, label="Pronóstico (mediana)")
    ax.plot(agg.index, agg["bench_persistencia"], lw=1, ls="--", alpha=0.7,
            label="Benchmark: persistencia")
    ax.set_title("Backtest walk-forward: pronóstico fuera de muestra vs. realidad (suma de distritos)")
    ax.set_ylabel("Casos")
    ax.legend(loc="upper left", fontsize=9)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(DOCS / "backtest.png", dpi=130)
    plt.close(fig)


def pronostico_actual(df: pd.DataFrame, guardar: bool = True) -> pd.DataFrame:
    """Entrena con TODA la historia y pronostica desde la última semana disponible."""
    ultima = df["fecha"].max()
    # Mismo corte que el backtest: el objetivo de una fila solo se conoce
    # HORIZONTE + RETRASO_NOTIFICACION semanas después.
    corte = ultima - pd.Timedelta(weeks=HORIZONTE + RETRASO_NOTIFICACION)
    train = df[df["y"].notna() & (df["fecha"] <= corte)]
    modelos, clf, umbral = entrenar(train)
    actual = df[df["fecha"] == ultima]
    pron = predecir(modelos, clf, umbral, actual).drop(columns=["y", "brote_real"])
    pron["semanas_pronosticadas"] = HORIZONTE
    pron = pron.sort_values("prob_brote", ascending=False)
    if guardar:
        pron.to_csv(PRON_ACTUAL, index=False)
    return pron

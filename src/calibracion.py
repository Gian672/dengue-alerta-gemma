"""Calibración conformal de los intervalos del pronóstico (y rango central del 50%).

Por qué existe este paso
------------------------
El modelo de cuantiles entrega p10, p50 y p90 de los casos de las próximas 4 semanas.
En el backtest, el intervalo p10–p90 "cubría" el 89% de los casos reales, pero ese número
está inflado por las miles de semanas con 0 casos (ahí acertar es trivial). En las semanas
que importan (10 o más casos) cubría solo ~61%: el rango se quedaba corto en los brotes.

Qué hace
--------
1. Calibración conformal de cuantiles (CQR; Romano, Patterson y Candès, 2019) por niveles
   ("Mondrian"): para cada año t, mide en los años ANTERIORES cuánto se salieron los casos
   reales del intervalo (en escala log(1+casos)) y ensancha o angosta el intervalo de t lo
   justo para que cubra el 80%. Solo usa el pasado (con 5 semanas de purga), igual que el
   backtest, así que no hace trampa. Se calibra por separado según el tamaño de la mediana
   (0, 1-4, 5-19, 20-99, 100+ casos), porque el error relativo cambia con el nivel.
2. Rango central del 50% (p25–p75): se deriva de p10/p50/p90 en escala log y se calibra
   igual, al 50%. Es más angosto y útil para comunicar "lo más probable".
3. Evalúa con el interval score (Gneiting y Raftery, 2007), que suma el ancho del rango y
   castiga cada caso que queda fuera; lo compara con dos intervalos ingenuos.

Salidas
-------
- data/processed/predicciones_backtest.csv y pronostico_actual.csv: q10/q90 pasan a ser los
  calibrados (los originales quedan en q10_modelo/q90_modelo) y se agregan q25/q75.
  Así el dashboard, el agente Gemma y el Monte Carlo usan el rango calibrado.
- reports/calibracion.json: métricas y ajustes.
- docs/intervalos_vs_ingenuos.png: gráfico para el pitch.

Uso:  python -m src.calibracion      (también lo llama src.pipeline)
"""
import json

import numpy as np
import pandas as pd

from .config import DOCS, HORIZONTE, PRED_BACKTEST, PRON_ACTUAL, REPORTS, RETRASO_NOTIFICACION

# Niveles de la mediana para calibrar por separado (casos en 4 semanas)
CORTES = [-np.inf, 1, 5, 20, 100, np.inf]
NOMBRES_NIVEL = ["0", "1-4", "5-19", "20-99", "100+"]
PURGA = pd.Timedelta(weeks=HORIZONTE + RETRASO_NOTIFICACION)
MIN_FILAS = 50             # si un nivel tiene menos filas de calibración, se usa el total
ANIO_INICIO_EVAL = 2008    # años evaluados (antes hay poca historia para calibrar)
K50 = 0.6745 / 1.2816      # z(0.75)/z(0.90): ubica p25/p75 entre p10, p50 y p90 en escala log
SEMANAS_ACTIVAS = 10       # "semanas que importan": 10 o más casos reales
SALIDA = REPORTS / "calibracion.json"
FIGURA = DOCS / "intervalos_vs_ingenuos.png"


def _q_conformal(scores, nivel):
    """Cuantil conformal con corrección de muestra finita."""
    s = np.asarray(scores, dtype=float)
    n = len(s)
    return float(np.quantile(s, min(1.0, np.ceil((n + 1) * nivel) / n)))


def _preparar(df):
    """Columnas en escala log a partir de los cuantiles ORIGINALES del modelo."""
    d = df.copy()
    if "q10_modelo" not in d:          # primera vez: guardar los originales
        d["q10_modelo"], d["q90_modelo"] = d["q10"], d["q90"]
    d["_lm"] = np.log1p(d["q50"].clip(lower=0))
    d["_l10"] = np.log1p(d["q10_modelo"].clip(lower=0))
    d["_l90"] = np.log1p(d["q90_modelo"].clip(lower=0))
    d["_l25"] = d["_lm"] - K50 * (d["_lm"] - d["_l10"])
    d["_l75"] = d["_lm"] + K50 * (d["_l90"] - d["_lm"])
    d["_nivel"] = pd.cut(d["q50"], CORTES, right=False, labels=False)
    return d


def _ajustes(cal):
    """Q por nivel: cuánto ensanchar (positivo) o angostar (negativo) en escala log."""
    ly = np.log1p(cal["y"])
    e80 = np.maximum(cal["_l10"] - ly, ly - cal["_l90"])
    e50 = np.maximum(cal["_l25"] - ly, ly - cal["_l75"])
    total = (_q_conformal(e80, 0.80), _q_conformal(e50, 0.50))
    out = {}
    for b in range(len(NOMBRES_NIVEL)):
        m = (cal["_nivel"] == b).values
        out[b] = (_q_conformal(e80[m], 0.80), _q_conformal(e50[m], 0.50)) if m.sum() >= MIN_FILAS else total
    return out


def _aplicar(d, ajustes):
    for b, (q80, q50_) in ajustes.items():
        m = d["_nivel"] == b
        d.loc[m, "q10"] = np.expm1(d.loc[m, "_l10"] - q80).clip(lower=0)
        d.loc[m, "q90"] = np.expm1(d.loc[m, "_l90"] + q80)
        d.loc[m, "q25"] = np.expm1(d.loc[m, "_l25"] - q50_).clip(lower=0)
        d.loc[m, "q75"] = np.expm1(d.loc[m, "_l75"] + q50_)
    # mantener el orden de los cuantiles
    d["q25"] = d[["q25", "q50"]].min(axis=1)
    d["q75"] = d[["q75", "q50"]].max(axis=1)
    d["q10"] = d[["q10", "q25"]].min(axis=1)
    d["q90"] = d[["q90", "q75"]].max(axis=1)
    return d


def calibrar_backtest(pred):
    """Calibración año por año usando solo años anteriores (walk-forward)."""
    d = _preparar(pred)
    d["q25"], d["q75"], d["calibrado"] = np.nan, np.nan, False
    partes = []
    for anio, te in d.groupby("anio"):
        cal = d[d["fecha"] <= pd.Timestamp(f"{anio}-01-01") - PURGA]
        te = te.copy()
        if cal["anio"].nunique() >= 2:
            te = _aplicar(te, _ajustes(cal))
            te["calibrado"] = True
        else:   # muy poca historia: se deja el intervalo original
            te["q10"], te["q90"] = te["q10_modelo"], te["q90_modelo"]
            te["q25"] = np.expm1(te["_l25"]).clip(lower=0)
            te["q75"] = np.expm1(te["_l75"])
        partes.append(te)
    return pd.concat(partes).sort_index()


def calibrar_actual(pron, back_cal):
    """El pronóstico de hoy se calibra con TODO el backtest disponible."""
    corte = pd.Timestamp(pron["fecha"].max()) - PURGA
    aj = _ajustes(back_cal[back_cal["fecha"] <= corte])
    d = _aplicar(_preparar(pron), aj)
    return d, {NOMBRES_NIVEL[b]: {"ajuste_log_80": round(a, 3), "ajuste_log_50": round(c, 3)}
               for b, (a, c) in aj.items()}


# ----------------------------------------------------------------- evaluación
def _resumen(x, lo, hi, alfa):
    """Cobertura, ancho e interval score de un intervalo (alfa = 1 - nivel)."""
    y, lo, hi, med = (np.asarray(v, dtype=float) for v in (x["y"], x[lo], x[hi], x["q50"]))
    ancho = hi - lo
    score = ancho + (2 / alfa) * np.clip(lo - y, 0, None) + (2 / alfa) * np.clip(y - hi, 0, None)
    return {"n": int(len(y)), "cobertura": round(float(np.mean((y >= lo) & (y <= hi))), 3),
            "ancho_mediano": round(float(np.median(ancho)), 1),
            # ancho dividido por (mediana del modelo + 1): "cuántas veces la mediana"
            "ancho_relativo_mediano": round(float(np.median(ancho / (med + 1))), 2),
            "interval_score": round(float(score.mean()), 1)}


def _ingenuos(d):
    """Dos intervalos de 80% de referencia, también solo con el pasado."""
    d = d.copy()
    d["_lp"] = np.log1p(d["bench_persistencia"])
    d["_np"] = pd.cut(d["bench_persistencia"], CORTES, right=False, labels=False)
    d["semana_anio"] = d["fecha"].dt.isocalendar().week.astype(int)
    d["p_lo"], d["p_hi"], d["k_lo"], d["k_hi"] = np.nan, np.nan, np.nan, np.nan
    for anio in sorted(d["anio"].unique()):
        cal = d[d["fecha"] <= pd.Timestamp(f"{anio}-01-01") - PURGA]
        if cal["anio"].nunique() < 2:
            continue
        te = d["anio"] == anio
        # (a) persistencia + error histórico (residuo en log, por nivel)
        for b in range(len(NOMBRES_NIVEL)):
            c = cal[cal["_np"] == b]
            c = c if len(c) >= MIN_FILAS else cal
            r = np.log1p(c["y"]) - c["_lp"]
            m = te & (d["_np"] == b)
            d.loc[m, "p_lo"] = np.expm1(d.loc[m, "_lp"] + np.quantile(r, 0.10)).clip(lower=0)
            d.loc[m, "p_hi"] = np.expm1(d.loc[m, "_lp"] + np.quantile(r, 0.90))
        # (b) climatología: p10–p90 del mismo distrito, mismas semanas (±2) de años previos
        h = pd.concat([cal[["ubigeo", "semana_anio", "y"]].assign(
            semana_anio=lambda x, s=s: ((x["semana_anio"] - 1 + s) % 53) + 1) for s in range(-2, 3)])
        cl = h.groupby(["ubigeo", "semana_anio"])["y"].quantile([0.1, 0.9]).unstack()
        idx = pd.MultiIndex.from_frame(d.loc[te, ["ubigeo", "semana_anio"]])
        d.loc[te, "k_lo"] = cl[0.1].reindex(idx).values
        d.loc[te, "k_hi"] = cl[0.9].reindex(idx).values
    return d


def evaluar(back_cal):
    d = _ingenuos(back_cal)                       # los ingenuos usan toda la historia previa
    d = d[d["anio"] >= ANIO_INICIO_EVAL]
    grupos = {"todas_las_semanas": d, f"semanas_con_{SEMANAS_ACTIVAS}+_casos": d[d["y"] >= SEMANAS_ACTIVAS],
              f"2023_semanas_con_{SEMANAS_ACTIVAS}+_casos": d[(d["anio"] == 2023) & (d["y"] >= SEMANAS_ACTIVAS)]}
    tabla = {}
    for g, x in grupos.items():
        x = x.dropna(subset=["k_lo", "k_hi"])
        tabla[g] = {
            "Vigía Dengue original (p10-p90)": _resumen(x, "q10_modelo", "q90_modelo", 0.2),
            "Vigía Dengue calibrado (p10-p90)": _resumen(x, "q10", "q90", 0.2),
            "Vigía Dengue calibrado 50% (p25-p75)": _resumen(x, "q25", "q75", 0.5),
            "Ingenuo: persistencia + error histórico": _resumen(x, "p_lo", "p_hi", 0.2),
            "Ingenuo: climatología del distrito": _resumen(x, "k_lo", "k_hi", 0.2),
        }
    return tabla


def grafico(tabla):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    t = tabla[f"semanas_con_{SEMANAS_ACTIVAS}+_casos"]
    claves = ["Vigía Dengue original (p10-p90)", "Vigía Dengue calibrado (p10-p90)",
              "Ingenuo: persistencia + error histórico", "Ingenuo: climatología del distrito"]
    etiquetas = ["Vigía Dengue", "Vigía Dengue\n+ calibración", "Ingenuo:\npersistencia",
                 "Ingenuo:\nclimatología"]
    colores = ["#0F766E", "#14B8A6", "#9CA3AF", "#6B7280"]
    plt.rcParams.update({"font.size": 16, "axes.spines.top": False, "axes.spines.right": False})
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13.33, 6.2), gridspec_kw={"wspace": 0.8})
    for k, e, c in zip(claves, etiquetas, colores):
        a1.scatter(t[k]["cobertura"] * 100, t[k]["ancho_relativo_mediano"], s=260, color=c, zorder=3)
        a1.annotate(e, (t[k]["cobertura"] * 100, t[k]["ancho_relativo_mediano"]), xytext=(12, -10),
                    textcoords="offset points", fontsize=14, color=c, zorder=4,
                    bbox=dict(facecolor="white", edgecolor="none", pad=1))
    a1.axvline(80, color="#9CA3AF", lw=1.5, ls="--", zorder=1)
    a1.text(81, 0.03, "meta 80%", transform=a1.get_xaxis_transform(), fontsize=13, color="#6B7280")
    a1.set_xlim(10, 115)
    a1.set_ylim(0, max(t[k]["ancho_relativo_mediano"] for k in claves) * 1.2)
    a1.set_xlabel("Cobertura real del intervalo 80% (%)")
    a1.set_ylabel("Ancho relativo (× la mediana)")
    a1.set_title("Más angosto que lo ingenuo", loc="left")
    vals = [t[k]["interval_score"] for k in claves]
    a2.barh(range(4), vals, color=colores)
    a2.set_yticks(range(4))
    a2.set_yticklabels(etiquetas)
    a2.invert_yaxis()
    for i, v in enumerate(vals):
        a2.text(v * 1.02, i, f"{v:.0f}", va="center", fontsize=14)
    a2.set_xlim(0, max(vals) * 1.2)
    a2.set_xlabel("Interval score (menor = mejor)")
    a2.set_title("Mejor puntaje", loc="left")
    n = t[claves[0]]["n"]
    fig.text(0.01, -0.06, f"Semanas con ≥{SEMANAS_ACTIVAS} casos, {ANIO_INICIO_EVAL}-2025, "
             f"n = {n} distrito-semanas (backtest fuera de muestra)", fontsize=13, color="#6B7280")
    fig.savefig(FIGURA, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main():
    pred = pd.read_csv(PRED_BACKTEST, dtype={"ubigeo": str}, parse_dates=["fecha"])
    back_cal = calibrar_backtest(pred)
    pron = pd.read_csv(PRON_ACTUAL, dtype={"ubigeo": str}, parse_dates=["fecha"])
    pron_cal, ajustes = calibrar_actual(pron, back_cal)
    tabla = evaluar(back_cal)

    privadas = [c for c in back_cal.columns if c.startswith("_")]
    back_cal.drop(columns=privadas).to_csv(PRED_BACKTEST, index=False)
    pron_cal.drop(columns=[c for c in pron_cal.columns if c.startswith("_")]).to_csv(PRON_ACTUAL, index=False)
    out = {"metodo": "Conformal quantile regression por niveles (walk-forward, solo años previos, "
                     f"purga de {PURGA.days // 7} semanas); evaluación {ANIO_INICIO_EVAL}-2025",
           "evaluacion": tabla, "ajustes_pronostico_actual": ajustes}
    SALIDA.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    grafico(tabla)
    print(json.dumps(tabla, indent=2, ensure_ascii=False))
    return out


if __name__ == "__main__":
    main()

"""Monte Carlo: del pronóstico de casos a los recursos que necesita el sistema de salud.

Simula miles de escenarios combinando tres incertidumbres:
  1. cuántos casos habrá  -> sale de los cuantiles del pronóstico (q10, q50, q90)
  2. qué % llega a dengue con signos de alarma (hospitalización) o grave (UCI)
     -> calibrado con los datos del CDC (columna 'enfermedad'), 2012 en adelante
  3. cuántos días ocupa cada paciente la cama -> SUPUESTO declarado (ajustable)

Resultado: distribución de camas y camas UCI necesarias, con percentiles y
probabilidad de superar la capacidad disponible (análogo al VaR en finanzas).

Uso:
    python -m src.montecarlo --calibrar   # calcula las tasas desde el CSV del CDC
    python -m src.montecarlo              # simula con el pronóstico actual
"""
import argparse
import json

import numpy as np
import pandas as pd

from .config import DATA_RAW, PRON_ACTUAL, REPORTS

TASAS = REPORTS / "tasas_severidad.json"
N_SIM = 10_000

# Tasas por defecto (Piura 2012–2025, calculadas con el CSV del CDC; se
# recalculan con --calibrar). Antes de 2012 se usaba otra clasificación.
TASAS_DEFECTO = {"alarma_media": 0.130, "alarma_sd": 0.035,
                 "grave_media": 0.0034, "grave_sd": 0.0007,
                 "fuente": "CDC-MINSA, Piura 2012-2025 (clasificación OMS 2009)"}

# SUPUESTOS (no vienen de los datos abiertos; ajustar con la DIRESA / guías MINSA)
DIAS_HOSPITAL = (3, 5)    # días de estancia, dengue con signos de alarma
DIAS_UCI = (5, 10)        # días de estancia, dengue grave
FACTOR_PICO = 1.3         # la semana pico tiene ~30% más pacientes que el promedio


def calibrar(departamento="PIURA", desde=2012) -> dict:
    archivos = sorted(DATA_RAW.glob("*dengue*.csv"))
    d = pd.read_csv(archivos[-1], dtype=str, usecols=["departamento", "enfermedad", "ano"])
    d = d[(d["departamento"] == departamento) & (d["ano"].astype(int) >= desde)]
    t = d.groupby("ano")["enfermedad"].value_counts(normalize=True).unstack().fillna(0)
    t = t[d.groupby("ano").size().reindex(t.index) > 500]
    alarma = t.get("DENGUE CON SIGNOS DE ALARMA", pd.Series([0.13]))
    grave = t.get("DENGUE GRAVE", pd.Series([0.0034]))
    tasas = {"alarma_media": float(alarma.mean()), "alarma_sd": float(alarma.std()),
             "grave_media": float(grave.mean()), "grave_sd": float(grave.std()),
             "fuente": f"CDC-MINSA, {departamento} {desde}-{t.index.max()}, {len(t)} años"}
    TASAS.write_text(json.dumps(tasas, indent=2, ensure_ascii=False), encoding="utf-8")
    return tasas


def _tasas():
    return json.loads(TASAS.read_text(encoding="utf-8")) if TASAS.exists() else TASAS_DEFECTO


def _beta(rng, media, sd, n):
    media, var = np.clip(media, 1e-5, 0.99), max(sd, 1e-6) ** 2
    k = media * (1 - media) / var - 1
    if k <= 0:
        return np.full(n, media)
    return rng.beta(media * k, (1 - media) * k, n)


def _cuantil(u, q10, q50, q90):
    """Función cuantil por tramos en escala log, con colas extrapoladas."""
    l10, l50, l90 = np.log1p([q10, q50, q90])
    bajo = l50 + (u - 0.5) / 0.4 * (l50 - l10)
    alto = l50 + (u - 0.5) / 0.4 * (l90 - l50)
    return np.clip(np.expm1(np.where(u < 0.5, bajo, alto)), 0, None)


def simular(pron: pd.DataFrame, n=N_SIM, semilla=0) -> dict:
    """pron: filas con q10, q50, q90 (casos de las próximas 4 semanas) por distrito.

    Los distritos se simulan con el MISMO percentil en cada escenario (dependencia
    perfecta): si El Niño golpea, golpea a todos. Es conservador, que es lo
    prudente para planificar camas.
    """
    rng = np.random.default_rng(semilla)
    u = rng.uniform(0.02, 0.98, n)
    casos = sum(_cuantil(u, r.q10, r.q50, r.q90) for r in pron.itertuples())
    t = _tasas()
    alarma = _beta(rng, t["alarma_media"], t["alarma_sd"], n)
    grave = _beta(rng, t["grave_media"], t["grave_sd"], n)
    hosp = rng.binomial(np.round(casos).astype(int), alarma)
    uci = rng.binomial(np.round(casos).astype(int), grave)
    dias_h = rng.uniform(*DIAS_HOSPITAL, n)
    dias_u = rng.uniform(*DIAS_UCI, n)
    # camas ocupadas en la semana pico = pacientes/28 días × estancia × factor pico
    camas = hosp * dias_h / 28 * FACTOR_PICO
    camas_uci = uci * dias_u / 28 * FACTOR_PICO
    return {"casos": casos, "hospitalizados": hosp, "uci": uci,
            "camas": camas, "camas_uci": camas_uci, "tasas": t}


def resumen(sim: dict, camas_disponibles=None, uci_disponibles=None) -> dict:
    def pct(x):
        return {"mediana": round(float(np.median(x)), 1),
                "p90": round(float(np.percentile(x, 90)), 1),
                "p95": round(float(np.percentile(x, 95)), 1)}
    out = {k: pct(sim[k]) for k in ("casos", "hospitalizados", "uci", "camas", "camas_uci")}
    if camas_disponibles is not None:
        out["prob_superar_camas_pct"] = round(100 * float(np.mean(sim["camas"] > camas_disponibles)))
    if uci_disponibles is not None:
        out["prob_superar_uci_pct"] = round(100 * float(np.mean(sim["camas_uci"] > uci_disponibles)))
    out["supuestos"] = {"dias_hospital": DIAS_HOSPITAL, "dias_uci": DIAS_UCI,
                        "factor_pico": FACTOR_PICO, "tasas_severidad": sim["tasas"]["fuente"],
                        "escenarios": len(sim["casos"])}
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--calibrar", action="store_true")
    ap.add_argument("--camas", type=float, default=None)
    ap.add_argument("--uci", type=float, default=None)
    a = ap.parse_args()
    if a.calibrar:
        print(json.dumps(calibrar(), indent=2, ensure_ascii=False))
    pron = pd.read_csv(PRON_ACTUAL)
    print(json.dumps(resumen(simular(pron), a.camas, a.uci), indent=2, ensure_ascii=False))

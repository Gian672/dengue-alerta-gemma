"""Genera un panel SINTÉTICO (inventado) con la misma estructura que el real.

⚠ Solo sirve para probar que el código corre de punta a punta mientras
consiguen los datos reales. Sus resultados NO son evidencia de nada.

Simula: estacionalidad (verano), lluvia y temperatura, eventos El Niño
costero en 2017 y 2023, y contagio (los casos de hoy alimentan los de mañana).
"""
import numpy as np
import pandas as pd

from .config import PANEL
from .procesar import calendario


def generar(n_distritos=30, anio_ini=2015, anio_fin=2026, semilla=42) -> pd.DataFrame:
    rng = np.random.default_rng(semilla)
    cal = calendario(anio_ini, anio_fin)
    cal = cal[cal["fecha"] <= pd.Timestamp("2026-11-29")].reset_index(drop=True)
    n = len(cal)
    sem = cal["semana"].to_numpy()
    fecha = cal["fecha"]

    # Índice costero de El Niño mensual: ruido + eventos 2017 y 2023
    meses = pd.period_range(f"{anio_ini}-01", "2026-12", freq="M")
    icen_m = rng.normal(0, 0.35, len(meses))
    for ini, fin, pico in (("2017-01", "2017-05", 2.4), ("2023-02", "2023-09", 2.2),
                           ("2026-05", "2026-10", 1.0)):
        m = (meses >= pd.Period(ini)) & (meses <= pd.Period(fin))
        icen_m[m] += pico * np.sin(np.linspace(0.3, np.pi - 0.3, m.sum()))
    icen_mes = pd.Series(icen_m, index=meses)
    icen = icen_mes.reindex(fecha.dt.to_period("M")).to_numpy()
    oni = 0.6 * icen + rng.normal(0, 0.2, n)

    estacion = np.cos(2 * np.pi * (sem - 10) / 52)  # pico ~ marzo
    filas = []
    for i in range(n_distritos):
        ubigeo = f"20{i // 10 + 1:02d}{i % 10 + 1:02d}"
        pob = int(rng.lognormal(10.3, 0.8))
        base = rng.normal(-0.5, 0.8) + 0.25 * np.log(pob / 30000)
        sens_nino = rng.uniform(0.4, 1.2)
        lluvia = np.clip(rng.gamma(0.6, 8, n) * (1 + 1.5 * np.clip(estacion, 0, None))
                         * (1 + 1.2 * np.clip(icen, 0, None)), 0, None)
        temp = 24 + 3.5 * estacion + 1.2 * icen + rng.normal(0, 0.8, n)
        hum = np.clip(70 + 8 * estacion + rng.normal(0, 4, n), 30, 100)
        lluvia4 = pd.Series(lluvia).rolling(4, min_periods=1).mean().shift(3).bfill().to_numpy()
        temp4 = pd.Series(temp).rolling(4, min_periods=1).mean().shift(2).bfill().to_numpy()

        casos = np.zeros(n, dtype=int)
        logc_prev = 0.0
        for t in range(n):
            mu = (base + 1.3 * estacion[t] + 0.03 * lluvia4[t]
                  + 0.18 * (temp4[t] - 24) + sens_nino * max(icen[t - 6] if t >= 6 else 0, 0))
            log_lam = mu + 0.75 * (logc_prev - max(mu, 0))
            lam = np.exp(np.clip(log_lam, -5, 7.5))
            casos[t] = rng.poisson(rng.gamma(2.0, lam / 2.0))
            logc_prev = np.log1p(casos[t])

        filas.append(pd.DataFrame({
            "ubigeo": ubigeo, "distrito": f"Distrito {i + 1:02d}",
            "provincia": f"Provincia {i // 10 + 1}", "departamento": "SINTETICO",
            "lat": -5.2 + rng.normal(0, 0.4), "lon": -80.6 + rng.normal(0, 0.4),
            "anio": cal["anio"], "semana": cal["semana"], "fecha": fecha,
            "casos": casos, "precip_mm": lluvia.round(1), "temp_c": temp.round(1),
            "hum_rel": hum.round(1), "oni": oni.round(2), "icen": icen.round(2),
            "e_index": (0.9 * icen).round(2), "c_index": oni.round(2),
            "poblacion": pob,
        }))
    panel = pd.concat(filas, ignore_index=True)
    panel.to_csv(PANEL, index=False)
    print(f"Panel SINTÉTICO: {len(panel):,} filas, {n_distritos} distritos -> {PANEL}")
    return panel


if __name__ == "__main__":
    generar()

"""Variables explicativas (features) y variable objetivo.

Regla de oro: en la semana t solo se usa información que REALMENTE estaría
disponible en t. Los casos llegan con RETRASO_NOTIFICACION semanas de retraso,
así que el último dato de casos utilizable es el de t - RETRASO.
"""
import numpy as np
import pandas as pd

from .config import HORIZONTE, RETRASO_INDICES_NINO, RETRASO_NOTIFICACION

FEATURES = [
    # dinámica de casos (memoria / contagio)
    "lag1", "lag2", "lag4", "media4", "media8", "media12", "tendencia",
    "mismo_periodo_anio_pasado", "incidencia4",
    # clima (rezagado: el zancudo necesita semanas para criarse)
    "lluvia4", "lluvia8", "lluvia_anomalia", "temp4", "hum4",
    # El Niño
    "icen", "icen_lag2m", "oni", "e_index", "e_index_lag2m", "c_index",
    # calendario
    "sem_sin", "sem_cos",
    # tamaño del distrito
    "log_poblacion",
]


def construir(panel: pd.DataFrame, h: int = HORIZONTE,
              retraso: int = RETRASO_NOTIFICACION) -> pd.DataFrame:
    df = panel.copy()
    df["fecha"] = pd.to_datetime(df["fecha"])
    df["ubigeo"] = df["ubigeo"].astype(str)
    df = df.sort_values(["ubigeo", "fecha"]).reset_index(drop=True)
    g = df.groupby("ubigeo", group_keys=False)

    # --- Objetivo: casos de las próximas h semanas (t+1 ... t+h)
    df["y"] = g["casos"].transform(lambda s: s.rolling(h).sum().shift(-h))

    # --- Casos observados (con retraso de notificación)
    obs = g["casos"].shift(retraso)
    df["_obs"] = obs
    go = df.groupby("ubigeo", group_keys=False)["_obs"]
    df["lag1"] = obs
    df["lag2"] = go.shift(1)
    df["lag4"] = go.shift(3)
    df["media4"] = go.transform(lambda s: s.rolling(4, min_periods=1).mean())
    df["media8"] = go.transform(lambda s: s.rolling(8, min_periods=1).mean())
    df["media12"] = go.transform(lambda s: s.rolling(12, min_periods=1).mean())
    df["tendencia"] = np.log1p(df["media4"]) - np.log1p(df["media12"])
    # Lo que pasó en estas mismas h semanas el año pasado (ya es conocido)
    df["mismo_periodo_anio_pasado"] = g["y"].shift(52)
    pob = df["poblacion"].astype(float)
    df["incidencia4"] = np.where(pob > 0, df["media4"] * 4 / pob * 1e5, np.nan)

    # --- Clima
    gc = df.groupby("ubigeo", group_keys=False)
    df["lluvia4"] = gc["precip_mm"].transform(lambda s: s.rolling(4, min_periods=1).sum())
    df["lluvia8"] = gc["precip_mm"].transform(lambda s: s.rolling(8, min_periods=1).sum())
    # "Lo normal" para esa semana = promedio de AÑOS ANTERIORES solamente
    # (expanding + shift(1)): no usa años futuros, así no hay fuga de información.
    clim = df.groupby(["ubigeo", "semana"])["lluvia4"].transform(
        lambda s: s.shift(1).expanding().mean())
    df["lluvia_anomalia"] = df["lluvia4"] - clim
    df["temp4"] = gc["temp_c"].transform(lambda s: s.rolling(4, min_periods=1).mean())
    df["hum4"] = gc["hum_rel"].transform(lambda s: s.rolling(4, min_periods=1).mean())

    # --- El Niño (mensual). Los índices son medias móviles de 3 meses centradas
    # (el ONI de marzo usa datos de abril) y se publican ~2 meses después, así que
    # en la semana t solo usamos el valor de RETRASO_INDICES_NINO semanas atrás.
    for c in ("e_index", "c_index"):  # índices E y C (Takahashi et al., 2011), IGP
        if c not in df:
            df[c] = np.nan
    for c in ("icen", "oni", "e_index", "c_index"):
        if c in df:
            df[c] = gc[c].shift(RETRASO_INDICES_NINO)
    gc = df.groupby("ubigeo", group_keys=False)
    df["icen_lag2m"] = gc["icen"].shift(8)
    df["e_index_lag2m"] = gc["e_index"].shift(8)

    # --- Calendario y tamaño
    df["sem_sin"] = np.sin(2 * np.pi * df["semana"] / 52)
    df["sem_cos"] = np.cos(2 * np.pi * df["semana"] / 52)
    df["log_poblacion"] = np.log(pob)

    # --- Benchmarks ingenuos (lo que el modelo TIENE que superar)
    df["bench_persistencia"] = df["media4"] * h          # "seguirá como las últimas semanas"
    df["bench_estacional"] = df["mismo_periodo_anio_pasado"]  # "será como el año pasado"

    return df.drop(columns=["_obs"])

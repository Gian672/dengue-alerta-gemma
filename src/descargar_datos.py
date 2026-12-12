"""Descarga automática de los datos que tienen API pública.

Uso:
    python -m src.descargar_datos --inicio 2000-01-01 --fin 2025-12-31   # histórico
    python -m src.descargar_datos --clima-2026   # clima 2026 para el pronóstico de hoy

Descarga:
  1. ONI (Índice Oceánico Niño, NOAA)  -> data/raw/oni.csv
  2. Clima diario por distrito (NASA POWER) -> data/raw/clima_nasa_power.csv
     (requiere data/raw/distritos.csv con ubigeo, lat, lon)
     Con --clima-2026: del 28/12/2025 a hoy -> data/raw/clima_nasa_power_2026.csv
     (no toca el archivo histórico ni el ONI; lo usa src.actualizar)

Los datos de dengue (MINSA), población (INEI) e ICEN (IGP) se descargan a mano:
ver docs/DATOS.md.
"""
import argparse
import time

import pandas as pd
import requests

from .config import DATA_RAW

ONI_URL = "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"
POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"

# Estación de 3 meses del ONI -> mes central
_MES_CENTRAL = {"DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4, "AMJ": 5, "MJJ": 6,
                "JJA": 7, "JAS": 8, "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12}


def descargar_oni() -> pd.DataFrame:
    """ONI mensual (anomalía de temperatura del mar en la región Niño 3.4)."""
    txt = requests.get(ONI_URL, timeout=60).text
    filas = []
    for linea in txt.splitlines()[1:]:
        partes = linea.split()
        if len(partes) == 4 and partes[0] in _MES_CENTRAL:
            filas.append({"anio": int(partes[1]), "mes": _MES_CENTRAL[partes[0]],
                          "oni": float(partes[3])})
    df = pd.DataFrame(filas)
    df.to_csv(DATA_RAW / "oni.csv", index=False)
    print(f"ONI: {len(df)} meses -> data/raw/oni.csv")
    return df


def descargar_nasa_power(inicio: str, fin: str, archivo: str = "clima_nasa_power.csv") -> pd.DataFrame:
    """Lluvia, temperatura y humedad diarias para el centroide de cada distrito."""
    ruta = DATA_RAW / "distritos.csv"
    if not ruta.exists():
        raise FileNotFoundError(
            "Falta data/raw/distritos.csv (columnas: ubigeo, distrito, provincia, "
            "departamento, lat, lon). Ver docs/DATOS.md.")
    distritos = pd.read_csv(ruta, dtype={"ubigeo": str})
    ini, fi = inicio.replace("-", ""), fin.replace("-", "")
    tablas = []
    for _, d in distritos.iterrows():
        params = {
            "parameters": "PRECTOTCORR,T2M,RH2M",
            "community": "AG",
            "latitude": d["lat"], "longitude": d["lon"],
            "start": ini, "end": fi, "format": "JSON",
        }
        for intento in range(3):
            try:
                r = requests.get(POWER_URL, params=params, timeout=120)
                r.raise_for_status()
                p = r.json()["properties"]["parameter"]
                break
            except Exception as e:  # noqa: BLE001
                print(f"  reintento {intento + 1} para {d['ubigeo']}: {e}")
                time.sleep(5)
        else:
            print(f"  ✗ no se pudo descargar {d['ubigeo']}")
            continue
        t = pd.DataFrame({
            "fecha": pd.to_datetime(list(p["PRECTOTCORR"].keys()), format="%Y%m%d"),
            "precip_mm": list(p["PRECTOTCORR"].values()),
            "temp_c": list(p["T2M"].values()),
            "hum_rel": list(p["RH2M"].values()),
        })
        t["ubigeo"] = d["ubigeo"]
        tablas.append(t)
        print(f"  OK {d['ubigeo']} {d.get('distrito', '')}")
        time.sleep(1)  # ser amables con la API
    clima = pd.concat(tablas, ignore_index=True).replace(-999, pd.NA)
    clima.to_csv(DATA_RAW / archivo, index=False)
    print(f"Clima: {len(clima)} filas -> data/raw/{archivo}")
    return clima


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inicio", default="2015-01-01")
    ap.add_argument("--fin", default=pd.Timestamp.today().strftime("%Y-%m-%d"))
    ap.add_argument("--solo-oni", action="store_true")
    ap.add_argument("--clima-2026", action="store_true",
                    help="solo clima del 28/12/2025 a hoy -> clima_nasa_power_2026.csv")
    a = ap.parse_args()
    if a.clima_2026:   # desde la SE53-2025 (28/12), que el histórico deja con solo 4 días
        descargar_nasa_power("2025-12-28", a.fin, archivo="clima_nasa_power_2026.csv")
        return
    descargar_oni()
    if not a.solo_oni:
        descargar_nasa_power(a.inicio, a.fin)
    print("\nRecuerda descargar a mano: dengue (MINSA), población (INEI) e ICEN (IGP). "
          "Ver docs/DATOS.md")


if __name__ == "__main__":
    main()

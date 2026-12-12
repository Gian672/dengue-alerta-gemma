"""Crea data/raw/distritos.csv a partir del shapefile de distritos (INEI / GeoGPS).

Uso:
    python -m src.distritos_desde_shapefile --departamento PIURA

Busca en data/raw/ un .zip o .shp de límites distritales, calcula el centroide
de cada distrito y guarda: ubigeo, distrito, provincia, departamento, lat, lon.
Requiere: pip install geopandas
"""
import argparse
import unicodedata

import pandas as pd

from .config import DATA_RAW

CANDIDATAS = {
    "ubigeo": ["ubigeo", "iddist", "cod_ubigeo", "ubigeo_dis", "cddist", "idubigeo"],
    "distrito": ["distrito", "nombdist", "nom_dist", "dist", "nombre"],
    "provincia": ["provincia", "nombprov", "nom_prov", "prov"],
    "departamento": ["departamento", "departamen", "nombdep", "nom_dep", "dpto", "depart"],
}


def _norm(t):
    return unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().strip().lower()


def _buscar_archivo():
    for patron in ("*.zip", "*.shp", "*.geojson", "*.gpkg"):
        archivos = sorted(DATA_RAW.glob(patron))
        if archivos:
            return archivos[0]
    raise FileNotFoundError("Pon el shapefile de distritos (.zip o .shp) en data/raw/")


def main():
    import geopandas as gpd

    ap = argparse.ArgumentParser()
    ap.add_argument("--departamento", default=None, help="ej. PIURA (vacío = todo el país)")
    a = ap.parse_args()

    ruta = _buscar_archivo()
    print(f"Leyendo {ruta.name}...")
    gdf = gpd.read_file(f"zip://{ruta}" if ruta.suffix == ".zip" else ruta)
    cols = {_norm(c): c for c in gdf.columns}
    elegidas = {}
    for clave, opciones in CANDIDATAS.items():
        for o in opciones:
            if o in cols:
                elegidas[clave] = cols[o]
                break
    if "ubigeo" not in elegidas:
        raise KeyError(f"No encontré la columna de ubigeo. Columnas: {list(gdf.columns)}. "
                       "Agrega el nombre a CANDIDATAS en este archivo.")

    gdf = gdf.to_crs(epsg=4326)
    # centroide calculado en una proyección métrica (UTM 18S) para mayor precisión
    centro = gdf.to_crs(epsg=32718).centroid.to_crs(epsg=4326)
    out = pd.DataFrame({
        "ubigeo": gdf[elegidas["ubigeo"]].astype(str).str.zfill(6),
        "distrito": gdf[elegidas["distrito"]] if "distrito" in elegidas else "",
        "provincia": gdf[elegidas["provincia"]] if "provincia" in elegidas else "",
        "departamento": gdf[elegidas["departamento"]] if "departamento" in elegidas else "",
        "lat": centro.y.round(5), "lon": centro.x.round(5),
    })
    if a.departamento:
        if "departamento" in elegidas:
            out = out[out["departamento"].map(_norm) == _norm(a.departamento)]
        else:  # sin columna de departamento: filtrar por los 2 primeros dígitos del ubigeo
            print("⚠ Sin columna de departamento; filtra a mano por ubigeo si hace falta")
    out = out.drop_duplicates("ubigeo").sort_values("ubigeo")
    out.to_csv(DATA_RAW / "distritos.csv", index=False)
    print(f"OK {len(out)} distritos -> data/raw/distritos.csv")
    print(out.head().to_string(index=False))


if __name__ == "__main__":
    main()

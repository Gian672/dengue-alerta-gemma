# Datos crudos (data/raw)

Todos los datos de Vigía Dengue son **abiertos y públicos**. Solo se usan conteos agregados por distrito y semana: **no hay datos personales**.

| Archivo | Fuente | Qué contiene | ¿Está en el repo? |
|---|---|---|---|
| `datos_abiertos_vigilancia_dengue_2000_2025_0.csv` | CDC-MINSA, Plataforma Nacional de Datos Abiertos: https://www.datosabiertos.gob.pe/sites/default/files/datos_abiertos_vigilancia_dengue_2000_2025_0.csv | Casos notificados de dengue en todo el Perú, 2000–2025 (1,065,274 filas; confirmados y probables) | No: pesa 118 MB y GitHub acepta archivos de hasta 100 MB. Se descarga del link. |
| `clima_nasa_power.csv` | NASA POWER, API diaria por punto: https://power.larc.nasa.gov/api/temporal/daily/point | Lluvia, temperatura y humedad diarias en el centroide de cada distrito de Piura, 2000–2025 | No: se regenera con `python -m src.descargar_datos --inicio 2000-01-01 --fin 2025-12-31` |
| `oni.csv` | NOAA Climate Prediction Center: https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt | Índice ONI mensual (El Niño, Pacífico central) | **Sí** (también lo descarga el script) |
| `icen.txt` | IGP (Instituto Geofísico del Perú). ICEN oficial: http://met.igp.gob.pe/datos/ICEN.txt | ICEN mensual (El Niño costero) | **Sí** (`icen.txt` original y `icen.csv` procesado) |
| `indices_ec.txt` | IGP, índices E y C (Takahashi et al., 2011) | Índices mensuales E (Pacífico oriental) y C (central) | **Sí** (`indices_ec.txt` original y `indices_ec.csv` procesado) |
| `peru_distrital_simple.geojson` | GitHub juaneladio/peru-geojson (límites INEI 2007): https://github.com/juaneladio/peru-geojson | Polígonos de los distritos del Perú (para el mapa y los centroides) | **Sí** |
| `distritos.csv` | Generado con `python -m src.distritos_desde_shapefile --departamento PIURA` | 65 distritos de Piura: ubigeo, nombre, provincia, latitud y longitud del centroide | **Sí** |

## Cómo reconstruir todo

```bash
# 1) Descargar el CSV del CDC (link de arriba) y ponerlo en data/raw/
python -m src.distritos_desde_shapefile --departamento PIURA
python -m src.descargar_datos --inicio 2000-01-01 --fin 2025-12-31   # clima NASA + ONI
python -m src.pipeline --departamento PIURA                           # panel, backtest, pronóstico, calibración
```

Detalle de cada fuente, ajustes manuales y decisiones: [docs/MAPA.md](../../docs/MAPA.md), sección 3.

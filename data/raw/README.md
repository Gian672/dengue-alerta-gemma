# Datos crudos (data/raw)

Todos los datos de Vigía Dengue son **abiertos y públicos**. Solo se usan conteos agregados por distrito y semana: **no hay datos personales**.

| Archivo | Fuente | Qué contiene | ¿Está en el repo? |
|---|---|---|---|
| `datos_abiertos_vigilancia_dengue_2000_2025_0.csv` | CDC-MINSA, Plataforma Nacional de Datos Abiertos: https://www.datosabiertos.gob.pe/sites/default/files/datos_abiertos_vigilancia_dengue_2000_2025_0.csv | Casos notificados de dengue en todo el Perú, 2000–2025 (1,065,274 filas; confirmados y probables) | No: pesa 118 MB y GitHub acepta archivos de hasta 100 MB. Se descarga del link. |
| `clima_nasa_power.csv` | NASA POWER, API diaria por punto: https://power.larc.nasa.gov/api/temporal/daily/point | Lluvia, temperatura y humedad diarias en el centroide de cada distrito de Piura, 2000–2025 | No: se regenera con `python -m src.descargar_datos --inicio 2000-01-01 --fin 2025-12-31` |
| `casos_2026_piura_sala_diaria.csv` | CDC-MINSA, Sala situacional diaria de dengue (Matrices semanales, Piura): https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue | Casos 2026 (confirmados + probables) por distrito y semana epidemiológica, SE1–SE49, corte 11/12/2026. La sala es una página interactiva: el equipo transcribió la matriz. Son datos **preliminares** (el CDC los corrige) y la última semana viene incompleta | **Sí**. Para actualizar, reemplazarlo con la matriz más reciente (mismo formato: `distrito,1,2,...`) |
| `clima_nasa_power_2026.csv` | NASA POWER (misma API) | Lluvia, temperatura y humedad diarias por distrito del 28/12/2025 a hoy (los últimos 2-3 días aún no están publicados) | No: se genera con `python -m src.descargar_datos --clima-2026` |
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
python -m src.descargar_datos --clima-2026                            # clima NASA 2026 (pronóstico de hoy)
python -m src.pipeline --departamento PIURA                           # panel, backtest, calibración y pronóstico de hoy
```

El pipeline termina con `src.actualizar` (paso 6): junta 2000–2025 con `casos_2026_piura_sala_diaria.csv` y `clima_nasa_power_2026.csv`, reentrena el modelo y deja el pronóstico que usan Gemma, el boletín y el dashboard en `data/processed/pronostico_actual.csv` (resumen en `reports/pronostico_operativo.json`). Si falta el clima 2026, entrena sin las variables de clima; si falta el CSV de casos 2026, el pronóstico parte de la última semana de 2025.

**Actualizar cada semana** (sin rehacer el backtest):

```bash
# 1) Reemplazar data/raw/casos_2026_piura_sala_diaria.csv con la matriz nueva del CDC
python -m src.descargar_datos --clima-2026   # 2) clima hasta hoy
python -m src.actualizar                     # 3) reentrenar y pronosticar (~2 minutos)
```

Detalle de cada fuente, ajustes manuales y decisiones: [docs/MAPA.md](../../docs/MAPA.md), sección 3.

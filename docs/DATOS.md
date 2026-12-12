# Guía de datos: qué descargar, de dónde y en qué formato

El modelo necesita **una fila por distrito y por semana epidemiológica**. Para armar esa tabla (el "panel") se combinan seis fuentes. Todas son abiertas.

| # | Archivo en `data/raw/` | Fuente | ¿Obligatorio? | Cómo se obtiene |
|---|---|---|---|---|
| 1 | `dengue.csv` | CDC-MINSA | **Sí** | Manual |
| 2 | `distritos.csv` | INEI (lista de distritos y coordenadas) | **Sí** | Manual |
| 3 | `clima_nasa_power.csv` | NASA POWER | Muy recomendado | Automático (script) |
| 4 | `oni.csv` | NOAA | Recomendado | Automático (script) |
| 5 | `icen.csv` | IGP / ENFEN | Recomendado | Manual |
| 6 | `poblacion.csv` | INEI | Opcional | Manual |

---

## 1. Casos de dengue (`dengue.csv`): la variable a pronosticar

- **Dónde:** [Plataforma Nacional de Datos Abiertos](https://www.datosabiertos.gob.pe), buscar "dengue" o "vigilancia epidemiológica". Lo publica el Centro Nacional de Epidemiología, Prevención y Control de Enfermedades (CDC-MINSA).
- **Qué es:** una fila por caso notificado.
- **Columnas que necesitamos** (los nombres pueden variar un poco; el código prueba varias versiones):
  - año (`ano` / `anio`)
  - semana epidemiológica (`semana`)
  - ubigeo del distrito (`ubigeo`)
  - opcionales: `enfermedad` / `diagnostic`, `departamento`
- **Si el código no encuentra una columna**, el error muestra la lista de columnas del archivo. Agrega el nombre correcto a `CANDIDATAS` en `src/procesar.py`.
- **Verificación:** compara el total por año con las salas situacionales del CDC (dge.gob.pe). Si no coinciden, revisa si el archivo incluye casos descartados y fíltralos.

Para medir la anticipación se cruzan las predicciones con los casos semanales por distrito y fecha del panel histórico o de la matriz del CDC de 2026. La suma de cuatro semanas puede empezar con ceros. El primer conteo positivo de la primera ventana que supera el umbral marca el inicio del brote.

## 2. Lista de distritos (`distritos.csv`)

Define qué distritos entran al modelo (recomendado: **una región**, por ejemplo Piura, Tumbes, Lambayeque o Loreto).

```csv
ubigeo,distrito,provincia,departamento,lat,lon
200101,PIURA,PIURA,PIURA,-5.19,-80.63
...
```

- `ubigeo` con 6 dígitos (como texto, para no perder el cero inicial).
- `lat` y `lon`: centroide del distrito.
- **No lo armes a mano:** pon el shapefile (.zip) de distritos del INEI o GeoGPS Perú en `data/raw/` y corre
  `python -m src.distritos_desde_shapefile --departamento PIURA`. El script crea `distritos.csv` solo.
- Las coordenadas se usan para descargar el clima y para el mapa.

## 3. Clima (`clima_nasa_power.csv`): automático

```bash
python -m src.descargar_datos --inicio 2000-01-01 --fin 2025-12-31   # histórico
python -m src.descargar_datos --clima-2026                            # 2026 hasta hoy (pronóstico operativo)
```

- Lee `distritos.csv` y descarga, para cada centroide, **lluvia diaria** (`PRECTOTCORR`), **temperatura media** (`T2M`) y **humedad relativa** (`RH2M`) de NASA POWER (gratis, sin registro).
- Ventaja frente a las estaciones de SENAMHI: no tiene vacíos y cubre cualquier punto. Para validar, comparen una o dos estaciones de SENAMHI.
- Con 50 distritos tarda unos minutos.

## 4. ONI (`oni.csv`): automático

Lo descarga el mismo script de NOAA (`oni.ascii.txt`). Mide El Niño en el **Pacífico central**.

## 5. ICEN (`icen.csv`): manual

El **Índice Costero El Niño** describe la región Niño 1+2, frente a la costa. El archivo `icen.txt` del repositorio se identifica como una serie en tiempo real distinta de la oficial. En el backtest se usa con nueve semanas de rezago, igual que ONI y los índices E y C. La importancia por permutación se informa para el grupo completo en `reports/importancia_variables.json`.

Formato esperado:
```csv
anio,mes,icen
2023,3,2.1
```

## 6. Población (`poblacion.csv`): opcional

Estimaciones de población por distrito y año del INEI (o las que usa el MINSA). Sirve para calcular **incidencia por 100 mil habitantes**.

```csv
ubigeo,anio,poblacion
200101,2023,155000
```

---

## Armar el panel y correr todo

```bash
python -m src.descargar_datos               # clima + ONI
python -m src.pipeline --departamento PIURA # panel + backtest + pronóstico
```

Salida: `data/processed/panel.csv`, con columnas:
`ubigeo, distrito, provincia, departamento, lat, lon, anio, semana, fecha, casos, precip_mm, temp_c, hum_rel, oni, icen, e_index, c_index, poblacion`

## Checklist de calidad (hacerlo antes de modelar)

- [ ] ¿Los totales anuales coinciden con las salas situacionales del CDC?
- [ ] ¿Se ve el pico de 2023 y el de 2017 en el gráfico de casos?
- [ ] ¿Las semanas sin casos quedaron en 0 (no vacías)?
- [ ] ¿El clima tiene sentido? (más lluvia en verano en la costa norte)
- [ ] ¿Las últimas semanas tienen menos casos de lo esperado? Probablemente es **retraso de notificación**: los casos recientes siguen llegando. Por eso el modelo usa `RETRASO_NOTIFICACION`.
- [ ] **No suban archivos de más de 100 MB a GitHub.** `data/raw/` está en `.gitignore`; suban solo los scripts.

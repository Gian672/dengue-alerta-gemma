# Mapa del proyecto Vigía Dengue: de dónde sale cada cosa, paso a paso

Este documento cuenta **todo** el proyecto en orden: qué problema elegimos, qué se instaló, de dónde salió cada dato, qué hace cada parte del programa, cómo se validó, qué errores encontramos y cómo se subió el repositorio. Cada cifra indica el archivo del que sale, para que cualquiera la pueda verificar.

> Equipo Quantchetones · DevFest Lima 2026 · Tracks: IA para Impacto Social, Agentes de IA, IA Local · Repositorio: `Gian672/dengue-alerta-gemma` (privado por ahora).

---

## 1. El mapa en una imagen

```mermaid
flowchart LR
    subgraph FUENTES["1 · Datos abiertos (data/raw)"]
        A1["CDC-MINSA<br/>casos de dengue 2000-2025"]
        A2["juaneladio/peru-geojson<br/>límites distritales INEI 2007"]
        A3["NASA POWER<br/>lluvia, temperatura, humedad"]
        A4["NOAA CPC<br/>ONI"]
        A5["IGP<br/>ICEN e índices E y C"]
    end
    A2 --> S1["distritos_desde_shapefile.py<br/>65 distritos + centroides"]
    S1 --> S2["descargar_datos.py<br/>clima por centroide + ONI"]
    A3 --> S2
    A4 --> S2
    A1 --> S3["procesar.py<br/>panel semana × distrito"]
    S1 --> S3
    S2 --> S3
    A5 --> S3
    S3 --> S4["features.py<br/>variables sin mirar el futuro"]
    S4 --> S5["modelo.py<br/>ensamble de cuantiles + P(brote)<br/>backtest walk-forward 2003-2025"]
    S5 --> S6["calibracion.py<br/>rango 80% y 50% calibrado"]
    S4 --> B1["benchmark_sarima.py<br/>SARIMA y SARIMAX"]
    S5 --> B2["ablacion.py<br/>con y sin clima"]
    S6 --> T1["optimizacion.py<br/>brigadas"]
    S6 --> T2["montecarlo.py<br/>camas y UCI"]
    S6 --> T3["herramientas.py"]
    T1 --> T3
    T2 --> T3
    T3 --> G["agente.py<br/>Gemma 4 local (Ollama)"]
    S6 --> D["app/dashboard.py<br/>Streamlit"]
    G --> D
    B1 --> D
    B2 --> D
```

**En una frase:** con datos abiertos armamos una tabla de 65 distritos de Piura × semanas (2000–2025); un modelo de machine learning pronostica los casos de las próximas 4 semanas con un rango y la probabilidad de brote; ese pronóstico alimenta el reparto de brigadas, un Monte Carlo de camas y un agente Gemma que corre en la laptop; todo se ve en un dashboard.

---

## 2. Cómo se construyó, en orden

| Paso | Qué se hizo | Resultado |
|---|---|---|
| 0 | **Elección del problema.** Se compararon ideas para los tracks (dengue vs. obras públicas, entre otras). Se eligió dengue por ser el más cuantificable: hay casos semanales por distrito y un desenlace medible. | Proyecto "Vigía Dengue" |
| 1 | **Instalación** en la laptop: Python 3, VS Code, Ollama y los modelos Gemma 4 `gemma4:e4b` y `gemma4:e2b`; librerías con `python -m pip install -r requirements.txt`. | Entorno listo |
| 2 | **Prueba de punta a punta con datos sintéticos** (`python -m src.pipeline --sintetico`) para comprobar que todo el flujo corre antes de tener datos reales. | Pipeline funcionando |
| 3 | **Descarga de datos reales** (sección 3) y armado de la lista de 65 distritos de Piura con sus centroides. | `data/raw/` completo |
| 4 | **Panel semana × distrito** (`procesar.py`): casos confirmados y probables por semana epidemiológica, unidos al clima y a los índices de El Niño. | 88,205 filas, 65 distritos, 2000-01-02 a 2025-12-28 |
| 5 | **Modelo y backtest** (`modelo.py`). Primero un solo modelo de cuantiles; como los árboles no pueden proyectar brotes más grandes que los vistos, se agregó un segundo modelo que aprende la **tasa de crecimiento** y se promediaron (ensamble). El backtest se corrió por bloques de años porque una sola corrida superaba el tiempo máximo de la máquina. | 77,805 pronósticos fuera de muestra (2003–2025) |
| 6 | **Benchmarks**: persistencia y estacional (en `features.py`), SARIMA y SARIMAX (`benchmark_sarima.py`). | `reports/metricas.json`, `reports/benchmark_sarima.json` |
| 7 | **Ablación** (sin clima vs. con clima) e **importancia de variables** por permutación (año 2023). | `reports/ablacion.json`, `reports/importancia_variables.json` |
| 8 | **Monte Carlo de camas y UCI** con tasas de severidad calculadas del mismo CSV del CDC. | `reports/tasas_severidad.json` |
| 9 | **Optimizador de brigadas** (reparto con rendimientos decrecientes). | `src/optimizacion.py` |
| 10 | **Agente Gemma**: Gemma lee la pregunta, elige herramientas, las herramientas calculan y Gemma redacta. Se midió la velocidad de e4b y e2b. | `reports/velocidad_gemma.json`: se eligió **e4b** |
| 11 | **Dashboard** en Streamlit con diseño propio y **modo replay** (pronóstico pasado vs. realidad). | `app/dashboard.py`, `.streamlit/config.toml` |
| 12 | **Documentación**: README, `docs/QUANT.md` (metodología), `docs/DATOS.md` (datos). | `docs/` |
| 13 | **Repositorio en GitHub**: se creó la cuenta `Gian672` y el repositorio privado `dengue-alerta-gemma`; los archivos se subieron por la web de GitHub. | Entregable en GitHub |
| 14 | **Revisión del rango** ("¿no es muy ancho?"): diagnóstico, **calibración conformal**, rango del 50% e **interval score** frente a intervalos ingenuos. Se corrigieron dos errores del dashboard (sección 7). | `src/calibracion.py`, `reports/calibracion.json` |
| 15 | **Gemma como componente principal** (reglas del hackathon): Gemma pasa a ser el coordinador del sistema. Nuevo **boletín semanal automático** (`src/boletin.py`): Gemma redacta el resumen para la DIRESA y, por distrito en alerta, una alerta técnica y un mensaje para la comunidad; un **verificador de cifras** comprueba que cada número exista en los datos de las herramientas. Pestaña nueva en el dashboard y licencia cambiada a **Apache 2.0**. | `src/boletin.py`, `reports/boletines/`, `LICENSE`, `NOTICE` |

---

## 3. Los datos: de dónde sale cada uno

Todos son **abiertos**. Los archivos pesados no se suben a GitHub (están en `.gitignore`); se suben solo los pequeños que no se pueden regenerar con un script.

| Archivo en `data/raw/` | Fuente y enlace | Qué contiene | Cómo se obtuvo | ¿En GitHub? |
|---|---|---|---|---|
| `datos_abiertos_vigilancia_dengue_2000_2025_0.csv` (118 MB) | CDC-MINSA, Plataforma Nacional de Datos Abiertos: `https://www.datosabiertos.gob.pe/sites/default/files/datos_abiertos_vigilancia_dengue_2000_2025_0.csv` | Una fila por caso notificado en todo el Perú: departamento, provincia, distrito, año, semana, diagnóstico, tipo de diagnóstico (C = confirmado, P = probable), ubigeo, edad, sexo. **1,065,274 filas** (955,112 C y 110,162 P). | Descarga manual desde el enlace (sin `www.` el sitio daba error de DNS) | No (pesa más de 100 MB) |
| `peru_distrital_simple.geojson` | Repositorio `juaneladio/peru-geojson` en GitHub (límites distritales del INEI, 2007) | Polígonos de los distritos del Perú | Descarga manual | No |
| `distritos.csv` | Generado por `src/distritos_desde_shapefile.py` desde el GeoJSON | 65 distritos de Piura: ubigeo, nombre, provincia, latitud y longitud del centroide (calculado en proyección UTM 18S) | Script + 2 ajustes manuales (abajo) | **Sí** |
| `clima_nasa_power.csv` | NASA POWER, API diaria por punto: `https://power.larc.nasa.gov/api/temporal/daily/point` | Lluvia (`PRECTOTCORR`), temperatura media (`T2M`) y humedad relativa (`RH2M`) diarias en el centroide de cada distrito, 2000-01-01 a 2025-12-31 | `python -m src.descargar_datos --inicio 2000-01-01 --fin 2025-12-31` (corrido en la laptop) | No (se regenera) |
| `oni.csv` | NOAA Climate Prediction Center: `https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt` | ONI mensual (El Niño en el Pacífico central), 1950 a octubre de 2026 | El mismo script `descargar_datos.py` | No (se regenera) |
| `icen.txt` → `icen.csv` | IGP (Instituto Geofísico del Perú), descargado de su web | ICEN mensual (El Niño costero, región Niño 1+2) con climatología 1991–2020, calculado con ERSSTv5 en tiempo real. **Su propio encabezado aclara que no es el ICEN oficial**; el oficial está en `http://met.igp.gob.pe/datos/ICEN.txt`. Último dato: agosto de 2026 (3.64). | Descarga manual; `procesar.py` lo convierte a CSV | `icen.txt` **sí** |
| `indices_ec.txt` → `indices_ec.csv` | IGP, descargado de su web | Índices E (Pacífico oriental) y C (central) mensuales calculados con ERSSTv5 según Takahashi et al. (2011), desde 1854 hasta noviembre de 2026 | Descarga manual; `procesar.py` lo convierte a CSV | `indices_ec.txt` **sí** |

**Ajustes manuales declarados:**
- **Veintiséis de Octubre** (ubigeo 200115, creado en 2013) no existe en el mapa de 2007: se agregó con coordenadas aproximadas (−5.18, −80.68).
- **Bellavista** (Sullana, 200602) no tenía geometría en el mapa: se le asignaron coordenadas junto a Sullana y el clima de Sullana.
- Hay **dos distritos llamados Salitral** (en Morropón y en Sullana); en las tablas se distinguen como "distrito (provincia)".
- **Población:** no se cargó un archivo de población, así que las variables de tamaño e incidencia quedan vacías y no aportan (importancia 0%).

**Comprobaciones hechas sobre los datos** (calculadas directamente del CSV):
- Piura, confirmados + probables: **44,275** casos en 2017 y **79,304** en 2023; **239,078** en total entre 2000 y 2025.
- El panel suma **239,074** casos: 4 casos del CSV no quedaron asignados a ninguno de los 65 distritos.
- Clima, ONI, ICEN e índices E y C no tienen vacíos en el panel.

---

## 4. El programa, archivo por archivo

| Archivo | Qué hace | Entra | Sale |
|---|---|---|---|
| `src/config.py` | Todos los parámetros: horizonte (4 semanas), retraso de notificación (1 semana), cuantiles, definición de brote, costos de la alerta, modelo Gemma | – | – |
| `src/distritos_desde_shapefile.py` | Calcula el centroide de cada distrito del departamento elegido | GeoJSON | `distritos.csv` |
| `src/descargar_datos.py` | Descarga el clima de NASA POWER por centroide y el ONI de NOAA | `distritos.csv` | `clima_nasa_power.csv`, `oni.csv` |
| `src/procesar.py` | Lee el CSV del CDC (acepta varios nombres de columna), deja solo casos C y P del departamento, cuenta casos por distrito y semana epidemiológica (librería `epiweeks`), rellena con 0 las semanas sin casos, une clima semanal y El Niño mensual, convierte los archivos del IGP | `data/raw/*` | `data/processed/panel.csv` |
| `src/features.py` | Crea las variables **usando solo lo que se sabría en la semana t** (los casos se conocen con 1 semana de retraso) y el objetivo: casos de las semanas t+1 a t+4. También los benchmarks de persistencia y estacional | panel | tabla de modelado |
| `src/modelo.py` | Entrena el **ensamble de cuantiles** (p10, p50, p90; modelos "nivel" y "crecimiento") con `HistGradientBoosting` de scikit-learn y un **clasificador de brote**; hace el **backtest walk-forward con purga** año por año; calcula métricas y el pronóstico actual | tabla de modelado | `predicciones_backtest.csv`, `pronostico_actual.csv`, `reports/metricas.json`, `docs/backtest.png` |
| `src/calibracion.py` | **Calibra el rango** con conformal prediction (solo con años previos), agrega el rango del 50% y compara con intervalos ingenuos usando el interval score | predicciones | las mismas predicciones con el rango calibrado, `reports/calibracion.json`, `docs/intervalos_vs_ingenuos.png` |
| `src/benchmark_sarima.py` | SARIMA (ARIMA(1,0,1) + Fourier K=2 sobre log(1+casos)) y SARIMAX (más lluvia e ICEN rezagados) por provincia, en años con brote | panel | `reports/benchmark_sarima.json` |
| `src/ablacion.py` | Con `--regenerar` repite el backtest sin clima y compara métricas | panel y `metricas.json` | `reports/metricas_sin_clima.json`, `reports/ablacion.json` |
| `src/diagnosticos.py` | Calcula la importancia por permutación, revisa 2017 y 2023 y compara el ensamble con sus componentes | panel y backtest calibrado | `reports/importancia_variables.json`, `reports/pico_2017.json`, `reports/replay_2023.json`, `reports/ensamble.json` |
| `src/montecarlo.py` | 10,000 escenarios: casos (de los cuantiles) × tasa de hospitalización y UCI (del CDC) × días de estancia → camas en la semana pico y probabilidad de superar la capacidad | pronóstico | dict de resultados; `--calibrar` crea `reports/tasas_severidad.json` |
| `src/optimizacion.py` | Reparte N brigadas donde evitan más casos (cada brigada evita 15% de los casos restantes: supuesto) | pronóstico | plan de brigadas |
| `src/herramientas.py` | Las funciones que Gemma puede usar: ranking de riesgo, detalle de distrito, plan de brigadas, recursos hospitalarios, desempeño del modelo; también el modo replay | todo lo anterior | JSON para Gemma |
| `src/agente.py` | Gemma 4 vía Ollama: (1) planifica qué herramientas usar (en JSON), (2) Python las ejecuta, (3) Gemma redacta la respuesta en español **solo con las cifras de las herramientas** | pregunta | respuesta + herramientas usadas |
| `src/boletin.py` | Gemma redacta el boletín semanal (resumen regional + alerta técnica + mensaje a la comunidad por distrito) y el verificador revisa que cada cifra exista en los datos de las herramientas | pronóstico + herramientas | `reports/boletines/boletin_<semana>.md` y `.json` |
| `src/medir_gemma.py` | Mide la velocidad de e4b y e2b | – | `reports/velocidad_gemma.json` |
| `src/pipeline.py` | Corre en orden: datos → variables → backtest → pronóstico actual → calibración | – | todo lo de `data/processed` y `reports` |
| `src/datos_sinteticos.py` | Datos **inventados** solo para probar que el código corre | – | panel de prueba |
| `app/dashboard.py` | Streamlit: mapa de riesgo, plan de brigadas, Monte Carlo, backtest, chat con Gemma y modo replay | archivos de `data/processed` y `reports` | página en `localhost:8501` |

---

## 5. El modelo explicado en 8 pasos

1. **Qué se pronostica:** la suma de casos de las próximas 4 semanas en cada distrito, como un **rango** (p10, p25, p50, p75, p90), y la **probabilidad de brote** (superar el percentil 90 de la historia del distrito, con mínimo 5 casos).
2. **Con qué variables:** casos recientes (rezagos y promedios), mismo periodo del año pasado, lluvia, temperatura y humedad hasta la semana t, El Niño (ICEN, ONI, E, C, con rezagos) y la época del año (términos de Fourier).
3. **Sin hacer trampa:** cada pronóstico usa solo información disponible en ese momento, respetando el retraso de notificación.
4. **Ensamble:** se promedian un modelo que aprende el **nivel** de casos y otro que aprende la **tasa de crecimiento**, porque el segundo proyecta mejor brotes récord.
5. **Backtest walk-forward con purga (2003–2025):** para evaluar cada año, el modelo se entrena solo con años anteriores y se quitan las semanas que "miran" dentro del año evaluado.
6. **Benchmarks:** persistencia ("seguirá igual"), estacional ("como el año pasado"), SARIMA y SARIMAX.
7. **Alerta por costos:** se alerta si P(brote) ≥ 20%, umbral que sale de suponer que no alertar un brote cuesta 4 veces más que una falsa alarma (regla de Bayes).
8. **Calibración del rango:** conformal prediction por niveles, solo con años previos, para que el rango del 80% cubra de verdad cerca del 80% en las semanas con brote.

Detalle y fórmulas en [QUANT.md](QUANT.md).

---

## 6. Resultados y de dónde sale cada número

| Resultado | Valor | Archivo |
|---|---|---|
| Mejora del error frente a persistencia / estacional | 33% / 63% | `reports/metricas.json` |
| Mejora frente a SARIMA / SARIMAX (provincia, años con brote) | 7.6% / 8.0% (MAE 122.4 vs. 132.4 y 133.1) | `reports/benchmark_sarima.json` |
| AUC de detección de brotes | 0.95 | `reports/metricas.json` |
| Precisión de las alertas | 77.5% (22.5 falsas alarmas de cada 100) | `reports/metricas.json` |
| Brotes detectados (recall) | 57% | `reports/metricas.json` |
| Replay 05/03/2023 | Mediana 2,587, p90 calibrado 7,247 (original 5,353), real 4,831. Alertas en 18 de 28 distritos con brote. Cobertura del top 10 por casos reales de 9 de 10 (5 sin calibrar). | `reports/replay_2023.json` |
| Alerta a tiempo (las 4 semanas pronosticadas incluyen el inicio del primer brote) | 2023, 4 de 49 (mediana 3 semanas) · 2026, 15 de 44 (mediana 4 semanas) | [Backtest](../reports/metricas.json) y [validación](../reports/validacion_2026.json) |
| Cobertura real del rango 80% en semanas con ≥10 casos | 75% calibrado (61% sin calibrar) | `reports/calibracion.json` |
| Interval score (menor = mejor), semanas con ≥10 casos | 419.8 calibrado, 461.2 original, 596.3 persistencia ingenua, 1,078.1 climatología | `reports/calibracion.json` |
| Aporte del clima (ablación) | MAE 7.26 → 6.86 (−5.6%), precisión 69.4% → 77.5%, recall 67.4% → 57.1%, AUC 0.952 → 0.948 | `reports/ablacion.json` |
| Qué explica las alertas en 2023 | casos recientes 74.5%; temperatura y humedad 11.1%; época del año 6.3%; El Niño 4.5%; lluvia 3.5% | `reports/importancia_variables.json` |
| Tasas de severidad (Piura 2012–2025) | 12.3% con signos de alarma; 0.32% grave | `reports/tasas_severidad.json` |
| Velocidad de Gemma (respuesta promedio) | e4b 25.8 s; e2b 16.0 s → se usa e4b | `reports/velocidad_gemma.json` |

---

## 7. Errores encontrados y cómo se corrigieron

| Problema | Solución |
|---|---|
| `pip` no reconocido y "Python was not found" en VS Code | Usar `python -m pip` y reiniciar VS Code para que tome el PATH nuevo |
| El sitio de datos abiertos daba error de DNS | Usar la dirección con `www.` |
| Veintiséis de Octubre no aparecía en el mapa; Bellavista sin coordenadas | Agregados a mano (sección 3) |
| Dos distritos llamados Salitral rompían el plan de brigadas | Etiquetas "distrito (provincia)" |
| El backtest completo superaba el tiempo máximo de la máquina | Correrlo por bloques de años y unir |
| Los árboles no proyectan brotes récord | Ensamble con el modelo de crecimiento |
| SARIMA estacional con periodo 52 era impráctico | ARIMA + términos de Fourier (regresión armónica dinámica), declarado así |
| Gemma mostraba nombres internos de funciones y respuestas largas | Ajustes al prompt y límite de longitud |
| La cobertura de 89% estaba inflada por semanas con 0 casos | Medirla en semanas con ≥10 casos y **calibrar el rango** |
| El dashboard redondeaba la probabilidad de brote (6% salía como 10%; 96% como 100%; 32% como 0%) | Redondear solo las columnas de casos |
| En Windows los textos con tilde de los reportes salían mal ("detecciÃ³n") | Leer y escribir todos los JSON en UTF-8 |

---

## 8. El repositorio en GitHub

- **Cuenta:** `Gian672` (creada el 9 de diciembre de 2026). **Repositorio:** `dengue-alerta-gemma`, **privado** hasta confirmar con los organizadores si se puede llevar código avanzado.
- **Cómo se subió:** desde la web de GitHub ("Upload files"), sin instalar Git. GitHub no sube por arrastre los archivos que empiezan con punto, así que `.gitignore` y `.streamlit/config.toml` se crearon con el editor web.
- **Qué no se sube y por qué:** el CSV del CDC (118 MB, supera el límite de 100 MB de GitHub), el clima y el ONI (se regeneran con `descargar_datos.py`) y todo `data/processed/` (se regenera con el pipeline).

---

## 9. Cómo reproducir todo desde cero

```bash
python -m pip install -r requirements.txt
ollama pull gemma4:e4b

# 1) Datos (poner en data/raw: el CSV del CDC, el GeoJSON, icen.txt e indices_ec.txt)
python -m src.distritos_desde_shapefile --departamento PIURA
python -m src.descargar_datos --inicio 2000-01-01 --fin 2025-12-31

# 2) Panel, backtest, pronóstico y calibración
python -m src.pipeline --departamento PIURA

# 3) Extras
python -m src.benchmark_sarima --anios 2010,2015,2016,2017,2021,2022,2023,2024
python -m src.validacion_2026
python -m src.estadistica
python -m src.montecarlo --calibrar
python -m src.medir_gemma

# 4) Dashboard
python -m streamlit run app/dashboard.py

# 5) Boletín semanal escrito por Gemma
python -m src.boletin --replay 2023-03-05
```

**Cómo reproducir la ablación y la importancia de variables**

Con el panel y el backtest calibrado de Piura del paso 2, ejecuta desde la raíz del repositorio:

```bash
python -m src.ablacion --regenerar
python -m src.diagnosticos --ensamble
```

El primer comando repite el backtest sin meteorología local ni índices de El Niño, guarda `reports/metricas_sin_clima.json` y lo compara con `reports/metricas.json` en `reports/ablacion.json`. El segundo genera `reports/importancia_variables.json`, `reports/replay_2023.json` y `reports/pico_2017.json`. La opción `--ensamble` añade `reports/ensamble.json` y requiere reentrenar todos los años. Ninguno sobrescribe el backtest.

---

## 10. Limitaciones

- El archivo histórico abierto del CDC termina en diciembre de 2025. El pronóstico operativo incorpora los casos de 2026 de la sala situacional del CDC mediante `src.actualizar`. Para la demo se usa el **replay de 2023**.
- **2017 sigue subestimado** (6,580 casos pronosticados el 09/04 frente a 18,939 reales en las 4 semanas siguientes, según `reports/pico_2017.json`).
- A 4 semanas y por distrito, la incertidumbre de un brote es grande: el ancho relativo mediano del rango calibrado del 80% es 3.13 en semanas con al menos 10 casos. Angostarlo de verdad requiere pronosticar a 1–2 semanas o tener casos más recientes.
- La eficacia de las brigadas (15%), los días de estancia y el factor pico del Monte Carlo son **supuestos**.
- El ICEN usado es la versión en tiempo real del IGP, no el valor oficial.

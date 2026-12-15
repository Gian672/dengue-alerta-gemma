# 🦟 Vigía Dengue: alerta temprana de dengue con Gemma local

**Un agente Gemma local que le dice a la DIRESA qué distritos van a tener brote de dengue en las próximas 4 semanas, a dónde mandar sus brigadas y cuántas camas preparar, antes de que los hospitales se llenen.**

### 🌐 [Abrir la demo en línea](https://gian672.github.io/dengue-alerta-gemma/) (no hay que instalar nada)

👉 **https://gian672.github.io/dengue-alerta-gemma/**: mapa de Piura con los distritos en alerta, preguntas a Gemma, boletín, plan de brigadas y camas. Notebook reproducible en Kaggle: https://www.kaggle.com/code/gianmarcofelix/vigia-dengue-alerta-temprana-con-gemma

DevFest Lima 2026 · Tracks **IA para Impacto Social** · **Agentes de IA** · **IA Local** · Equipo **Quantchetones**
ODS 3 (Salud y bienestar) · ODS 13 (Acción por el clima) · ODS 6 (Agua limpia)

---

## El problema

- En **2023**, solo en **Piura**, se registraron **79,304 casos** de dengue (confirmados y probables, datos abiertos del CDC-MINSA). En **2017**, otros **44,275**. Los dos años coinciden con un **El Niño Costero**.
- La respuesta suele ser **reactiva**: se actúa cuando la curva ya subió.
- Las acciones que funcionan (eliminar criaderos, control larvario, preparar unidades febriles) sirven **antes** del pico. Llegar semanas antes cambia el resultado.

## La solución: un agente Gemma que coordina todo

**Gemma es el cerebro del sistema; los modelos cuantitativos son sus herramientas.** El funcionario de salud le habla a Gemma en español; Gemma decide qué herramientas usar, las ejecuta, combina los resultados y produce el plan de acción y el boletín semanal. Las cifras salen siempre de las herramientas, y un verificador comprueba que Gemma no invente ninguna.

```mermaid
flowchart TD
    U["Funcionario de la DIRESA<br/>pregunta en español"] --> G{{"Agente Gemma 4 · 100% local (Ollama)<br/>planifica → llama herramientas → redacta"}}
    G -->|tool calling| T1["Pronóstico probabilístico<br/>casos p10–p90 + P(brote)"]
    G -->|tool calling| T2["Optimizador de brigadas"]
    G -->|tool calling| T3["Monte Carlo de camas<br/>y camas UCI"]
    G -->|tool calling| T4["Desempeño del modelo<br/>(backtest)"]
    T1 & T2 & T3 & T4 --> G
    G --> O1["Respuesta y plan de acción (chat)"]
    G --> O2["Boletín semanal automático:<br/>resumen DIRESA + alerta técnica +<br/>mensaje a la comunidad por distrito"]
    O1 & O2 --> V["Verificador de cifras:<br/>cada número debe existir en los datos"]
    D["Datos abiertos<br/>CDC-MINSA · NASA POWER · NOAA · IGP"] --> T1
```

1. **Agente Gemma 4 (corre 100% local con Ollama):** entiende la pregunta, **decide qué herramienta usar** (planificación en JSON), las ejecuta y redacta la respuesta usando solo sus resultados. Es el componente que convierte números en decisiones.
2. **Boletín semanal automático:** Gemma no solo conversa, **produce el entregable**: un resumen ejecutivo para la DIRESA y, por cada distrito en alerta, una alerta técnica para el centro de salud y un mensaje en lenguaje simple para la comunidad (WhatsApp, radio).
3. **Verificador de cifras:** revisa cada número que escribe Gemma contra los datos de las herramientas; si aparece uno que no salió del modelo, lo marca.
4. **Herramientas cuantitativas que usa Gemma:**
   - **Pronóstico probabilístico:** casos de las próximas 4 semanas por distrito, con rangos calibrados (50% y 80%) y probabilidad de brote.
   - **Optimizador:** reparte las brigadas donde evitan más casos.
   - **Monte Carlo:** 10,000 escenarios de camas y camas UCI, y probabilidad de superar la capacidad.

**Por qué Gemma local:** los datos de salud no salen del establecimiento, funciona con internet limitado o sin internet, y no hay costo por consulta. Un modelo abierto y pequeño como Gemma (e4b o e2b) corre en la laptop de un centro de salud.

## Resultados (datos reales de Piura)

Todo se evaluó con un **backtest walk-forward con purga, 2003–2025**: para pronosticar cada año, el modelo se entrena **solo con los años anteriores**, como si hubiera existido en ese momento.

![Backtest](docs/backtest.png)



## 🆕 Prueba con datos reales de 2026

Tomamos los casos de 2026 por distrito y semana que publica el CDC-MINSA (sala situacional diaria, Piura: **25,125 casos** al 11/12/2026, `data/raw/casos_2026_piura_sala_diaria.csv`) y evaluamos el modelo **congelado en 2025 y sin clima de 2026** (`python -m src.validacion_2026`).

| Resultado 2026 (fuera de muestra) | Valor |
|---|---|
| Distritos con brote que recibieron alerta | **34 de 44** |
| Distritos alertados sin brote | **0** |
| Precisión / recall de las alertas | 74% / 77% |
| AUC de la probabilidad de brote | 0.93 |
| Alerta a tiempo en **15 de 44** distritos con brote | mediana **4 semanas** |
| Conteo de casos vs. persistencia | **peor (−26%)**: el brote de fin de año fue atípico y la validación excluyó el clima de 2026 |

Una alerta cuenta a tiempo si las 4 semanas que pronostica incluyen el inicio del primer brote del distrito. La mediana se calcula solo entre los 15 distritos con aviso a tiempo. En el backtest de 2023 fueron **4 de 49**, con una mediana de **3 semanas**.

**Proyección del modelo congelado en 2025, sin clima de 2026 (SE 49-2026)** — 5,875 casos en las próximas 4 semanas (rango 80%: 2,574–11,590), 43 distritos en alerta.

El **pronóstico operativo vigente** se actualiza con los casos de 2026 y se publica en [reports/pronostico_operativo.json](reports/pronostico_operativo.json).

## 📐 Métodos estadísticos adicionales (`python -m src.estadistica`)

- **Prueba de Diebold-Mariano** (varianza HAC): en 2003–2025 la mejora frente a la persistencia es significativa (p < 0.001); en 2026 la persistencia gana (p = 0.01).
- **Bootstrap por bloques**: IC 95% de la mejora 2003–2025 = 19.5% a 46.8%.
- **Combinación de Bates-Granger** (pondera modelo y persistencia por su error reciente): mejora 24% en 2003–2025 y en 2026 la diferencia frente a la persistencia no es significativa (p = 0.19).
- **GLM binomial negativa** como benchmark clásico de conteos: el modelo ML lo supera en 74% (2003–2025).
- **Brier skill score** de la probabilidad de brote: 0.43 (2003–2025) y 0.46 (2026). El diagrama de confiabilidad muestra que el modelo **subestima** la probabilidad, por eso el umbral de 20% ya actúa como alerta temprana.

Costos y financiamiento: ver [docs/FINANCIAMIENTO.md](docs/FINANCIAMIENTO.md).

> **Auditoría (12/12/2026).** Corregimos tres fugas de información futura: la "lluvia normal" ahora usa solo años anteriores, los índices de El Niño (ONI, ICEN, E, C) se usan con ~9 semanas de rezago de publicación, y el pronóstico actual respeta el retraso de notificación igual que el backtest. Las cifras de esta página ya son las del modelo corregido; los reportes están en `reports/`.

### La prueba de fuego: el brote récord de 2023

Con un modelo entrenado **solo con datos hasta 2022**, el pronóstico del **5 de marzo de 2023** para las 4 semanas siguientes fue:

| | |
|---|---|
| Suma de medianas distritales | 2,587 |
| Suma de p90 distritales calibrados | 7,247 (sin calibrar: 5,353) |
| **Casos reales** | **4,831** (dentro del rango calibrado) |
| Distritos del top 10 con el valor real dentro de su rango 80% | **9 de 10** (5 de 10 sin calibrar) |
| **Distritos con brote real que fueron alertados** | **18 de 28** |

En Morropón hubo 149 casos y el p90 calibrado fue 144.57. El modelo subestimó el inicio del brote, aunque el total regional quedó dentro del rango calibrado. Ver `reports/replay_2023.json`.

### Métricas del backtest (2003–2025, fuera de muestra)

| Métrica | Valor |
|---|---|
| Mejora del error frente a la persistencia ("seguirá como las últimas semanas") | **33%** |
| Mejora frente al estacional ingenuo ("será como el año pasado") | **63%** |
| Mejora frente a **SARIMA** (años con brote, nivel provincia) | **7.6%** |
| Mejora frente a **SARIMAX** con clima (años con brote, nivel provincia) | **8.0%** |
| AUC para detectar brotes | **0.95** |
| Precisión de las alertas | **77.5%** (22.5 falsas alarmas de cada 100) |
| Cobertura real del rango 80% en semanas con ≥10 casos | **75%** con calibración conformal (61% sin calibrar) |
| Interval score frente al intervalo ingenuo de persistencia (menor = mejor) | **419.8 vs 596.3** (29.6% menor) |

### ¿El rango es "de 1 a un millón"? No: es más angosto que lo ingenuo

![Intervalos vs. ingenuos](docs/intervalos_vs_ingenuos.png)

El rango se evalúa con el **interval score** (Gneiting y Raftery, 2007): suma el ancho del rango y castiga cada caso que queda fuera, así que un rango gigante sale pésimo. En semanas con 10 o más casos (2008–2025), la mediana del ancho dividido por (p50 + 1) es **2.06** para el rango original, **3.13** para el calibrado y **3.74** para el de persistencia. Los dos primeros tienen mejor puntaje que el de persistencia (461.2 y 419.8 contra 596.3). Además se calibra con **conformal prediction** usando solo años anteriores, y se muestra un **rango central del 50%** (lo más probable). Detalle en `reports/calibracion.json` y en [docs/QUANT.md](docs/QUANT.md).

### Ablación: ¿cuánto aporta el clima?

| | Sin clima | Con clima + El Niño |
|---|---|---|
| Error medio por distrito | 7.26 | **6.86** (−5.6%) |
| Mejora frente a la persistencia | 29% | **33%** |
| Precisión de las alertas | 69.4% | **77.5%** |
| Brotes detectados (recall) | **67.4%** | 57.1% |
| AUC de detección | **0.952** | 0.948 |

Con el umbral del 20%, el clima y los índices de El Niño reducen el error medio y aumentan la precisión. A cambio, se detecta una proporción menor de brotes y el AUC baja ligeramente. Ver `reports/ablacion.json`.

**Modo replay:** en el dashboard se elige una semana pasada y se compara lo que el sistema habría dicho con lo que realmente ocurrió.

## Cómo ejecutarlo

Requisitos: Python 3.10+ y [Ollama](https://ollama.com).

```bash
git clone <url-del-repo> && cd dengue-alerta-gemma
python -m pip install -r requirements.txt

# Gemma local
ollama pull gemma4:e2b   # modelo por defecto (GEMMA_MODEL); e4b también sirve

# Prueba rápida con datos sintéticos (no son reales)
python -m src.pipeline --sintetico

# Datos reales (ver docs/DATOS.md para los archivos a descargar)
python -m src.distritos_desde_shapefile --departamento PIURA
python -m src.descargar_datos --inicio 2000-01-01 --fin 2025-12-31
python -m src.descargar_datos --clima-2026   # clima NASA 2026 para el pronóstico de hoy
python -m src.pipeline --departamento PIURA  # incluye src.actualizar: casos + clima 2026
python -m src.validacion_2026
python -m src.estadistica
python -m src.ablacion --regenerar
python -m src.diagnosticos --ensamble
python -m src.benchmark_sarima --anios 2010,2015,2016,2017,2021,2022,2023,2024          # SARIMA y SARIMAX
python -m src.montecarlo --calibrar     # tasas de severidad desde el CSV del CDC
python -m src.calibracion               # (ya lo corre el pipeline) rangos calibrados 80% y 50%
python -m src.actualizar                # (ya lo corre el pipeline) pronóstico de hoy con casos y clima 2026; ver data/raw/README.md para actualizar cada semana

# Dashboard
python -m streamlit run app/dashboard.py

# Agente por línea de comandos
python -m src.agente "Tengo 12 brigadas, ¿dónde las mando esta semana?"

# Boletín semanal redactado por Gemma (con verificador de cifras)
python -m src.boletin --replay 2023-03-05   # demo: como si fuera esa semana
python -m src.boletin --top 5 --brigadas 15 # pronóstico actual
```

## Estructura

```
├── src/
│   ├── config.py                    parámetros (horizonte, umbrales, costos, modelo Gemma)
│   ├── descargar_datos.py           NASA POWER (clima) + NOAA (ONI)
│   ├── distritos_desde_shapefile.py centroides de distritos desde el mapa
│   ├── procesar.py                  casos individuales → panel semana × distrito (+ ICEN, índices E y C)
│   ├── features.py                  variables sin look-ahead (respeta el retraso de notificación)
│   ├── modelo.py                    ensamble de cuantiles + P(brote) + backtest walk-forward con purga
│   ├── benchmark_sarima.py          SARIMA y SARIMAX (benchmark econométrico)
│   ├── calibracion.py               calibración conformal del rango (80% y 50%) + interval score
│   ├── ablacion.py                  con y sin clima
│   ├── montecarlo.py                camas y camas UCI (10,000 escenarios)
│   ├── optimizacion.py              asignación óptima de brigadas
│   ├── herramientas.py              funciones que Gemma puede llamar
│   ├── agente.py                    agente Gemma vía Ollama (planifica y llama herramientas)
│   ├── boletin.py                   boletín semanal escrito por Gemma + verificador de cifras
│   ├── datos_sinteticos.py          datos de prueba (NO son reales)
│   └── pipeline.py                  corre todo
├── app/dashboard.py                 Streamlit: agente Gemma, boletín, mapa, brigadas, recursos, backtest
├── docs/  MAPA.md (todo el proyecto paso a paso) · DATOS.md · QUANT.md · gráficos
├── reports/                         métricas, benchmark, ablación, tasas de severidad
└── data/                            (no se sube: está en .gitignore)
```

## Datos y fuentes (todos abiertos)

| Dato | Fuente |
|---|---|
| Casos de dengue 2000–2025 (confirmados y probables) | CDC-MINSA, Plataforma Nacional de Datos Abiertos: "Vigilancia Epidemiológica de dengue" |
| Tasas de severidad (12.3% con signos de alarma, 0.32% grave) | Calculadas del mismo CSV del CDC, Piura 2012–2025 |
| Límites distritales | GeoJSON de [juaneladio/peru-geojson](https://github.com/juaneladio/peru-geojson) (INEI-2007) |
| Lluvia, temperatura y humedad diarias | NASA POWER |
| ONI (El Niño, Pacífico central) | NOAA Climate Prediction Center |
| ICEN (El Niño costero, climatología 1991-2020) | IGP (Instituto Geofísico del Perú) |
| Índices E y C | IGP, según Takahashi et al. (2011) |

**Ajustes manuales declarados:**
- **Veintiséis de Octubre** (creado en 2013) no figura en el mapa de 2007: se agregó con coordenadas aproximadas.
- **Bellavista (Sullana)** no tiene geometría en el mapa: se usó el clima de Sullana, su distrito vecino.

Detalle en [docs/DATOS.md](docs/DATOS.md). **Mapa completo del proyecto (fuentes, pasos, decisiones): [docs/MAPA.md](docs/MAPA.md).**

## Metodología quant

- **Pronóstico probabilístico** por cuantiles (10%, 50%, 90%) con gradient boosting.
- **Ensamble** de dos modelos: uno aprende el *nivel* de casos y otro la *tasa de crecimiento*. Los árboles no pueden proyectar valores mayores a los vistos; el modelo de crecimiento sí, y ayuda en brotes récord.
- **Estacionalidad** con términos de Fourier y rezago de 52 semanas; **El Niño** como variable exógena (ICEN, ONI, índices E y C) con rezagos con sentido biológico.
- **Backtest walk-forward con purga**, retraso de notificación y **cuatro benchmarks** (persistencia, estacional, SARIMA, SARIMAX).
- **Calibración conformal del rango** (CQR por niveles, solo con años previos) y evaluación con **interval score** frente a intervalos ingenuos.
- **Umbral de alerta por costos** (regla de Bayes) y **asignación de brigadas** tipo portafolio.
- **Monte Carlo** para traducir casos en camas, con la incertidumbre propagada.

Explicado en [docs/QUANT.md](docs/QUANT.md).

## Limitaciones (dicho con honestidad)

- **2017 sigue subestimado:** en el pico real, el pronóstico del 09/04 fue de 6,580 casos en 4 semanas frente a 18,939 observados (`reports/pico_2017.json`). Fue un Niño Costero rápido y sin precedentes en los datos de entrenamiento.
- Con el clima, el modelo es **más preciso pero más conservador**: detecta el 57.1% de los brotes. Bajar el umbral de alerta da más detecciones y más falsas alarmas.
- Una alerta solo sirve si alguien actúa: el impacto depende de que la DIRESA tenga recursos.
- La notificación de casos llega con retraso.
- La eficacia de las brigadas (15%), los días de estancia y el factor pico del Monte Carlo son **supuestos** a calibrar con expertos.
- El archivo abierto llega hasta 2025. El pronóstico que usan Gemma, el boletín y el dashboard se actualiza con los casos 2026 de la sala situacional del CDC (`python -m src.actualizar`, ya incluido en el pipeline): el modelo se reentrena con 2026 y con el clima NASA 2026 (`data/raw/clima_nasa_power_2026.csv`, bajado con `python -m src.descargar_datos --clima-2026`; si falta el archivo o la cobertura es insuficiente, se entrena sin las variables de clima). En las semanas de 2026 ya conocidas el modelo reentrenado con clima fue algo mejor que sin clima, pero no le ganó a la persistencia en el conteo regional y subestimó la subida de fin de año.
- A 4 semanas y por distrito, la incertidumbre real de un brote es grande: el ancho relativo mediano del rango calibrado del 80% es 3.13 en semanas con al menos 10 casos. Angostarlo de verdad requiere pronosticar a 1–2 semanas o tener casos más recientes.

## Trabajo futuro

Conexión con los reportes semanales del CDC para pronosticar en tiempo real, validación con una DIRESA, alertas por WhatsApp, mensajes en quechua y extensión a Tumbes, Lambayeque y Loreto.

## Equipo: Quantchetones

<!-- Reparto sugerido: ajústenlo a lo que cada uno hizo de verdad -->

| Integrante | Rol |
|---|---|
| Gianmarco | Modelo quant y backtest |
| Alexander | Datos: descarga, limpieza y panel |
| Andree | Agente Gemma y prompts |
| Benjamin | Ingeniería del dashboard: app en Streamlit, mapa geoespacial de riesgo por distrito (GeoPandas / Leaflet) y despliegue de la demo web |

## Licencia

Apache License 2.0 (ver [LICENSE](LICENSE)).

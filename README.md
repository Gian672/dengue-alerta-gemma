# 🦟 Vigía Dengue: alerta temprana de dengue con Gemma local

**Le dice a la DIRESA qué distritos van a tener brote de dengue en las próximas 4 semanas, a dónde mandar sus brigadas y cuántas camas preparar, antes de que los hospitales se llenen.**

DevFest Lima 2026 · Tracks **IA para Impacto Social** · **Agentes de IA** · **IA Local** · Equipo **Quant Squad**
ODS 3 (Salud y bienestar) · ODS 13 (Acción por el clima) · ODS 6 (Agua limpia)

---

## El problema

- En **2023**, solo en **Piura**, se registraron **79,304 casos** de dengue (confirmados y probables, datos abiertos del CDC-MINSA). En **2017**, otros **44,275**. Los dos años coinciden con un **El Niño Costero**.
- La respuesta suele ser **reactiva**: se actúa cuando la curva ya subió.
- Las acciones que funcionan (eliminar criaderos, control larvario, preparar unidades febriles) sirven **antes** del pico. Llegar semanas antes cambia el resultado.

## La solución

```mermaid
flowchart TD
    A["Datos abiertos<br/>CDC-MINSA · NASA POWER · NOAA · IGP"] --> B["Panel semana × distrito<br/>(65 distritos de Piura, 2000–2025)"]
    B --> C["Modelo quant<br/>ensamble de cuantiles + probabilidad de brote"]
    C --> D["Optimizador de brigadas"]
    C --> M["Monte Carlo<br/>camas y camas UCI"]
    C --> E{{"Gemma local<br/>agente con herramientas"}}
    D --> E
    M --> E
    E --> F["Dashboard: mapa de riesgo, brigadas,<br/>recursos, backtest, chat"]
```

1. **Modelo quant (el motor):** pronostica los casos de las próximas 4 semanas por distrito, con un rango de confianza del 80% y la probabilidad de brote.
2. **Optimizador:** reparte las brigadas disponibles donde evitan más casos.
3. **Monte Carlo:** simula 10,000 escenarios para estimar camas y camas UCI necesarias, y la probabilidad de superar la capacidad.
4. **Gemma 4 (corre 100% local con Ollama):** entiende la pregunta del funcionario, decide qué herramienta usar y responde con un plan de acción. **Gemma no inventa cifras**: todos los números salen del modelo.

Por qué Gemma local: los datos de salud no salen del establecimiento, funciona con internet limitado y no hay costo por consulta.

## Resultados (datos reales de Piura)

Todo se evaluó con un **backtest walk-forward con purga, 2003–2025**: para pronosticar cada año, el modelo se entrena **solo con los años anteriores**, como si hubiera existido en ese momento.

![Backtest](docs/backtest.png)

### La prueba de fuego: el brote récord de 2023

Con un modelo entrenado **solo con datos hasta 2022**, el pronóstico del **5 de marzo de 2023** para las 4 semanas siguientes fue:

| | |
|---|---|
| Casos pronosticados (mediana) | 3,311 |
| Escenario pesimista (p90, rango calibrado) | 8,714 (sin calibrar: 6,455) |
| **Casos reales** | **4,831** (dentro del rango) |
| Distritos del top 10 con el valor real dentro de su rango 80% | **10 de 10** |
| **Distritos con brote real que fueron alertados** | **24 de 28** |

### Métricas del backtest (2003–2025, fuera de muestra)

| Métrica | Valor |
|---|---|
| Mejora del error frente a la persistencia ("seguirá como las últimas semanas") | **33%** |
| Mejora frente al estacional ingenuo ("será como el año pasado") | **63%** |
| Mejora frente a **SARIMA** (años con brote, nivel provincia) | **9%** |
| Mejora frente a **SARIMAX** con clima (años con brote, nivel provincia) | **9%** |
| AUC para detectar brotes | **0.95** |
| Precisión de las alertas | **78%** (22 falsas alarmas de cada 100) |
| Cobertura real del rango 80% en semanas con ≥10 casos | **74%** con calibración conformal (61% sin calibrar) |
| Interval score frente al intervalo ingenuo de persistencia (menor = mejor) | **446 vs 596** (25% mejor) |

### ¿El rango es "de 1 a un millón"? No: es más angosto que lo ingenuo

![Intervalos vs. ingenuos](docs/intervalos_vs_ingenuos.png)

El rango se evalúa con el **interval score** (Gneiting y Raftery, 2007): suma el ancho del rango y castiga cada caso que queda fuera, así que un rango gigante sale pésimo. En semanas con 10 o más casos (2008–2025), el rango original de Vigía Dengue mide **2.1 veces la mediana** y el calibrado **3.0 veces**, frente a **3.7 veces** del intervalo ingenuo de persistencia; los dos tienen mejor puntaje que el ingenuo (473 y 446 contra 596). Además se calibra con **conformal prediction** usando solo años anteriores, y se muestra un **rango central del 50%** (lo más probable). Detalle en `reports/calibracion.json` y en [docs/QUANT.md](docs/QUANT.md).

### Ablación: ¿cuánto aporta el clima?

| | Sin clima | Con clima + El Niño |
|---|---|---|
| Error medio por distrito | 7.40 | **6.91** (−6.6%) |
| Mejora frente a la persistencia | 28% | **33%** |
| Precisión de las alertas | 70% | **78%** |
| Brotes detectados (recall) | **68%** | 58% |

El SARIMAX con clima **no** mejoró frente al SARIMA sin clima, pero el modelo de machine learning sí: el efecto del clima es **no lineal** (lluvia + calor + El Niño se potencian), y un modelo lineal no lo captura.

**Modo replay:** en el dashboard se elige una semana pasada y se compara lo que el sistema habría dicho con lo que realmente ocurrió.

## Cómo ejecutarlo

Requisitos: Python 3.10+ y [Ollama](https://ollama.com).

```bash
git clone <url-del-repo> && cd dengue-alerta-gemma
python -m pip install -r requirements.txt

# Gemma local
ollama pull gemma4:e4b

# Prueba rápida con datos sintéticos (no son reales)
python -m src.pipeline --sintetico

# Datos reales (ver docs/DATOS.md para los archivos a descargar)
python -m src.distritos_desde_shapefile --departamento PIURA
python -m src.descargar_datos --inicio 2000-01-01 --fin 2025-12-31
python -m src.pipeline --departamento PIURA
python -m src.benchmark_sarima          # SARIMA y SARIMAX
python -m src.montecarlo --calibrar     # tasas de severidad desde el CSV del CDC
python -m src.calibracion               # (ya lo corre el pipeline) rangos calibrados 80% y 50%

# Dashboard
python -m streamlit run app/dashboard.py

# Agente por línea de comandos
python -m src.agente "Tengo 12 brigadas, ¿dónde las mando esta semana?"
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
│   ├── agente.py                    agente Gemma vía Ollama
│   ├── datos_sinteticos.py          datos de prueba (NO son reales)
│   └── pipeline.py                  corre todo
├── app/dashboard.py                 Streamlit: mapa, brigadas, recursos, backtest, chat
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

- **2017 sigue subestimado:** el pronóstico llegó a unos 7,400 casos en 4 semanas frente a casi 19,000 reales. Fue un Niño Costero rápido y sin precedentes en los datos de entrenamiento.
- Con el clima, el modelo es **más preciso pero más conservador**: detecta el 58% de los brotes. Bajar el umbral de alerta da más detecciones y más falsas alarmas.
- Una alerta solo sirve si alguien actúa: el impacto depende de que la DIRESA tenga recursos.
- La notificación de casos llega con retraso.
- La eficacia de las brigadas (15%), los días de estancia y el factor pico del Monte Carlo son **supuestos** a calibrar con expertos.
- El archivo abierto llega hasta 2025: el pronóstico "actual" parte de la última semana de 2025.
- A 4 semanas y por distrito, la incertidumbre real de un brote es grande: el rango calibrado del 80% mide unas 3 veces la mediana en semanas con brote. Angostarlo de verdad requiere pronosticar a 1–2 semanas o tener casos más recientes.

## Trabajo futuro

Conexión con los reportes semanales del CDC para pronosticar en tiempo real, validación con una DIRESA, alertas por WhatsApp, mensajes en quechua y extensión a Tumbes, Lambayeque y Loreto.

## Equipo: Quant Squad

<!-- Reparto sugerido: ajústenlo a lo que cada uno hizo de verdad -->

| Integrante | Rol |
|---|---|
| Gianmarco | Modelo quant y backtest |
| Alexander | Datos: descarga, limpieza y panel |
| Andree | Agente Gemma y prompts |
| Benjamin | Dashboard, demo y pitch |

## Licencia

MIT

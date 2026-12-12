# Metodología e interpretación de resultados

Este documento explica **qué hace el modelo, por qué está construido así y cómo interpretar cada resultado**. El objetivo no es solo pronosticar, sino **entender** qué impulsa los brotes de dengue en Piura y con cuánta confianza podemos anticiparlos.

Todos los números de este documento vienen del **backtest con datos reales de Piura (2003–2025)**, fuera de muestra.

---

## 0. La lógica general

El proyecto es un **sistema de pronóstico y decisión bajo incertidumbre**. Su estructura es la misma que la de un problema de finanzas cuantitativas:

| En el proyecto | Equivalente en finanzas |
|---|---|
| Pronosticar casos de las próximas 4 semanas | Pronosticar retornos o volatilidad |
| Intervalo del 80% (cuantiles 10–90) | Distribución de retornos |
| Probabilidad de brote | Probabilidad de que una señal funcione |
| Backtest walk-forward con purga | Backtest de una estrategia sin *look-ahead bias* |
| Benchmarks (persistencia, SARIMA) | Benchmark (índice de referencia) |
| Umbral de alerta elegido por costos | Regla de decisión según valor esperado |
| Repartir N brigadas entre distritos | Asignar capital entre activos |
| Camas en el escenario p90 (Monte Carlo) | Valor en riesgo (VaR) |

---

## 1. Qué se pronostica

- **Unidad:** distrito × semana epidemiológica (65 distritos de Piura).
- **Variable objetivo:** suma de casos (confirmados + probables) de las **próximas 4 semanas**.
- **Salida:** tres cuantiles (10%, 50%, 90%) y la **probabilidad de brote**.

**Cómo interpretarlo:** *"En Chulucanas, la mediana es de 393 casos, con un rango del 80% entre 125 y 938 (replay del 05/03/2023)"*. El rango no es un adorno: dice cuánta incertidumbre hay. Un rango ancho significa "el modelo no está seguro", y eso también es información útil para decidir.

---

## 2. Las variables y su sentido

| Grupo | Variables | Por qué se incluyen |
|---|---|---|
| **Casos recientes** | casos de las últimas 1, 2 y 4 semanas, promedios de 4, 8 y 12 semanas, tendencia | El dengue tiene **memoria**: cada persona infectada alimenta al zancudo, que infecta a más gente |
| **Estacionalidad** | seno y coseno de la semana (términos de **Fourier**), casos del mismo periodo del año anterior | El dengue sube cada verano. Fourier convierte el año en un círculo: diciembre y enero quedan como vecinos |
| **Lluvia** | lluvia de 4 y 8 semanas, **anomalía** frente a lo normal de esa época | El agua acumulada es donde se cría el zancudo |
| **Temperatura y humedad** | promedios de 4 semanas | El calor acelera el ciclo del zancudo y del virus |
| **El Niño** | **ICEN** (costero), **ONI** (Pacífico central), **índices E y C** del IGP, con rezago de ~2 meses | El Niño no es estacional: aparece cada 2 a 7 años. Entra como **variable exógena** |
| **Tamaño** | logaritmo de la población | Normaliza la escala del distrito |

**Regla de oro (sin mirar el futuro):** en la semana t solo se usa información que realmente existiría en t. Los casos llegan con **una semana de retraso** de notificación. Las ventanas de clima local incluyen la semana t y los índices de El Niño entran con rezago.

**Por qué los rezagos tienen sentido biológico:** el zancudo necesita 1–2 semanas para desarrollarse y el virus otras 1–2 de incubación. El clima de hoy explica los casos de dentro de 3 a 6 semanas, y eso es lo que permite anticipar.

---

## 3. El modelo: ensamble de dos modelos de cuantiles

Se usa **gradient boosting con regresión por cuantiles**, que minimiza la *pinball loss*:

$$L_q(y, \hat y) = \max\big(q\,(y-\hat y),\ (q-1)\,(y-\hat y)\big)$$

Si q = 0.9, quedarse corto cuesta 9 veces más que pasarse, así que el modelo aprende a dar un valor que solo se supera el 10% de las veces.

**El problema que encontramos:** los modelos de árboles **no pueden pronosticar un valor mayor que el máximo que vieron al entrenar**. Los brotes de 2017 y 2023 fueron récords en su momento, así que un modelo de "nivel" se quedaba corto por construcción.

**La solución, un ensamble de dos modelos:**

| Modelo | Qué aprende | Fortaleza | Debilidad |
|---|---|---|---|
| **Nivel** | los casos directamente | muy preciso en semanas normales | no proyecta brotes récord |
| **Crecimiento** | $\log(1+y) - \log(1+\text{casos recientes})$ | puede proyectar brotes mayores a los vistos | exagera más |

El pronóstico final es el **promedio** de ambos. Como el modelo de crecimiento trabaja con una transformación monótona, sus cuantiles se convierten de vuelta a casos sin perder validez.

**Resultado:** el ensamble tuvo el menor error de las tres versiones probadas (error medio de 6.86 casos por distrito, frente a 6.96 del modelo de nivel y 7.38 del de crecimiento). Ver `reports/ensamble.json`.

---

## 4. Validación: backtest walk-forward con purga

1. **Walk-forward:** para evaluar 2023, el modelo se entrena **solo con datos hasta 2022**; para 2024, con datos hasta 2023; y así cada año desde 2003.
2. **Purga:** la etiqueta de la semana t usa casos hasta t+4, así que se eliminan del entrenamiento las semanas que "miran" dentro del año evaluado (técnica descrita por López de Prado para backtests).
3. **Retraso de notificación:** ver la sección 2.

**Replay del 5 de marzo de 2023.** El modelo entrenado hasta 2022 pronosticó 2,587 casos. El p90 pasó de 5,353 a 7,247 con la calibración. Hubo **4,831** casos y se alertó a **18 de los 28** distritos con brote (`reports/replay_2023.json`).

### 4b. Calibración del rango y "¿no es muy ancho?"

**El problema detectado:** la cobertura del intervalo 80% en todo el backtest era 89%, pero ese número está **inflado** por las semanas con 0 casos (ahí acertar es trivial). En las semanas con 10 o más casos, el intervalo original cubría solo **61%**: se quedaba corto en los brotes.

**La solución: conformal quantile regression (CQR) por niveles** (`src/calibracion.py`). Para cada año, se miden en los **años anteriores** (con 5 semanas de purga) los errores del intervalo en escala log(1+casos), y se ensancha o angosta el intervalo lo justo para cubrir 80%. Se calibra por separado según el tamaño de la mediana (0, 1–4, 5–19, 20–99 y 100+ casos). Además se deriva un **rango central del 50%** (p25–p75) y se calibra igual.

**Cómo se evalúa que el rango no sea "de 1 a un millón":** con el **interval score** (Gneiting y Raftery, 2007), que suma el ancho y castiga con 2/α cada caso fuera del rango. Semanas con ≥10 casos, 2008–2025 (n = 6,313 distrito-semanas):

| Método (rango 80%) | Cobertura real | Mediana de [ancho / (p50 + 1)] | Interval score |
|---|---|---|---|
| Vigía Dengue original | 61% | 2.06 | 461.2 |
| **Vigía Dengue calibrado** | **75%** | 3.13 | **419.8** |
| Ingenuo: persistencia + error histórico | 71% | 3.74 | 596.3 |
| Ingenuo: climatología del distrito | 22% | 0.40 | 1,078.1 |

El rango del 50% calibrado cubre 48% (meta 50%) y su ancho relativo mediano es 1.44.

**Interpretación.** El rango calibrado es más estrecho que el de persistencia y cubre más observaciones, aunque queda por debajo de la meta del 80%. En el replay, la calibración elevó la cobertura de 5 a 9 de los 10 distritos con más casos.

**Lo que no se hizo y por qué:** calcular el rango directamente para el total del departamento lo volvía mucho más ancho (las colas de los brotes son pesadas), así que el total se sigue mostrando como suma de los distritos, que es un techo prudente.

---

## 5. Benchmarks: ¿le gana a algo más simple?

La métrica es el *skill score*:

$$\text{mejora} = 1 - \frac{\text{error del modelo}}{\text{error del benchmark}}$$

| Benchmark | Qué supone | Mejora del modelo |
|---|---|---|
| Persistencia | "las próximas 4 semanas serán como las últimas 4" | **33%** |
| Estacional | "será como el mismo periodo del año pasado" | **63%** |
| **SARIMA** | econometría clásica, solo con el historial de casos | **7.6%** |
| **SARIMAX** | SARIMA + lluvia + ICEN, de forma lineal | **8.0%** |

*(SARIMA y SARIMAX: a nivel provincia, en los años con brote: 2010, 2015–2017, 2021–2024.)*

**Especificación del SARIMA:** con datos semanales el período estacional es 52, y un SARIMA con s = 52 es muy lento e inestable de estimar. Se usó la alternativa estándar de la literatura (regresión armónica dinámica, Hyndman y Athanasopoulos): **ARIMA(1,0,1) + términos de Fourier (K = 2)** sobre $\log(1+\text{casos})$. El SARIMAX agrega lluvia e ICEN rezagados.

La comparación provincial usa los cuantiles calibrados para aproximar la media. Para aislar el aporte conjunto del clima y los índices de El Niño al modelo distrital, se repite el entrenamiento sin estas variables (sección 6).

---

## 6. Ablación: ¿cuánto aporta el clima?

Se corrió el mismo backtest **sin** variables de clima ni El Niño, y **con** ellas:

| | Sin clima | Con clima + El Niño |
|---|---|---|
| Error medio por distrito | 7.26 | **6.86** (−5.6%) |
| Mejora frente a la persistencia | 29% | **33%** |
| Precisión de las alertas | 69.4% | **77.5%** |
| Brotes detectados (recall) | **67.4%** | 57.1% |
| AUC de detección | **0.952** | 0.948 |

En `reports/ablacion.json`, el clima y los índices reducen el MAE un 5.6%. Al umbral del 20%, sube la precisión y baja el recall. El AUC también disminuye ligeramente.

**Sobre el ICEN:** en febrero–marzo de 2017 el ICEN marcaba +1.3 mientras el ONI estaba en 0. El Niño **Costero** de 2017 era invisible para el índice del Pacífico central. Para el norte del Perú, el ICEN es el índice relevante.

---

## 7. Importancia de variables: ¿qué explica las alertas?

Se midió con **importancia por permutación**: se desordena una variable y se ve cuánto empeora la detección de brotes (AUC) en 2023, con el modelo entrenado hasta 2022. Se promedian cinco permutaciones por variable (semilla 0), se descartan las caídas negativas y se suman las positivas por grupo como porcentaje del total.

| Grupo de variables | Peso en la detección de brotes (2023) |
|---|---|
| Casos recientes (contagio) | **74.5%** |
| Temperatura y humedad | **11.1%** |
| Época del año (Fourier) | 6.3% |
| El Niño (ICEN, ONI, E, C) | 4.5% |
| Lluvia | 3.5% |

**Cómo interpretarlo, con cuidado:**
1. **Los casos recientes dominan.** La mayor caída del AUC se observa al desordenar el último recuento disponible.
2. **Temperatura y humedad juntas pesan más que los índices de El Niño.** La correlación entre variables puede alterar los pesos individuales. La ablación de la sección 6 evalúa el aporte conjunto del clima y los índices.
3. **Esto mide capacidad predictiva, no causalidad.** Que una variable ayude a pronosticar no prueba que *cause* los brotes. Para conclusiones causales haría falta otro diseño (por ejemplo, un estudio con variación exógena).

Archivo: `reports/importancia_variables.json`.

---

## 8. Probabilidad de brote y umbral de alerta

**Anticipación.** Por distrito tomamos la primera semana de emisión S del año cuya suma real de S+1 a S+4 supera el umbral. El inicio B es la primera semana con casos dentro de esa ventana, que puede empezar con ceros. Una alerta emitida en t cuenta si t+1 ≤ B ≤ t+4, es decir, desde B−4 hasta B−1 inclusive. Usamos la primera alerta válida del año y calculamos B−t. La mediana incluye solo los distritos con aviso a tiempo.

En 2023 hubo aviso a tiempo en **4 de 49** distritos con clima y **18 de 49** sin clima (mediana de 3 semanas en ambos). En la validación de 2026 fueron **15 de 44** (mediana de 4 semanas).

- Un distrito está **en brote** si sus casos de las próximas 4 semanas superan el percentil 90 de su propia historia (calculado solo con datos de entrenamiento).
- Un clasificador estima **P(brote)**.
- El umbral de alerta sale de la **regla de decisión de Bayes**: alertar conviene si

$$p \cdot C_{\text{brote no alertado}} > (1-p)\cdot C_{\text{falsa alarma}} \;\Rightarrow\; p^* = \frac{C_{FA}}{C_{FA}+C_{NA}}$$

Con el supuesto de que no alertar un brote cuesta 4 veces más que una falsa alarma, **p\* = 0.20**.

**Resultados:** AUC de **0.95** (ordena muy bien los distritos por riesgo), precisión de **77.5%** (22.5 falsas alarmas de cada 100 alertas).

**Interpretación:** el umbral es una **decisión de política, no un dato técnico**. Si la DIRESA considera que las falsas alarmas le cuestan mucho, el umbral sube; si prefiere no perderse ningún brote, baja.

---

## 9. Monte Carlo: de casos a camas

Simula **10,000 escenarios** combinando tres fuentes de incertidumbre:

| Incertidumbre | De dónde sale |
|---|---|
| Cuántos casos habrá | Cuantiles del pronóstico (q10, q50, q90), ya calibrados |
| Qué % se hospitaliza o va a UCI | **Calibrado con el CSV del CDC**, Piura 2012–2025: **12.3%** con signos de alarma (±3.8 pp), **0.32%** grave (±0.09 pp) |
| Cuántos días ocupa la cama | **Supuesto**: 3–5 días (hospital), 5–10 (UCI); factor pico 1.3 |

Desde 2012 se usa la clasificación de la OMS de 2009 (con o sin signos de alarma, grave); por eso las tasas se calculan desde ese año.

**Dependencia entre distritos:** en cada escenario todos los distritos usan el mismo percentil del pronóstico (si El Niño golpea, golpea a todos). Es **conservador**, que es lo prudente para planificar camas.

**Cómo interpretarlo:**
- **Mediana:** el escenario central.
- **p90:** solo 10% de los escenarios necesitan más camas. Es el análogo del **VaR**: cuánto preparar para cubrir 9 de cada 10 escenarios.
- **P(superar la capacidad):** la probabilidad de colapso con las camas disponibles.

---

## 10. Limitaciones

- **2017 sigue subestimado** (6,580 casos pronosticados el 09/04 frente a 18,939 reales en las 4 semanas siguientes, según `reports/pico_2017.json`): fue un Niño Costero rápido y sin precedentes en los datos.
- Con el clima, el modelo **alerta menos** (recall de 57.1%).
- La comparación con SARIMA se hizo a nivel provincia, sumando la media aproximada de los distritos (regla de Swanson: 0.3·p10 + 0.4·p50 + 0.3·p90).
- Los días de estancia, el factor pico y la eficacia de las brigadas son **supuestos**.
- El archivo histórico abierto del CDC llega hasta 2025.

---

## 11. Qué decir (y qué no) al presentar

**Sí:**
- "Validado fuera de muestra con un backtest walk-forward de 23 años."
- "Con el modelo entrenado hasta 2022, habría alertado 18 de los 28 distritos que tuvieron brote el 5 de marzo de 2023."
- "En los años con brote, el MAE provincial es un 7.6% menor que el de SARIMA."
- "El clima y los índices de El Niño reducen el error de conteo y mejoran la precisión, aunque se detectan menos brotes."
- "En semanas con al menos 10 casos, el interval score calibrado es 29.6% menor que el de persistencia. El ancho relativo es 3.13 frente a 3.74 y la cobertura es mayor."

**No:**
- Mostrar resultados dentro de muestra como si fueran predicción.
- Decir que una variable "causa" los brotes por su importancia predictiva.
- Esconder las falsas alarmas ni el error de 2017.

---

## Referencias

- Hyndman, R. y Athanasopoulos, G. *Forecasting: Principles and Practice* (en línea): regresión armónica dinámica, benchmarks y evaluación.
- López de Prado, M. (2018). *Advances in Financial Machine Learning*: backtesting, purga, *look-ahead bias*.
- Gneiting, T. y Raftery, A. (2007). "Strictly Proper Scoring Rules, Prediction, and Estimation". *Journal of the American Statistical Association*.
- Romano, Y., Patterson, E. y Candès, E. (2019). "Conformalized Quantile Regression". *NeurIPS*.
- Takahashi, K., Montecinos, A., Goubanova, K. y Dewitte, B. (2011). "ENSO regimes: Reinterpreting the canonical and Modoki El Niño". *Geophysical Research Letters*.
- ENFEN (2012). Nota técnica: definición operacional del Índice Costero El Niño (ICEN).

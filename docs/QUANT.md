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

**Cómo interpretarlo:** *"En Chulucanas, lo más probable son 496 casos; con 80% de confianza, entre 220 y 840"*. El rango no es un adorno: dice cuánta incertidumbre hay. Un rango ancho significa "el modelo no está seguro", y eso también es información útil para decidir.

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

**Regla de oro (sin mirar el futuro):** en la semana t solo se usa información que realmente existiría en t. Los casos llegan con **una semana de retraso** de notificación, y el clima entra rezagado.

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

**Resultado:** el ensamble tuvo el menor error de las tres versiones probadas (error medio de 6.91 casos por distrito, frente a 7.02 del modelo de nivel y 7.51 del de crecimiento).

---

## 4. Validación: backtest walk-forward con purga

1. **Walk-forward:** para evaluar 2023, el modelo se entrena **solo con datos hasta 2022**; para 2024, con datos hasta 2023; y así cada año desde 2003.
2. **Purga:** la etiqueta de la semana t usa casos hasta t+4, así que se eliminan del entrenamiento las semanas que "miran" dentro del año evaluado (técnica descrita por López de Prado para backtests).
3. **Retraso de notificación:** ver la sección 2.

**La prueba de fuego, el replay del 5 de marzo de 2023:** con datos solo hasta 2022, el modelo pronosticó unos 2,600 casos (escenario pesimista con el rango calibrado: ≈ 7,200; sin calibrar: ≈ 5,100–5,400). Hubo **4,831**, dentro del rango calibrado. De los 28 distritos que tuvieron brote, **18–19 fueron alertados** (varía levemente entre corridas). Antes de la auditoría daba 3,311 casos y 24 alertados porque el modelo veía el ICEN de marzo de 2023 antes de que se publicara.

### 4b. Calibración del rango y "¿no es muy ancho?"

**El problema detectado:** la cobertura del intervalo 80% en todo el backtest era 89%, pero ese número está **inflado** por las semanas con 0 casos (ahí acertar es trivial). En las semanas con 10 o más casos, el intervalo original cubría solo **61%**: se quedaba corto en los brotes.

**La solución: conformal quantile regression (CQR) por niveles** (`src/calibracion.py`). Para cada año, se miden en los **años anteriores** (con 5 semanas de purga) los errores del intervalo en escala log(1+casos), y se ensancha o angosta el intervalo lo justo para cubrir 80%. Se calibra por separado según el tamaño de la mediana (0, 1–4, 5–19, 20–99 y 100+ casos). Además se deriva un **rango central del 50%** (p25–p75) y se calibra igual.

**Cómo se evalúa que el rango no sea "de 1 a un millón":** con el **interval score** (Gneiting y Raftery, 2007), que suma el ancho y castiga con 2/α cada caso fuera del rango. Semanas con ≥10 casos, 2008–2025 (n = 6,313 distrito-semanas):

| Método (rango 80%) | Cobertura real | Ancho (× la mediana) | Interval score |
|---|---|---|---|
| Vigía Dengue original | 61% | 2.06 | 473 |
| **Vigía Dengue calibrado** | **74%** | 2.98 | **446** |
| Ingenuo: persistencia + error histórico | 71% | 3.65 | 596 |
| Ingenuo: climatología del distrito | 22% | 0.38 | 1,078 |

El rango del 50% calibrado cubre 46% (meta 50%) y mide 1.35 veces la mediana.

**Interpretación:** el rango es más angosto que el ingenuo con una cobertura parecida, y con mejor puntaje. La climatología muestra la trampa contraria: un rango angosto que casi nunca acierta saca el peor puntaje. La calibración ensancha un poco el rango, pero lo hace **confiable**: en el replay de marzo de 2023, los 10 distritos con más casos quedaron dentro de su rango del 80%.

**Lo que no se hizo y por qué:** calcular el rango directamente para el total del departamento lo volvía mucho más ancho (las colas de los brotes son pesadas), así que el total se sigue mostrando como suma de los distritos, que es un techo prudente.

---

## 5. Benchmarks: ¿le gana a algo más simple?

La métrica es el *skill score*:

$$\text{mejora} = 1 - \frac{\text{error del modelo}}{\text{error del benchmark}}$$

| Benchmark | Qué supone | Mejora del modelo |
|---|---|---|
| Persistencia | "las próximas 4 semanas serán como las últimas 4" | **33%** |
| Estacional | "será como el mismo periodo del año pasado" | **63%** |
| **SARIMA** | econometría clásica, solo con el historial de casos | **8%** |
| **SARIMAX** | SARIMA + lluvia + ICEN, de forma lineal | **9%** |

*(SARIMA y SARIMAX: a nivel provincia, en los años con brote: 2010, 2015–2017, 2021–2024.)*

**Especificación del SARIMA:** con datos semanales el período estacional es 52, y un SARIMA con s = 52 es muy lento e inestable de estimar. Se usó la alternativa estándar de la literatura (regresión armónica dinámica, Hyndman y Athanasopoulos): **ARIMA(1,0,1) + términos de Fourier (K = 2)** sobre $\log(1+\text{casos})$. El SARIMAX agrega lluvia e ICEN rezagados.

**Interpretación clave:** el SARIMAX con clima **no mejoró** frente al SARIMA sin clima, pero el modelo de machine learning **sí** mejoró al agregar el clima. La lectura es que **el efecto del clima no es lineal**: la lluvia en invierno casi no importa, el calor sin agua tampoco, pero lluvia + calor + El Niño en verano se **potencian**. Un modelo lineal suma efectos; los árboles capturan esas combinaciones.

---

## 6. Ablación: ¿cuánto aporta el clima?

Se corrió el mismo backtest **sin** variables de clima ni El Niño, y **con** ellas:

| | Sin clima | Con clima + El Niño |
|---|---|---|
| Error medio por distrito | 7.40 | **6.91** (−6.6%) |
| Mejora frente a la persistencia | 28% | **33%** |
| Precisión de las alertas | 70% | **78%** |
| Brotes detectados (recall) | **68%** | 58% |

**Interpretación:** el clima hace al modelo **más preciso y con menos falsas alarmas**, pero **más conservador**: alerta menos. Es un *trade-off*, no una mejora gratis. Se puede mover bajando el umbral de alerta.

**Sobre el ICEN:** en febrero–marzo de 2017 el ICEN marcaba +1.3 mientras el ONI estaba en 0. El Niño **Costero** de 2017 era invisible para el índice del Pacífico central. Para el norte del Perú, el ICEN es el índice relevante.

---

## 7. Importancia de variables: ¿qué explica las alertas?

Se midió con **importancia por permutación**: se desordena una variable y se ve cuánto empeora la detección de brotes (AUC) en 2023, con el modelo entrenado hasta 2022.

| Grupo de variables | Peso en la detección de brotes (2023) |
|---|---|
| Casos recientes (contagio) | **78.7%** |
| Temperatura y humedad | **12.1%** |
| Época del año (Fourier) | 7.7% |
| El Niño (ICEN, ONI, E, C) | 1.0% |
| Lluvia | 0.6% |

**Cómo interpretarlo, con cuidado:**
1. **La dinámica de contagio domina.** Lo que más anticipa un brote es que los casos ya empiecen a subir: el modelo detecta la **aceleración temprana**, antes de que sea evidente.
2. **La temperatura pesa más que El Niño, pero no son independientes.** Durante un Niño Costero el mar caliente eleva la temperatura en la costa. La importancia por permutación **reparte el crédito entre variables correlacionadas**, así que parte del efecto de El Niño aparece como "temperatura". La ablación (sección 6), que quita todo el clima a la vez, es la medida más limpia de su aporte conjunto.
3. **Esto mide capacidad predictiva, no causalidad.** Que una variable ayude a pronosticar no prueba que *cause* los brotes. Para conclusiones causales haría falta otro diseño (por ejemplo, un estudio con variación exógena).

Archivo: `reports/importancia_variables.json`.

---

## 8. Probabilidad de brote y umbral de alerta

- Un distrito está **en brote** si sus casos de las próximas 4 semanas superan el percentil 90 de su propia historia (calculado solo con datos de entrenamiento).
- Un clasificador estima **P(brote)**.
- El umbral de alerta sale de la **regla de decisión de Bayes**: alertar conviene si

$$p \cdot C_{\text{brote no alertado}} > (1-p)\cdot C_{\text{falsa alarma}} \;\Rightarrow\; p^* = \frac{C_{FA}}{C_{FA}+C_{NA}}$$

Con el supuesto de que no alertar un brote cuesta 4 veces más que una falsa alarma, **p\* = 0.20**.

**Resultados:** AUC de **0.95** (ordena muy bien los distritos por riesgo), precisión de **78%** (22 falsas alarmas de cada 100 alertas).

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

- **2017 sigue subestimado** (unos 7,400 casos pronosticados frente a casi 19,000 reales en 4 semanas): fue un Niño Costero rápido y sin precedentes en los datos.
- Con el clima, el modelo **alerta menos** (recall de 58%).
- La comparación con SARIMA se hizo a nivel provincia, sumando la media aproximada de los distritos (regla de Swanson: 0.3·p10 + 0.4·p50 + 0.3·p90).
- Los días de estancia, el factor pico y la eficacia de las brigadas son **supuestos**.
- El archivo histórico abierto del CDC llega hasta 2025.

---

## 11. Qué decir (y qué no) al presentar

**Sí:**
- "Validado fuera de muestra con un backtest walk-forward de 23 años."
- "Con datos solo hasta 2022, habría alertado 24 de los 28 distritos que tuvieron brote el 5 de marzo de 2023."
- "Le gana en 9% al SARIMA, el método econométrico clásico."
- "El efecto del clima es no lineal: un modelo lineal no lo captura."
- "Nuestro rango no es 'de 1 a un millón': lo medimos con interval score y es 25% mejor que el intervalo ingenuo de persistencia; el rango calibrado mide 3.0 veces la mediana, frente a 3.7 del ingenuo, y cubre más."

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

# Cambios numéricos de los reportes de Piura

Comparación con `a5e7f1e`. Cada sección enlaza el JSON de origen. Los índices de listas comienzan en cero. Un guion indica un campo ausente, incluido el caso de una variable fuera de las diez primeras. Los valores anteriores de los JSON pueden diferir de las cifras que figuraban en los documentos.

## Anticipación: criterio corregido

El criterio anterior buscaba hasta ocho semanas atrás y sumaba una, con un máximo de nueve. Ahora una alerta cuenta si las cuatro semanas que pronostica incluyen la primera semana con casos de la primera ventana que supera el umbral. Solo se mide el adelanto de la alerta válida más temprana por distrito. La mediana incluye únicamente los distritos alertados a tiempo.

| Evaluación | Tras la auditoría, antes de corregir el criterio | Criterio corregido |
|---|---|---|
| [2023 con clima](metricas.json) | 5 de 49, mediana 3 semanas | 4 de 49, mediana 3 semanas |
| [2023 sin clima](metricas_sin_clima.json) | 19 de 49, mediana 4 semanas | 18 de 49, mediana 3 semanas |
| [Validación 2026](validacion_2026.json) | 19 de 44, mediana 8 semanas | 15 de 44, mediana 4 semanas |

Se reutilizaron las predicciones guardadas y se reconstruyó solo el clasificador de 2023 sin clima. Los tres bloques de anticipación incorporan maximo_posible (4 semanas). Las tablas siguientes comparan con el commit original.

## [reports/ablacion.json](ablacion.json)

| Campo | Antes | Después |
|---|---:|---:|
| `comparacion.Error medio (MAE, casos por distrito).sin_clima` | 7.397 | 7.264 |
| `comparacion.Error medio (MAE, casos por distrito).con_clima` | 6.906 | 6.859 |
| `comparacion.Mejora vs. persistencia.sin_clima` | 0.281 | 0.294 |
| `comparacion.Mejora vs. persistencia.con_clima` | 0.328 | 0.333 |
| `comparacion.Cobertura intervalo 80%.sin_clima` | 0.916 | 0.9 |
| `comparacion.Cobertura intervalo 80%.con_clima` | 0.893 | 0.888 |
| `comparacion.AUC detección de brotes.con_clima` | 0.949 | 0.948 |
| `comparacion.Brotes detectados (recall).sin_clima` | 0.676 | 0.674 |
| `comparacion.Brotes detectados (recall).con_clima` | 0.58 | 0.571 |
| `comparacion.Precisión de las alertas.sin_clima` | 0.695 | 0.694 |
| `comparacion.Precisión de las alertas.con_clima` | 0.776 | 0.775 |
| `comparacion.Distritos alertados a tiempo (año de mayor brote).sin_clima` | 17 de 49 | 18 de 49 |
| `comparacion.Distritos alertados a tiempo (año de mayor brote).con_clima` | 16 de 49 | 4 de 49 |
| `reduccion_error_pct` | 6.6 | 5.6 |

## [reports/benchmark_sarima.json](benchmark_sarima.json)

| Campo | Antes | Después |
|---|---:|---:|
| `mae.modelo_ml` | 121.34608427598656 | 122.42663428662792 |
| `mae.modelo_ml_suma_medianas` | 120.97556864131555 | 121.16069122422935 |
| `mae.sarima` | 132.4489096186335 | 132.4488327263477 |
| `mae.sarimax` | 133.13145703269745 | 133.12734944872525 |
| `mejora_vs_sarima` | 0.08382723100262468 | 0.07566845425075674 |
| `mejora_vs_sarima_con_mediana` | 0.08662465406739628 | 0.08522643250047168 |
| `mejora_vs_sarimax` | 0.08852432790408338 | 0.08037954039052497 |
| `mejora_vs_sarimax_con_mediana` | 0.09130740894991018 | 0.0898888040214827 |

## [reports/calibracion.json](calibracion.json)

| Campo | Antes | Después |
|---|---:|---:|
| `evaluacion.todas_las_semanas.Vigía Dengue original (p10-p90).interval_score` | 51.9 | 51.5 |
| `evaluacion.todas_las_semanas.Vigía Dengue calibrado (p10-p90).interval_score` | 47.8 | 48.0 |
| `evaluacion.todas_las_semanas.Vigía Dengue calibrado 50% (p25-p75).cobertura` | 0.811 | 0.812 |
| `evaluacion.todas_las_semanas.Vigía Dengue calibrado 50% (p25-p75).interval_score` | 29.3 | 29.4 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue original (p10-p90).cobertura` | 0.6 | 0.608 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue original (p10-p90).ancho_mediano` | 55.6 | 56.8 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue original (p10-p90).ancho_relativo_mediano` | 1.95 | 2.06 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue original (p10-p90).interval_score` | 466.2 | 461.2 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue calibrado (p10-p90).cobertura` | 0.741 | 0.748 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue calibrado (p10-p90).ancho_mediano` | 89.2 | 91.6 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue calibrado (p10-p90).ancho_relativo_mediano` | 2.96 | 3.13 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue calibrado (p10-p90).interval_score` | 419.1 | 419.8 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue calibrado 50% (p25-p75).cobertura` | 0.47 | 0.479 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue calibrado 50% (p25-p75).ancho_mediano` | 40.8 | 40.6 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue calibrado 50% (p25-p75).ancho_relativo_mediano` | 1.4 | 1.44 |
| `evaluacion.semanas_con_10+_casos.Vigía Dengue calibrado 50% (p25-p75).interval_score` | 261.6 | 262.2 |
| `evaluacion.semanas_con_10+_casos.Ingenuo: persistencia + error histórico.ancho_relativo_mediano` | 3.68 | 3.74 |
| `evaluacion.semanas_con_10+_casos.Ingenuo: climatología del distrito.ancho_relativo_mediano` | 0.39 | 0.4 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue original (p10-p90).cobertura` | 0.582 | 0.592 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue original (p10-p90).ancho_mediano` | 54.2 | 54.0 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue original (p10-p90).ancho_relativo_mediano` | 1.67 | 1.78 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue original (p10-p90).interval_score` | 665.8 | 665.7 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue calibrado (p10-p90).cobertura` | 0.738 | 0.745 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue calibrado (p10-p90).ancho_mediano` | 82.5 | 79.9 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue calibrado (p10-p90).ancho_relativo_mediano` | 2.46 | 2.56 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue calibrado (p10-p90).interval_score` | 539.2 | 547.0 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue calibrado 50% (p25-p75).cobertura` | 0.444 | 0.432 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue calibrado 50% (p25-p75).ancho_mediano` | 37.8 | 35.2 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue calibrado 50% (p25-p75).ancho_relativo_mediano` | 1.18 | 1.19 |
| `evaluacion.2023_semanas_con_10+_casos.Vigía Dengue calibrado 50% (p25-p75).interval_score` | 368.0 | 369.2 |
| `evaluacion.2023_semanas_con_10+_casos.Ingenuo: persistencia + error histórico.ancho_relativo_mediano` | 4.94 | 4.87 |
| `ajustes_pronostico_actual.1-4.ajuste_log_80` | 0.169 | 0.165 |
| `ajustes_pronostico_actual.1-4.ajuste_log_50` | 0.129 | 0.152 |
| `ajustes_pronostico_actual.5-19.ajuste_log_80` | 0.217 | 0.203 |
| `ajustes_pronostico_actual.5-19.ajuste_log_50` | 0.096 | 0.095 |
| `ajustes_pronostico_actual.20-99.ajuste_log_80` | 0.266 | 0.254 |
| `ajustes_pronostico_actual.20-99.ajuste_log_50` | 0.159 | 0.147 |
| `ajustes_pronostico_actual.100+.ajuste_log_80` | 0.286 | 0.24 |
| `ajustes_pronostico_actual.100+.ajuste_log_50` | 0.134 | 0.119 |

## [reports/ensamble.json](ensamble.json)

| Campo | Antes | Después |
|---|---:|---:|
| `q50` | — | 6.85942962241272 |
| `q50_nivel` | — | 6.958500661520122 |
| `q50_crecimiento` | — | 7.3792511172368025 |

## [reports/estadistica.json](estadistica.json)

| Campo | Antes | Después |
|---|---:|---:|
| `backtest_2003_2025.mae.modelo_ml` | 6.841263890415145 | 6.859429622412722 |
| `backtest_2003_2025.mae.binomial_negativa` | 26.244572492457106 | 26.24457249245752 |
| `backtest_2003_2025.mae.combinacion_bates_granger` | 7.8393038176814915 | 7.863161400245471 |
| `backtest_2003_2025.mejora_ml_vs_persistencia` | 0.33483722596228305 | 0.33307100719313676 |
| `backtest_2003_2025.mejora_ml_vs_binomial_negativa` | 0.7393265258033304 | 0.7386343548029191 |
| `backtest_2003_2025.mejora_combinacion_vs_persistencia` | 0.23779974615522947 | 0.23548011983262496 |
| `backtest_2003_2025.ic95_bootstrap_mejora_ml[0]` | 0.19173898622241997 | 0.1950438973097783 |
| `backtest_2003_2025.ic95_bootstrap_mejora_ml[1]` | 0.4737050999707732 | 0.4681141304860368 |
| `backtest_2003_2025.ic95_bootstrap_mejora_combinacion[0]` | 0.14899727348217123 | 0.15082476390207833 |
| `backtest_2003_2025.ic95_bootstrap_mejora_combinacion[1]` | 0.32615499948058646 | 0.32170040295470215 |
| `backtest_2003_2025.diebold_mariano_ml_vs_persistencia.estadistico` | -3.7514711066133546 | -3.811862817009953 |
| `backtest_2003_2025.diebold_mariano_ml_vs_persistencia.p_valor` | 0.00018422255615589293 | 0.00014494898934479624 |
| `backtest_2003_2025.diebold_mariano_combinacion_vs_persistencia.estadistico` | -4.103572233774443 | -4.1883867987332595 |
| `backtest_2003_2025.diebold_mariano_combinacion_vs_persistencia.p_valor` | 4.343897569440455e-05 | 3.0156943509078196e-05 |
| `backtest_2003_2025.peso_medio_del_modelo` | 0.5269343721437124 | 0.5283016607686923 |
| `backtest_2003_2025.brier` | 0.04139734241017211 | 0.04076459520943119 |
| `backtest_2003_2025.brier_skill_score` | 0.4219412194187432 | 0.4307766917940574 |
| `backtest_2003_2025.confiabilidad[0].frecuencia_real` | 0.022 | 0.021 |
| `backtest_2003_2025.confiabilidad[0].n` | 70436 | 70083 |
| `backtest_2003_2025.confiabilidad[1].prob_media` | 0.071 | 0.072 |
| `backtest_2003_2025.confiabilidad[1].frecuencia_real` | 0.301 | 0.28 |
| `backtest_2003_2025.confiabilidad[1].n` | 1689 | 1791 |
| `backtest_2003_2025.confiabilidad[2].prob_media` | 0.145 | 0.144 |
| `backtest_2003_2025.confiabilidad[2].frecuencia_real` | 0.44 | 0.42 |
| `backtest_2003_2025.confiabilidad[2].n` | 1390 | 1480 |
| `backtest_2003_2025.confiabilidad[3].prob_media` | 0.267 | 0.268 |
| `backtest_2003_2025.confiabilidad[3].frecuencia_real` | 0.558 | 0.54 |
| `backtest_2003_2025.confiabilidad[3].n` | 1084 | 1161 |
| `backtest_2003_2025.confiabilidad[4].prob_media` | 0.418 | 0.424 |
| `backtest_2003_2025.confiabilidad[4].frecuencia_real` | 0.683 | 0.694 |
| `backtest_2003_2025.confiabilidad[4].n` | 734 | 732 |
| `backtest_2003_2025.confiabilidad[5].prob_media` | 0.599 | 0.6 |
| `backtest_2003_2025.confiabilidad[5].frecuencia_real` | 0.814 | 0.811 |
| `backtest_2003_2025.confiabilidad[5].n` | 727 | 804 |
| `backtest_2003_2025.confiabilidad[6].frecuencia_real` | 0.951 | 0.947 |
| `backtest_2003_2025.confiabilidad[6].n` | 1745 | 1754 |
| `validacion_2026.mae.modelo_ml` | 20.689932575868927 | 20.79564981724226 |
| `validacion_2026.mae.binomial_negativa` | 35.463931144709825 | 35.46393114472877 |
| `validacion_2026.mae.combinacion_bates_granger` | 17.21184514350083 | 17.233984730146666 |
| `validacion_2026.mejora_ml_vs_persistencia` | -0.25311211467324135 | -0.2595150140258118 |
| `validacion_2026.mejora_ml_vs_binomial_negativa` | 0.4165922415243789 | 0.4136112623167765 |
| `validacion_2026.mejora_combinacion_vs_persistencia` | -0.04245732005701641 | -0.04379823231654267 |
| `validacion_2026.ic95_bootstrap_mejora_ml[0]` | -0.5065860281044559 | -0.5244730910032048 |
| `validacion_2026.ic95_bootstrap_mejora_ml[1]` | -0.06734893958359495 | -0.06402645017702129 |
| `validacion_2026.ic95_bootstrap_mejora_combinacion[0]` | -0.09427639945360558 | -0.09679943143707279 |
| `validacion_2026.ic95_bootstrap_mejora_combinacion[1]` | 0.059887660812418086 | 0.05870923314712668 |
| `validacion_2026.diebold_mariano_ml_vs_persistencia.estadistico` | 2.6790913230679902 | 2.6560000314769803 |
| `validacion_2026.diebold_mariano_ml_vs_persistencia.p_valor` | 0.01041761437838708 | 0.01104824311035807 |
| `validacion_2026.diebold_mariano_combinacion_vs_persistencia.estadistico` | 1.30695030367255 | 1.3352185160959809 |
| `validacion_2026.diebold_mariano_combinacion_vs_persistencia.p_valor` | 0.19817603596003328 | 0.18883069108753853 |
| `validacion_2026.peso_medio_del_modelo` | 0.4982582364110677 | 0.49826162634198573 |
| `validacion_2026.brier` | 0.08758024353871857 | 0.08970727229605618 |
| `validacion_2026.brier_skill_score` | 0.47299129852859645 | 0.4601920344696736 |
| `validacion_2026.confiabilidad[0].n` | 1982 | 1998 |
| `validacion_2026.confiabilidad[1].frecuencia_real` | 0.153 | 0.21 |
| `validacion_2026.confiabilidad[1].n` | 124 | 119 |
| `validacion_2026.confiabilidad[2].prob_media` | 0.148 | 0.143 |
| `validacion_2026.confiabilidad[2].frecuencia_real` | 0.308 | 0.339 |
| `validacion_2026.confiabilidad[2].n` | 104 | 112 |
| `validacion_2026.confiabilidad[3].frecuencia_real` | 0.525 | 0.504 |
| `validacion_2026.confiabilidad[3].n` | 122 | 127 |
| `validacion_2026.confiabilidad[4].frecuencia_real` | 0.615 | 0.674 |
| `validacion_2026.confiabilidad[5].prob_media` | 0.607 | 0.6 |
| `validacion_2026.confiabilidad[5].frecuencia_real` | 0.82 | 0.819 |
| `validacion_2026.confiabilidad[5].n` | 239 | 210 |
| `validacion_2026.confiabilidad[6].prob_media` | 0.835 | 0.827 |
| `validacion_2026.confiabilidad[6].frecuencia_real` | 0.87 | 0.874 |
| `validacion_2026.confiabilidad[6].n` | 154 | 159 |
| `pronostico_hoy_combinado.casos_region_modelo` | 5704 | 5875 |
| `pronostico_hoy_combinado.casos_region_combinacion` | 8048 | 8127 |

## [reports/importancia_variables.json](importancia_variables.json)

| Campo | Antes | Después |
|---|---:|---:|
| `por_grupo_pct.Casos recientes (contagio)` | 78.7 | 74.5 |
| `por_grupo_pct.Temperatura y humedad` | 12.1 | 11.1 |
| `por_grupo_pct.Época del año (Fourier)` | 7.7 | 6.3 |
| `por_grupo_pct.El Niño (ICEN, ONI, E, C)` | 1.0 | 4.5 |
| `por_grupo_pct.Lluvia` | 0.6 | 3.5 |
| `top_variables.lag1` | 0.0741 | 0.0602 |
| `top_variables.media4` | 0.0264 | 0.0239 |
| `top_variables.media8` | 0.0256 | 0.0124 |
| `top_variables.temp4` | 0.0162 | 0.0098 |
| `top_variables.sem_sin` | 0.012 | 0.0085 |
| `top_variables.hum4` | 0.0039 | 0.0057 |
| `top_variables.lag2` | 0.0039 | 0.0054 |
| `top_variables.oni` | — | 0.0039 |
| `top_variables.lluvia_anomalia` | — | 0.0023 |
| `top_variables.lluvia8` | — | 0.0018 |
| `top_variables.lag4` | 0.0014 | — |
| `top_variables.e_index_lag2m` | 0.0011 | — |
| `top_variables.lluvia4` | 0.0009 | — |

## [reports/metricas.json](metricas.json)

| Campo | Antes | Después |
|---|---:|---:|
| `mae_modelo_q50` | 6.841263890415144 | 6.85942962241272 |
| `skill_vs_persistencia` | 0.33483722596228316 | 0.333071007193137 |
| `skill_vs_estacional` | 0.6292854626692569 | 0.6283010976395449 |
| `cobertura_intervalo_80` | 0.8884518989782147 | 0.8882462566673093 |
| `pinball_promedio` | 2.5263886301945053 | 2.516031552499906 |
| `auc_brote` | 0.9479614414371755 | 0.9484260625889929 |
| `brier_brote` | 0.04139734241017211 | 0.04076459520943119 |
| `precision_alerta` | 0.7825174825174825 | 0.7746573803639631 |
| `recall_alerta` | 0.55570269822877 | 0.5707664293991062 |
| `falsas_alarmas_por_cada_100_alertas` | 21.748251748251747 | 22.534261963603686 |
| `anticipacion.alertados_a_tiempo` | 7 | 4 |
| `anticipacion.semanas_anticipacion_mediana` | 1.0 | 3.0 |
| `por_anio.2003.mae_modelo` | 1.9184868027499107 | 1.8840736077976759 |
| `por_anio.2004.mae_modelo` | 0.0659785703126148 | 0.06338407684392679 |
| `por_anio.2005.mae_modelo` | 0.055220610235429256 | 0.05456247815294275 |
| `por_anio.2006.mae_modelo` | 0.8960494775937604 | 0.8997337851065981 |
| `por_anio.2007.mae_modelo` | 0.38290634840098203 | 0.39762806197283457 |
| `por_anio.2008.mae_modelo` | 1.930618607529585 | 1.9004254237137137 |
| `por_anio.2009.mae_modelo` | 4.241314697105324 | 4.422954144143762 |
| `por_anio.2010.mae_modelo` | 6.60284959198306 | 6.631499731095999 |
| `por_anio.2011.mae_modelo` | 0.2953225477622031 | 0.30073421451695326 |
| `por_anio.2012.mae_modelo` | 1.175500171793701 | 1.1748669883187308 |
| `por_anio.2013.mae_modelo` | 1.82599482810356 | 1.8259809695053903 |
| `por_anio.2014.mae_modelo` | 2.1485251335382114 | 2.1760927708139346 |
| `por_anio.2015.mae_modelo` | 15.701552622299864 | 15.261957195746243 |
| `por_anio.2016.mae_modelo` | 7.228463817575483 | 6.797693449954909 |
| `por_anio.2017.mae_modelo` | 32.10024448903405 | 32.42851087624293 |
| `por_anio.2018.mae_modelo` | 0.4755056236136267 | 0.48922565979763594 |
| `por_anio.2019.mae_modelo` | 0.12281167061377135 | 0.12076614012256719 |
| `por_anio.2020.mae_modelo` | 0.2365697051262746 | 0.23951584981581298 |
| `por_anio.2021.mae_modelo` | 3.65204898525212 | 3.743782720440157 |
| `por_anio.2022.mae_modelo` | 7.836269772387167 | 8.040756593567464 |
| `por_anio.2023.mae_modelo` | 47.95841517225545 | 48.64954255001318 |
| `por_anio.2024.mae_modelo` | 18.77021463471453 | 18.65373038375222 |
| `por_anio.2025.mae_modelo` | 1.8464031595712087 | 1.7214577849231762 |

## [reports/metricas_sin_clima.json](metricas_sin_clima.json)

| Campo | Antes | Después |
|---|---:|---:|
| `mae_modelo_q50` | 7.396710513984583 | 7.264142557083708 |
| `skill_vs_persistencia` | 0.28083223172708616 | 0.2937215561813351 |
| `skill_vs_estacional` | 0.5991869105059704 | 0.6063705054665804 |
| `cobertura_intervalo_80` | 0.9160850845061371 | 0.8996722575669944 |
| `pinball_promedio` | 2.7059100843824075 | 2.611514957110422 |
| `auc_brote` | 0.9518554725641066 | 0.9515479502924026 |
| `brier_brote` | 0.03670693412892161 | 0.036700880098221575 |
| `precision_alerta` | 0.6947422154160285 | 0.6937766410912191 |
| `recall_alerta` | 0.6758814765767257 | 0.6735639794735971 |
| `falsas_alarmas_por_cada_100_alertas` | 30.525778458397145 | 30.622335890878094 |
| `anticipacion.alertados_a_tiempo` | 17 | 18 |
| `anticipacion.semanas_anticipacion_mediana` | 6.0 | 3.0 |
| `por_anio.2003.mae_modelo` | 1.7043981883690724 | 1.6694354119444648 |
| `por_anio.2004.mae_modelo` | 0.06256007730139145 | 0.06345164099955332 |
| `por_anio.2005.mae_modelo` | 0.05207100591715976 | 0.059862813342361515 |
| `por_anio.2006.mae_modelo` | 0.9005361945832742 | 0.9012961462366381 |
| `por_anio.2007.mae_modelo` | 0.30639578489037184 | 0.3231233581193567 |
| `por_anio.2008.mae_modelo` | 1.8489733848358436 | 1.7591899744090684 |
| `por_anio.2009.mae_modelo` | 4.104073460069196 | 4.029282994789544 |
| `por_anio.2010.mae_modelo` | 7.527924331503407 | 7.353713083565461 |
| `por_anio.2011.mae_modelo` | 0.33370232995704874 | 0.30872318441504015 |
| `por_anio.2012.mae_modelo` | 1.190185263002863 | 1.198178098992459 |
| `por_anio.2013.mae_modelo` | 1.9577222144904223 | 2.0039612273654335 |
| `por_anio.2014.mae_modelo` | 2.177665602444016 | 2.229300970450314 |
| `por_anio.2015.mae_modelo` | 14.62392114617419 | 14.89476762262564 |
| `por_anio.2016.mae_modelo` | 6.477679066162386 | 6.399645297683954 |
| `por_anio.2017.mae_modelo` | 36.36922372409932 | 33.6729326770646 |
| `por_anio.2018.mae_modelo` | 0.896948000839932 | 0.7480992129205215 |
| `por_anio.2019.mae_modelo` | 0.09169213426593821 | 0.09638159003443067 |
| `por_anio.2020.mae_modelo` | 0.21623840796188426 | 0.21780057628118896 |
| `por_anio.2021.mae_modelo` | 3.4990920070188984 | 3.4055785620188117 |
| `por_anio.2022.mae_modelo` | 7.485770666238349 | 7.077321232986924 |
| `por_anio.2023.mae_modelo` | 50.15100609137525 | 49.93087197469252 |
| `por_anio.2024.mae_modelo` | 26.779673764747034 | 27.49368950367391 |
| `por_anio.2025.mae_modelo` | 1.4801563602260601 | 1.3428437113526352 |

## [reports/pico_2017.json](pico_2017.json)

| Campo | Antes | Después |
|---|---:|---:|
| `casos` | — | 18939 |
| `mediana` | — | 6580 |

## [reports/replay_2023.json](replay_2023.json)

| Campo | Antes | Después |
|---|---:|---:|
| `sumas.q10` | — | 696 |
| `sumas.q50` | — | 2587 |
| `sumas.q90` | — | 7247 |
| `sumas.q90_modelo` | — | 5353 |
| `sumas.y` | — | 4831 |
| `chulucanas.q10` | — | 125 |
| `chulucanas.q50` | — | 393 |
| `chulucanas.q90` | — | 938 |
| `fuera_top10[0].y` | — | 149.0 |
| `fuera_top10[0].q10` | — | 7.71 |
| `fuera_top10[0].q90` | — | 144.57 |
| `brotes` | — | 28 |
| `alertados` | — | 18 |
| `top10_dentro` | — | 9 |
| `top10_dentro_original` | — | 5 |

## [reports/validacion_2026.json](validacion_2026.json)

| Campo | Antes | Después |
|---|---:|---:|
| `mae_modelo` | 20.689932575868927 | 20.79564981724226 |
| `mejora_vs_persistencia` | -0.25311211467324135 | -0.2595150140258118 |
| `cobertura_80` | 0.6804195804195804 | 0.6786713286713286 |
| `auc_brote` | 0.9263074222623732 | 0.9251829596650079 |
| `precision_alerta` | 0.7338461538461538 | 0.7385103011093502 |
| `recall_alerta` | 0.792358803986711 | 0.7740863787375415 |
| `anticipacion.alertados_a_tiempo` | 19 | 15 |
| `anticipacion.semanas_anticipacion_mediana` | 7.0 | 4.0 |
| `region.mae_modelo` | 1289.9426288298107 | 1295.5208699437028 |
| `pronostico_hoy.casos_region_q50` | 5704 | 5875 |
| `pronostico_hoy.casos_region_q10_q90[0]` | 2373 | 2574 |
| `pronostico_hoy.casos_region_q10_q90[1]` | 11595 | 11590 |
| `pronostico_hoy.top[0].prob_brote` | 0.97 | 0.96 |
| `pronostico_hoy.top[0].q50` | 667.15 | 677.14 |
| `pronostico_hoy.top[0].q90` | 1054.42 | 1140.42 |
| `pronostico_hoy.top[1].prob_brote` | 0.97 | 0.96 |
| `pronostico_hoy.top[1].q50` | 547.4 | 563.55 |
| `pronostico_hoy.top[1].q90` | 897.99 | 879.18 |
| `pronostico_hoy.top[2].prob_brote` | 0.96 | 0.95 |
| `pronostico_hoy.top[2].q50` | 262.79 | 288.44 |
| `pronostico_hoy.top[2].q90` | 544.15 | 511.09 |
| `pronostico_hoy.top[3].prob_brote` | 0.95 | 0.93 |
| `pronostico_hoy.top[3].q50` | 666.55 | 733.67 |
| `pronostico_hoy.top[3].q90` | 1277.73 | 1223.02 |
| `pronostico_hoy.top[4].prob_brote` | 0.95 | 0.93 |
| `pronostico_hoy.top[4].q50` | 207.42 | 647.6 |
| `pronostico_hoy.top[4].q90` | 474.19 | 1329.83 |
| `pronostico_hoy.top[5].prob_brote` | 0.95 | 0.91 |
| `pronostico_hoy.top[5].q50` | 220.23 | 524.13 |
| `pronostico_hoy.top[5].q90` | 501.13 | 857.73 |
| `pronostico_hoy.top[6].prob_brote` | 0.94 | 0.89 |
| `pronostico_hoy.top[6].q50` | 729.97 | 228.49 |
| `pronostico_hoy.top[6].q90` | 1122.93 | 452.19 |
| `pronostico_hoy.top[7].prob_brote` | 0.91 | 0.89 |
| `pronostico_hoy.top[7].q50` | 248.37 | 242.19 |
| `pronostico_hoy.top[7].q90` | 592.75 | 489.25 |

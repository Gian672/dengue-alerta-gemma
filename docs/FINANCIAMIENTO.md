# Costos, beneficio y financiamiento de Vigía Dengue

Cálculos con cifras públicas. Lo marcado como **supuesto** es nuestro y se puede ajustar.

## 1. Cuánto cuesta un caso de dengue en el Perú

| Concepto | Valor | Fuente |
|---|---|---|
| Costo directo por caso ambulatorio | S/ 550 | BCRP, Revista Moneda 204 (cita a Shepard 2011) |
| Costo directo por caso hospitalizado | S/ 1,952 | BCRP, Revista Moneda 204 |
| Costo económico total del dengue en 2024 (Perú) | S/ 241 millones (S/ 124–543 M) | BCRP, Revista Moneda 204 |
| Casos 2024 (Perú) | 258,384 | CDC-MINSA, sala situacional |
| **Costo económico promedio por caso** | **≈ S/ 933** | 241 M / 258,384 |
| Proporción con signos de alarma / grave en Piura | 12.3% / 0.3% | CDC-MINSA 2012–2025 (`reports/tasas_severidad.json`) |
| Costo directo ponderado (Piura) | ≈ S/ 727 por caso | cálculo propio con las cifras de arriba |

## 2. Lo que costó y lo que viene en Piura

| Escenario | Casos | Costo económico (≈ S/ 933 por caso) | Hospitalizaciones esperadas |
|---|---|---|---|
| Piura 2026 (hasta SE 49, CDC) | 25,125 | **≈ S/ 23.4 millones** | ≈ 3,180 |
| Próximas 4 semanas, mediana del modelo | 5,875 | ≈ S/ 5.5 millones | ≈ 740 |
| Próximas 4 semanas, rango 80% | 2,574 – 11,590 | S/ 2.4 – 10.8 millones | 330 – 1,470 |

La proyección corresponde al modelo congelado en 2025 sin clima de 2026 (`reports/validacion_2026.json`, SE 49). Las hospitalizaciones se aproximan sumando las tasas de alarma y gravedad sin redondear de `reports/tasas_severidad.json` y redondeando el resultado a decenas.

Para comparar: el presupuesto del Minsa para dengue en Piura fue de S/ 8.8 M (2024), S/ 5.1 M (2025) y S/ 7.8 M (2026).

## 3. Cuánto cuesta Vigía Dengue (supuestos)

| Rubro | Costo anual |
|---|---|
| Computadora para correr Gemma local (sin nube ni licencias) | S/ 4,000 (una vez) |
| Analista de datos medio tiempo en la DIRESA (12 × S/ 4,000) | S/ 48,000 |
| Capacitación a epidemiólogos y jefes de brigada | S/ 6,000 |
| Contingencia (10%) | S/ 5,800 |
| **Total año 1** | **≈ S/ 63,800** |

El software es libre (Apache 2.0) y Gemma corre sin internet: no hay costo de API.

## 4. Retorno

- **Punto de equilibrio:** el sistema se paga si ayuda a evitar **68 casos al año**, es decir **0.27%** de los casos de Piura 2026.
- Si la alerta temprana permite reubicar brigadas y evitar el **1%** de los casos de un año como 2026: ≈ S/ 234 mil ahorrados, **3.7 veces** el costo.
- Con un **5%** evitado: ≈ S/ 1.2 millones, **18 veces**. Con un **10%**: ≈ S/ 2.3 millones, **37 veces**.
- **Tiempo para intervenir.** En la validación de 2026, 34 de los 44 distritos con brote recibieron alguna alerta. Solo en **15 de 44** hubo un aviso cuyas cuatro semanas pronosticadas incluían el inicio del primer brote. La mediana de **4 semanas** corresponde a esos 15 distritos. En los otros 29 no se acreditó ese margen de intervención. Los casos evitados y el ahorro son supuestos del escenario. La validación no mide el despliegue de brigadas ni su efecto ([reporte](../reports/validacion_2026.json)).

## 5. Dónde financiarlo

| Fuente | Qué ofrece | Encaje |
|---|---|---|
| **ProCiencia – Concytec** (concursos E041 2026: investigación aplicada, desarrollo tecnológico, desafíos de innovación para el desarrollo regional) | Fondos no reembolsables; en 2026 financió 75 proyectos de investigación básica con S/ 16 M | Piloto con la DIRESA Piura como entidad usuaria |
| **Minsa – Plan Nacional de Prevención y Control del Dengue** | Transferencias anuales a regiones (Piura 2026: S/ 7.8 M) | Pagar el analista y la capacitación como parte de la vigilancia |
| **Gobierno Regional de Piura** | Ha asignado presupuesto propio para control vectorial (p. ej. S/ 3.5 M) | Cofinanciar el piloto |
| **Plan ante El Niño de la DIRESA Piura** | En 2026 pidió S/ 1.5 M adicionales para Piura-Sechura | Priorizar con el sistema dónde gastar ese dinero |

## Fuentes

- BCRP, Revista Moneda N° 204, "Costo del dengue en el Perú": https://www.bcrp.gob.pe/docs/publicaciones/revista-moneda/moneda-204/moneda-204-14.pdf
- CDC-MINSA, Sala situacional diaria de dengue: https://app7.dge.gob.pe/maps2/shiny_sala_diaria_web/?enf=dengue
- DIRESA Piura (presupuesto 2026, S/ 7.847 M): https://www.gob.pe/institucion/regionpiura-diresa/noticias/1355372
- El Tiempo, presupuesto 2024 y 2025: https://eltiempo.pe/local/piura-inicia-el-ano-sin-dinero-para-combatir-al-dengue/
- Defensoría del Pueblo, NP 533-2026: https://www.defensoria.gob.pe/wp-content/uploads/2026/09/NP-533-2026-DP.pdf
- Andina, GORE Piura S/ 3.5 M: https://andina.pe/ingles/noticia-piura-gore-dispone-mas-s-35-millones-para-reforzar-lucha-contra-dengue-1004669.aspx
- El Peruano, Concytec financia 75 proyectos (S/ 16 M): https://elperuano.pe/noticia/299327
- ProCiencia, bases Proyectos de Investigación Aplicada 2026: https://prociencia.gob.pe/

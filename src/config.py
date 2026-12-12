"""Configuración central del proyecto.

Todos los parámetros que el equipo puede querer cambiar están aquí.
"""
import os
from pathlib import Path

# --- Rutas -----------------------------------------------------------------
ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROC = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
DOCS = ROOT / "docs"

for _p in (DATA_RAW, DATA_PROC, REPORTS, DOCS):
    _p.mkdir(parents=True, exist_ok=True)

PANEL = DATA_PROC / "panel.csv"                      # semana × distrito, listo para modelar
PRED_BACKTEST = DATA_PROC / "predicciones_backtest.csv"
PRON_ACTUAL = DATA_PROC / "pronostico_actual.csv"    # lo que consume el agente y el dashboard
PANEL_OPERATIVO = DATA_PROC / "panel_operativo.csv"  # panel + casos recientes (2026), para el pronóstico de hoy
METRICAS = REPORTS / "metricas.json"

# --- Parámetros del problema -----------------------------------------------
# Pronosticamos la SUMA de casos de las próximas HORIZONTE semanas (t+1 ... t+H).
HORIZONTE = 4

# La notificación de casos llega con retraso: en la semana t solo conocemos
# los casos hasta t - RETRASO_NOTIFICACION. El modelo respeta esto para no
# "hacer trampa" con información que en la vida real no tendríamos.
RETRASO_NOTIFICACION = 1
# Índices de El Niño (ONI, ICEN, E, C): media móvil de 3 meses centrada que se
# publica ~2 meses después del mes de referencia -> ~9 semanas de rezago.
RETRASO_INDICES_NINO = 9

# Ensamble de dos modelos de cuantiles (se promedian sus pronósticos):
#  - "nivel": aprende directamente los casos. Muy preciso en semanas normales, pero los
#    árboles no extrapolan: no puede proyectar un brote mayor a los vistos antes.
#  - "crecimiento": aprende log(1+y) − log(1+casos recientes), o sea la tasa de
#    crecimiento. Proyecta mejor los brotes récord (2017, 2023), pero exagera más.
# En el backtest real de Piura el promedio de ambos tuvo el menor error.
ENSAMBLE = ("nivel", "crecimiento")

# Cuantiles del pronóstico probabilístico (intervalo del 80%: 10% a 90%).
QUANTILES = (0.1, 0.5, 0.9)

# Un distrito está "en brote" si los casos de las próximas H semanas superan
# el percentil PERCENTIL_BROTE de su propia historia (calculado SOLO con datos
# de entrenamiento), con un mínimo de MIN_CASOS_BROTE casos.
PERCENTIL_BROTE = 0.90
MIN_CASOS_BROTE = 5

# Umbral de alerta elegido por COSTOS, no a ojo (regla de decisión de Bayes):
# alertar conviene si  p · costo_brote_no_alertado  >  (1 − p) · costo_falsa_alarma
#   =>  p > costo_falsa_alarma / (costo_falsa_alarma + costo_brote_no_alertado)
# Supuesto: no alertar un brote real cuesta 4 veces más que una falsa alarma.
COSTO_FALSA_ALARMA = 1.0
COSTO_BROTE_NO_ALERTADO = 4.0
UMBRAL_ALERTA = COSTO_FALSA_ALARMA / (COSTO_FALSA_ALARMA + COSTO_BROTE_NO_ALERTADO)  # = 0.20

# Años mínimos de historia antes del primer año de backtest.
ANIOS_MIN_ENTRENAMIENTO = 3

# --- Optimización de brigadas -------------------------------------------------
# Supuesto (a calibrar con la DIRESA): cada brigada adicional en un distrito
# evita esta fracción de los casos que todavía quedan.
EFICACIA_BRIGADA = 0.15

# --- Gemma / Ollama ------------------------------------------------------------
# Usa el tag de Gemma que tengan descargado (ver `ollama list`).
GEMMA_MODEL = os.getenv("GEMMA_MODEL", "gemma4:e2b")
OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")

# Modo "thinking" de Gemma 4: más lento. Apagado por defecto para la demo.
GEMMA_PENSAR = os.getenv("GEMMA_PENSAR", "0") == "1"

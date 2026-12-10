"""Mide qué tan rápido responde Gemma en esta laptop, con una pregunta real del agente.

    python -m src.medir_gemma

Prueba gemma4:e4b y gemma4:e2b (los que estén descargados), y recomienda cuál usar
en la demo. Guarda el resultado en reports/velocidad_gemma.json.
"""
import json
import time

from . import agente
from .config import REPORTS

MODELOS = ["gemma4:e4b", "gemma4:e2b"]
PREGUNTA = "¿Qué distritos debo priorizar esta semana y cuántas camas voy a necesitar?"
LIMITE_FLUIDO = 20   # segundos: respuesta cómoda para una demo en vivo
LIMITE_ACEPTABLE = 40


def instalados():
    try:
        lista = agente._cliente().list()
        modelos = lista["models"] if isinstance(lista, dict) else lista.models
        return {getattr(m, "model", None) or m.get("model") or m.get("name") for m in modelos}
    except Exception as e:  # noqa: BLE001
        print(f"✗ No pude conectarme a Ollama: {e}\n  ¿Está abierto Ollama (la llamita junto al reloj)?")
        return set()


def medir(modelo):
    agente.GEMMA_MODEL = modelo
    print(f"\n▶ {modelo}: calentando (carga el modelo en memoria)...", flush=True)
    t0 = time.time()
    agente.responder("hola")
    carga = time.time() - t0
    tiempos = []
    for i in range(2):
        t0 = time.time()
        out = agente.responder(PREGUNTA)
        tiempos.append(time.time() - t0)
        print(f"   prueba {i + 1}: {tiempos[-1]:.1f} s "
              f"(herramientas: {[h['nombre'] for h in out['herramientas_usadas']]})", flush=True)
    return {"carga_inicial_s": round(carga, 1), "respuesta_promedio_s": round(sum(tiempos) / 2, 1),
            "ejemplo_respuesta": out["respuesta"][:400]}


def main():
    disp = instalados()
    if not disp:
        return
    resultados = {}
    for m in MODELOS:
        if m in disp:
            resultados[m] = medir(m)
        else:
            print(f"\n(–) {m} no está descargado. Para probarlo: ollama pull {m}")
    if not resultados:
        return
    print("\n" + "=" * 60)
    for m, r in resultados.items():
        t = r["respuesta_promedio_s"]
        nivel = "✅ fluido" if t <= LIMITE_FLUIDO else ("🟡 aceptable" if t <= LIMITE_ACEPTABLE else "🔴 lento")
        print(f"{m:12}  {t:5.1f} s por respuesta   {nivel}")
    rapidos = [m for m in MODELOS if m in resultados
               and resultados[m]["respuesta_promedio_s"] <= LIMITE_FLUIDO]
    reco = rapidos[0] if rapidos else min(resultados, key=lambda m: resultados[m]["respuesta_promedio_s"])
    print(f"\n👉 Recomendación para la demo: {reco}")
    print("=" * 60)
    (REPORTS / "velocidad_gemma.json").write_text(
        json.dumps({"resultados": resultados, "recomendado": reco}, indent=2, ensure_ascii=False),
        encoding="utf-8")


if __name__ == "__main__":
    main()

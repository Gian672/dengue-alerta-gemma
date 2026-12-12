"""Agente Gemma (local, vía Ollama) que usa el modelo quant como herramienta.

Flujo en dos pasos (funciona con cualquier tamaño de Gemma, aunque el modelo
no tenga "function calling" nativo):
  1. PLANIFICAR: Gemma lee la pregunta y responde en JSON qué herramientas usar.
  2. RESPONDER: ejecutamos esas herramientas en Python y Gemma redacta la
     respuesta usando SOLO esos resultados (no inventa cifras).

Uso:
    python -m src.agente "¿Qué distritos debo priorizar esta semana?"
"""
import json
import sys

from .config import GEMMA_MODEL, GEMMA_PENSAR as PENSAR, OLLAMA_HOST
from .herramientas import HERRAMIENTAS, ejecutar

SISTEMA = """Eres "Vigía Dengue", un asistente de salud pública que apoya a funcionarios \
de la DIRESA y de centros de salud del Perú a prevenir brotes de dengue.
Reglas:
- Responde en español claro y concreto, como para un funcionario ocupado.
- Usa SOLO las cifras que te entregan las herramientas. Nunca inventes números.
- Cuando hay riesgo, termina con acciones concretas: eliminación de criaderos y \
control larvario (efectivos ANTES del pico), fumigación focalizada, preparar unidades \
febriles, comunicación a la población sobre tapar recipientes de agua y signos de alarma.
- Expresa las probabilidades en porcentaje (ej. "77% de probabilidad de brote").
- "rango_80pct" es un intervalo con 80% de confianza: di "lo más probable son X casos; \
con 80% de confianza, entre A y B". NUNCA digas "incertidumbre del 80%".
- "rango_50pct" es el rango más probable (50% de confianza): úsalo si piden "lo más probable".
- Recuerda brevemente que es un pronóstico, no una certeza.
- Sé breve: máximo 150 palabras, con viñetas.
- No menciones nombres internos de herramientas ni de variables (como ranking_riesgo).
- No des diagnósticos médicos individuales."""

PLAN = """Herramientas disponibles:
{catalogo}

Pregunta del usuario: "{pregunta}"

Decide qué herramientas usar (máximo 3). Responde SOLO con JSON con este formato:
{{"herramientas": [{{"nombre": "...", "argumentos": {{...}}}}]}}
Si la pregunta no necesita datos, responde {{"herramientas": []}}."""


def _cliente():
    try:
        from ollama import Client
    except ImportError as e:
        raise RuntimeError("Instala la librería: pip install ollama") from e
    return Client(host=OLLAMA_HOST)


def _chat(mensajes, formato=None, largo: int | None = None) -> str:
    cliente = _cliente()
    # keep_alive: Gemma se queda cargado en memoria 30 minutos (la primera carga tarda).
    # num_predict: limita el largo de la respuesta para que sea rápida en la demo.
    kwargs = dict(model=GEMMA_MODEL, messages=mensajes, format=formato, keep_alive="30m",
                  options={"temperature": 0.2,
                           "num_predict": largo or (200 if formato else 450)})
    try:
        try:
            # Gemma 4 "piensa" antes de responder: lo apagamos para que sea más
            # rápido en la demo (los números ya los calcula el modelo quant).
            r = cliente.chat(**kwargs, think=PENSAR)
        except TypeError:  # versión antigua de la librería ollama
            kwargs.pop("keep_alive", None)
            r = cliente.chat(**kwargs)
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(
            f"No pude hablar con Gemma ({GEMMA_MODEL}) en {OLLAMA_HOST}. "
            f"¿Está corriendo Ollama y descargaste el modelo (`ollama pull {GEMMA_MODEL}`)? "
            f"Detalle: {e}") from e
    return r["message"]["content"]


def planificar(pregunta: str) -> list[dict]:
    catalogo = "\n".join(f"- {n}: {d}" for n, (_, d) in HERRAMIENTAS.items())
    crudo = _chat([{"role": "system", "content": SISTEMA},
                   {"role": "user", "content": PLAN.format(catalogo=catalogo, pregunta=pregunta)}],
                  formato="json")
    try:
        plan = json.loads(crudo).get("herramientas", [])
    except (json.JSONDecodeError, AttributeError):
        plan = []
    validos = [p for p in plan if isinstance(p, dict) and p.get("nombre") in HERRAMIENTAS][:3]
    # Red de seguridad: si Gemma no eligió nada útil, damos el panorama general
    return validos or [{"nombre": "ranking_riesgo", "argumentos": {"top": 5}}]


def responder(pregunta: str, historial: list[dict] | None = None, verbose: bool = False) -> dict:
    plan = planificar(pregunta)
    resultados = [{"herramienta": p["nombre"],
                   "resultado": ejecutar(p["nombre"], p.get("argumentos"))} for p in plan]
    if verbose:
        print("Plan de Gemma:", json.dumps(plan, ensure_ascii=False))
    contexto = json.dumps(resultados, ensure_ascii=False, default=str)
    mensajes = [{"role": "system", "content": SISTEMA}]
    mensajes += (historial or [])[-6:]
    mensajes.append({"role": "user", "content":
                     f"Pregunta: {pregunta}\n\nDatos de las herramientas (única fuente "
                     f"de cifras):\n{contexto}\n\nResponde la pregunta."})
    return {"respuesta": _chat(mensajes), "herramientas_usadas": plan, "datos": resultados}


def redactar_alerta(distrito: str) -> str:
    """Genera el texto de alerta para enviar al responsable del distrito."""
    datos = ejecutar("detalle_distrito", {"distrito": distrito})
    return _chat([{"role": "system", "content": SISTEMA},
                  {"role": "user", "content":
                   "Redacta una alerta breve (máximo 120 palabras) para el jefe del centro "
                   "de salud con: nivel de riesgo, por qué (clima y casos recientes), y 3 "
                   f"acciones para esta semana. Datos: {json.dumps(datos, ensure_ascii=False)}"}])


if __name__ == "__main__":
    pregunta = " ".join(sys.argv[1:]) or "¿Qué distritos debo priorizar esta semana y por qué?"
    out = responder(pregunta, verbose=True)
    print("\n" + out["respuesta"])

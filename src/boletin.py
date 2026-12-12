"""Boletín semanal automático escrito por Gemma.

Aquí Gemma no solo conversa: PRODUCE el entregable que la DIRESA envía cada semana.
  1. Elige los distritos en alerta (los de mayor probabilidad de brote).
  2. Para cada uno, Gemma redacta:
       - una alerta técnica para el jefe del centro de salud, y
       - un mensaje para la comunidad en lenguaje simple (WhatsApp, radio, perifoneo).
  3. Gemma redacta el resumen regional (riesgo, brigadas y camas).
  4. Un verificador revisa que CADA cifra del texto de Gemma exista en los datos
     de las herramientas: si Gemma escribe un número que no salió del modelo, se marca.

Uso:
    python -m src.boletin                      # pronóstico actual, top 3 distritos
    python -m src.boletin --replay 2023-03-05  # como si fuera esa semana (demo)
    python -m src.boletin --top 5 --brigadas 15
"""
import argparse
import json
import re
from datetime import datetime

from . import herramientas
from .agente import SISTEMA, _chat
from .config import REPORTS, UMBRAL_ALERTA

CARPETA = REPORTS / "boletines"

# ---------------------------------------------------------------------------
# Verificador de cifras: Gemma no puede inventar números
# ---------------------------------------------------------------------------
_NUM = re.compile(r"(?<![\w.])\d{1,3}(?:[.,]\d{3})+(?![\d])|\d+(?:[.,]\d+)?")


def _a_numero(s: str) -> float | None:
    s = s.strip()
    if re.fullmatch(r"\d{1,3}(?:[.,]\d{3})+", s):        # 8,714 o 8.714 -> miles
        return float(re.sub(r"[.,]", "", s))
    try:
        return float(s.replace(",", "."))
    except ValueError:
        return None


def numeros_en(texto: str) -> list[float]:
    return [n for n in (_a_numero(m) for m in _NUM.findall(texto)) if n is not None]


def _numeros_de_datos(obj, out: set):
    """Todas las cifras que hay en los resultados de las herramientas."""
    if isinstance(obj, bool) or obj is None:
        return
    if isinstance(obj, (int, float)):
        out.add(float(obj))
        if 0 <= obj <= 1:                       # proporciones -> también en porcentaje
            out.add(round(100 * float(obj)))
    elif isinstance(obj, str):
        out.update(numeros_en(obj))             # fechas, supuestos escritos, etc.
    elif isinstance(obj, dict):
        for v in obj.values():
            _numeros_de_datos(v, out)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _numeros_de_datos(v, out)


def _valores_etiquetados(obj, ruta="", out=None):
    """Lista (ruta_en_minúsculas, valor) de cada cifra de los datos."""
    out = [] if out is None else out
    if isinstance(obj, bool) or obj is None:
        return out
    if isinstance(obj, (int, float)):
        out.append((ruta.lower(), float(obj)))
        if 0 <= obj <= 1:
            out.append((ruta.lower(), float(round(100 * float(obj)))))
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _valores_etiquetados(v, f"{ruta}.{k}", out)
    elif isinstance(obj, (list, tuple)):
        for k, v in enumerate(obj):
            _valores_etiquetados(v, f"{ruta}.{k}", out)
    return out


# palabra en el texto -> qué rutas de los datos pueden respaldar esa cifra
_ETIQUETAS = {
    "uci": lambda r: "uci" in r,
    "cama": lambda r: "cama" in r and "uci" not in r,
    "caso": lambda r: any(w in r for w in ("caso", "rango", "umbral_brote", "q10", "q50", "q90")),
    "brigada": lambda r: "brigada" in r,
    "distrito": lambda r: "distrito" in r.rsplit(".", 1)[-1],
}


def _cerca(n: float, v: float) -> bool:
    """Coincidencia con tolerancia de redondeo: exacta en cifras chicas, 2% en grandes."""
    return abs(n - v) <= (0.5 if abs(v) < 20 else 0.02 * abs(v))


def _etiqueta_de(texto: str, fin: int) -> str | None:
    """Palabra clave que sigue a la cifra (antes de la siguiente cifra), p. ej. '12 camas UCI'."""
    ventana = texto[fin:fin + 30].lower()
    corte = re.search(r"\d", ventana)
    ventana = ventana[:corte.start()] if corte else ventana
    pos = {k: ventana.find(k) for k in _ETIQUETAS if ventana.find(k) >= 0}
    if not pos:
        return None
    k = min(pos, key=pos.get)
    if k == "cama" and "uci" in ventana[pos[k]:pos[k] + 14]:
        return "uci"
    return k


def verificar_cifras(texto: str, datos, permitidos_extra=()) -> dict:
    """Revisa que cada cifra del texto (1) exista en los datos y (2) si va con una
    etiqueta ('camas', 'UCI', 'casos', 'brigadas', 'distritos'), corresponda a un
    dato con esa misma etiqueta. Así '12 camas UCI' con el 12 de otra variable falla.
    """
    from .config import HORIZONTE
    etiquetados = _valores_etiquetados(datos)
    validos = {v for _, v in etiquetados}
    validos.update(float(x) for x in permitidos_extra)
    validos.update(float(x) for x in range(1, HORIZONTE + 1))   # "próximas 4 semanas"
    no_encontradas, mal_etiquetadas, revisadas = [], [], 0
    for m in _NUM.finditer(texto):
        n = _a_numero(m.group())
        if n is None:
            continue
        inicio_linea = texto.rfind("\n", 0, m.start()) + 1
        if texto[inicio_linea:m.start()].strip(" -*#") == "" and texto[m.end():m.end() + 1] in ".)":
            continue                                    # viñeta numerada "1." / "2)"
        if m.start() > 0 and texto[m.start() - 1] in "pPqQ":
            continue                                    # nombre de percentil: p90, q50
        revisadas += 1
        sigue = texto[m.end():m.end() + 2].lstrip()
        if n in (50.0, 80.0, 90.0) and sigue.startswith("%"):
            continue                                    # nivel de confianza "80%"
        if not any(_cerca(n, v) for v in validos):
            no_encontradas.append(n)
            continue
        etiqueta = _etiqueta_de(texto, m.end())
        if etiqueta:
            candidatos = [v for r, v in etiquetados if _ETIQUETAS[etiqueta](r)]
            if candidatos and not any(_cerca(n, v) for v in candidatos):
                mal_etiquetadas.append(f"{m.group()} {etiqueta}")
    vacio = not texto or not texto.strip()
    return {"cifras_revisadas": revisadas,
            "cifras_no_encontradas": sorted(set(no_encontradas)),
            "cifras_con_etiqueta_incorrecta": sorted(set(mal_etiquetadas)),
            "texto_vacio": vacio,
            "ok": not (no_encontradas or mal_etiquetadas or vacio)}


# ---------------------------------------------------------------------------
# Redacción con Gemma
# ---------------------------------------------------------------------------
PEDIDO_DISTRITO = """Datos del distrito (única fuente de cifras):
{datos}

Escribe DOS textos y responde SOLO con JSON con este formato:
{{"alerta_tecnica": "...", "mensaje_comunidad": "..."}}

1. "alerta_tecnica": para el jefe del centro de salud. Máximo 110 palabras, con viñetas.
   Incluye nivel de riesgo y probabilidad de brote, casos esperados con su rango del 80%,
   por qué (casos recientes y lluvia frente a lo normal) y 3 acciones para esta semana.
2. "mensaje_comunidad": para los vecinos, por WhatsApp o radio. Máximo 70 palabras.
   Lenguaje muy simple, sin porcentajes ni términos técnicos. Pide tapar y lavar los
   recipientes con agua, eliminar objetos que junten agua, y acudir al centro de salud
   ante fiebre con dolor de cabeza, dolor de barriga fuerte o sangrado. Nombra el distrito."""

PEDIDO_REGIONAL = """Datos de la región (única fuente de cifras):
{datos}

Redacta el RESUMEN EJECUTIVO del boletín semanal de dengue para el director de la DIRESA.
Máximo 150 palabras, con viñetas:
- cuántos distritos están en alerta en total (de cuántos) y cuáles tienen mayor riesgo;
- dónde mandar las brigadas (todos los distritos del reparto) y cuántos casos se evitarían;
- casos esperados en la región (escenario central y pesimista p90);
- camas de hospital y camas UCI en la semana pico (escenario central y pesimista p90).
No confundas casos con camas: usa cada cifra con la etiqueta que tiene en los datos.
Termina recordando que es un pronóstico, no una certeza."""


def _json_seguro(crudo: str) -> dict:
    try:
        return json.loads(crudo)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", crudo, flags=re.S)
        return json.loads(m.group(0)) if m else {}


def redactar_distrito(nombre: str) -> dict:
    datos = herramientas.detalle_distrito(nombre)
    crudo = _chat([{"role": "system", "content": SISTEMA},
                   {"role": "user", "content": PEDIDO_DISTRITO.format(
                       datos=json.dumps(datos, ensure_ascii=False))}], formato="json", largo=600)
    textos = _json_seguro(crudo)
    tecnica = str(textos.get("alerta_tecnica", "")).strip()
    comunidad = str(textos.get("mensaje_comunidad", "")).strip()
    return {"distrito": datos.get("distrito", nombre), "provincia": datos.get("provincia", ""),
            "datos": datos, "alerta_tecnica": tecnica, "mensaje_comunidad": comunidad,
            "verificacion": verificar_cifras(tecnica + "\n" + comunidad, datos)}


def redactar_regional(top: int, brigadas: int) -> dict:
    rk = herramientas.ranking_riesgo(top=top)
    br = herramientas.plan_brigadas(n_brigadas=brigadas)
    mc = herramientas.recursos_hospitalarios("region")
    pron = herramientas._pron()
    datos = {  # resumen con etiquetas claras: así Gemma no confunde casos con camas
        "semana_base": rk["semana_base"],
        "distritos_en_alerta_total": int((pron["prob_brote"] >= UMBRAL_ALERTA).sum()),
        "distritos_totales": int(len(pron)),
        "umbral_alerta_pct": rk["umbral_alerta_pct"],
        "distritos_con_mayor_riesgo": [
            {k: d[k] for k in ("distrito", "provincia", "probabilidad_brote_pct",
                               "casos_esperados", "rango_80pct")} for d in rk["distritos"]],
        "plan_brigadas": {"brigadas_disponibles": br["n_brigadas"],
                          "casos_evitados_estimados": br["casos_evitados_total_estimado"],
                          "reparto": [{"distrito": a["distrito"], "brigadas": int(a["brigadas"])}
                                      for a in br["asignacion"]]},
        "casos_region_prox_4_semanas": {"escenario_central": round(mc["casos"]["mediana"]),
                                        "escenario_pesimista_p90": round(mc["casos"]["p90"])},
        "camas_hospital_semana_pico": {"escenario_central": round(mc["camas"]["mediana"]),
                                       "escenario_pesimista_p90": round(mc["camas"]["p90"])},
        "camas_uci_semana_pico": {"escenario_central": round(mc["camas_uci"]["mediana"]),
                                  "escenario_pesimista_p90": round(mc["camas_uci"]["p90"])},
    }
    texto = _chat([{"role": "system", "content": SISTEMA},
                   {"role": "user", "content": PEDIDO_REGIONAL.format(
                       datos=json.dumps(datos, ensure_ascii=False, default=str))}], largo=600)
    return {"datos": datos, "texto": texto.strip(),
            "verificacion": verificar_cifras(texto, datos, permitidos_extra=[top, brigadas])}


def generar(top: int = 3, brigadas: int = 15, replay: str | None = None, avance=None) -> dict:
    """Genera el boletín completo. `avance(texto)` sirve para mostrar progreso en el dashboard."""
    herramientas.FECHA_REPLAY = replay
    avisar = avance or (lambda t: print(t, flush=True))
    ranking = herramientas.ranking_riesgo(top=top)
    en_alerta = [d for d in ranking["distritos"] if d["en_alerta"]] or ranking["distritos"][:1]
    avisar(f"Gemma redacta el resumen regional ({len(en_alerta)} distritos priorizados)...")
    regional = redactar_regional(top, brigadas)
    distritos = []
    for i, d in enumerate(en_alerta, 1):
        avisar(f"Gemma redacta la alerta y el mensaje para {d['distrito']} ({i}/{len(en_alerta)})...")
        distritos.append(redactar_distrito(d["distrito"]))
    return {"semana_base": ranking["semana_base"], "replay": replay,
            "generado": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "regional": regional, "distritos": distritos}


def a_markdown(b: dict) -> str:
    def sello(v):
        return ("✅ Cifras verificadas contra el modelo" if v["ok"] else
                "⚠️ Revisar cifras no encontradas en los datos: "
                + ", ".join(f"{x:g}" for x in v["cifras_no_encontradas"]))
    modo = f" (replay: como si fuera {b['replay']})" if b["replay"] else ""
    partes = [f"# Boletín semanal de dengue: Piura",
              f"Semana base: {b['semana_base']}{modo} · Generado: {b['generado']} · "
              f"Redactado por Gemma local; cifras del modelo Vigía Dengue.", "",
              "## Resumen ejecutivo", b["regional"]["texto"], "",
              f"_{sello(b['regional']['verificacion'])}_", ""]
    for d in b["distritos"]:
        partes += [f"## {d['distrito']} ({d['provincia']})", "",
                   "### Alerta para el centro de salud", d["alerta_tecnica"], "",
                   "### Mensaje para la comunidad", d["mensaje_comunidad"], "",
                   f"_{sello(d['verificacion'])}_", ""]
    partes += ["---", "Es un pronóstico, no una certeza. Las cifras salen del modelo cuantitativo "
               "(backtest 2003-2025); Gemma solo las redacta."]
    return "\n".join(partes)


def guardar(b: dict) -> str:
    CARPETA.mkdir(parents=True, exist_ok=True)
    nombre = f"boletin_{b['replay'] or b['semana_base']}.md"
    (CARPETA / nombre).write_text(a_markdown(b), encoding="utf-8")
    (CARPETA / nombre.replace(".md", ".json")).write_text(
        json.dumps(b, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return str(CARPETA / nombre)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Boletín semanal de dengue redactado por Gemma")
    ap.add_argument("--top", type=int, default=3, help="distritos a incluir (los de mayor riesgo)")
    ap.add_argument("--brigadas", type=int, default=15)
    ap.add_argument("--replay", default=None, help="fecha pasada, ej. 2023-03-05")
    a = ap.parse_args()
    bol = generar(a.top, a.brigadas, a.replay)
    print("\nBoletín guardado en:", guardar(bol))

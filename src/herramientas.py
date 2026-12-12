"""Herramientas que el agente Gemma puede usar.

Idea clave: Gemma NO calcula números. Los números salen de aquí (del modelo
quant y de los datos); Gemma decide qué herramienta usar y explica el resultado.
"""
import json
import unicodedata

import pandas as pd

from .config import (HORIZONTE, METRICAS, PANEL, PANEL_OPERATIVO, PRED_BACKTEST, PRON_ACTUAL,
                     RETRASO_INDICES_NINO, RETRASO_NOTIFICACION, UMBRAL_ALERTA)
from .optimizacion import asignar_brigadas


def _norm(t):
    return unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower().strip()


# Modo "replay": si se fija una fecha pasada, las herramientas responden como si
# estuviéramos en esa semana (usando el pronóstico fuera de muestra del backtest).
# Ideal para la demo: "esto es lo que el sistema habría dicho en marzo de 2023".
FECHA_REPLAY = None


def _pron():
    if FECHA_REPLAY is not None:
        b = pd.read_csv(PRED_BACKTEST, dtype={"ubigeo": str}, parse_dates=["fecha"])
        b = b[b["fecha"] == pd.Timestamp(FECHA_REPLAY)].copy()
        b["semanas_pronosticadas"] = HORIZONTE
        return b
    return pd.read_csv(PRON_ACTUAL, dtype={"ubigeo": str}, parse_dates=["fecha"])


def _buscar_distrito(pron, nombre):
    m = pron[pron["distrito"].map(_norm) == _norm(nombre)]
    if m.empty:
        m = pron[pron["distrito"].map(_norm).str.contains(_norm(nombre), regex=False)]
    return m


def ranking_riesgo(top: int = 10) -> dict:
    """Distritos ordenados por probabilidad de brote en las próximas semanas."""
    p = _pron().sort_values("prob_brote", ascending=False).head(int(top))
    return {
        "semana_base": p["fecha"].max().strftime("%Y-%m-%d"),
        "horizonte_semanas": int(p["semanas_pronosticadas"].iloc[0]),
        "umbral_alerta_pct": round(100 * UMBRAL_ALERTA),
        "distritos": [
            {"distrito": r.distrito, "provincia": r.provincia,
             "probabilidad_brote_pct": round(100 * r.prob_brote),
             "casos_esperados": round(r.q50), "rango_80pct": [round(r.q10), round(r.q90)],
             "rango_50pct": [round(getattr(r, "q25", r.q10)), round(getattr(r, "q75", r.q90))],
             "en_alerta": bool(r.prob_brote >= UMBRAL_ALERTA)}
            for r in p.itertuples()],
    }


def detalle_distrito(distrito: str) -> dict:
    """Pronóstico y contexto reciente (casos y clima) de un distrito."""
    pron = _pron()
    m = _buscar_distrito(pron, distrito)
    if m.empty:
        return {"error": f"No encontré el distrito '{distrito}'.",
                "distritos_disponibles": sorted(pron["distrito"].tolist())[:50]}
    r = m.iloc[0]
    panel = None
    if FECHA_REPLAY is None and PANEL_OPERATIVO.exists():
        panel = pd.read_csv(PANEL_OPERATIVO, dtype={"ubigeo": str}, parse_dates=["fecha"])
    if panel is None or panel["fecha"].max() != r["fecha"]:
        panel = pd.read_csv(PANEL, dtype={"ubigeo": str}, parse_dates=["fecha"])
    h = panel[(panel["ubigeo"] == r["ubigeo"]) & (panel["fecha"] <= r["fecha"])].sort_values("fecha")
    # Casos: solo los ya notificados (hasta t - RETRASO), los mismos que vio el modelo
    hc = h[h["fecha"] <= r["fecha"] - pd.Timedelta(weeks=RETRASO_NOTIFICACION)]
    ult8 = h.tail(8)
    mismas_semanas = h[h["semana"].isin(ult8["semana"]) & (h["fecha"] < ult8["fecha"].min())]
    # El panel histórico solo contiene lluvia observada.
    lluvia = "precip_mm_observada" if "precip_mm_observada" in h else "precip_mm"
    actual = h[h["fecha"] == r["fecha"]]
    dias = 0
    if not actual.empty and pd.notna(actual.iloc[0][lluvia]):
        dias = int(actual.iloc[0].get("dias_clima", 7))
    lluvia_reciente = ult8[lluvia].sum(min_count=8) if dias else None
    lluvia_normal = mismas_semanas.groupby("anio")[lluvia].sum().mean()
    corte = r["fecha"] - pd.Timedelta(weeks=RETRASO_INDICES_NINO)
    icen = h.loc[h["fecha"] <= corte, "icen"].dropna()
    temp4 = h.tail(4)["temp_c"].mean()
    return {
        "distrito": r["distrito"], "provincia": r["provincia"],
        "probabilidad_brote_pct": round(100 * float(r["prob_brote"])),
        "en_alerta": bool(r["prob_brote"] >= UMBRAL_ALERTA),
        "casos_esperados_prox_4_semanas": round(float(r["q50"])),
        "rango_80pct": [round(float(r["q10"])), round(float(r["q90"]))],
        "rango_50pct": [round(float(r.get("q25", r["q10"]))), round(float(r.get("q75", r["q90"])))],
        "umbral_brote_casos": round(float(r["umbral_brote"])),
        "casos_ultimas_4_semanas_notificadas": int(hc.tail(4)["casos"].sum()),
        "casos_4_semanas_previas": int(hc.tail(8).head(4)["casos"].sum()),
        "lluvia_ultimas_8_semanas_mm": (round(float(lluvia_reciente), 1)
                                        if pd.notna(lluvia_reciente) else None),
        "lluvia_semana_actual_incompleta": dias < 7,
        "dias_clima_semana_actual": dias,
        "lluvia_normal_mismas_semanas_mm": (round(float(lluvia_normal), 1)
                                            if pd.notna(lluvia_normal) and pd.notna(lluvia_reciente)
                                            else None),
        "temperatura_promedio_4_semanas_c": round(float(temp4), 1) if pd.notna(temp4) else None,
        "icen_ultimo": round(float(icen.iloc[-1]), 2) if not icen.empty else None,
    }


def plan_brigadas(n_brigadas: int = 10, escenario: str = "central") -> dict:
    """Dónde mandar N brigadas para evitar la mayor cantidad de casos."""
    criterio = "q90" if _norm(escenario) in ("pesimista", "q90", "conservador") else "q50"
    res = asignar_brigadas(_pron(), int(n_brigadas), criterio=criterio)
    return {
        "n_brigadas": int(n_brigadas), "escenario": "pesimista" if criterio == "q90" else "central",
        "casos_evitados_total_estimado": round(float(res["casos_evitados"].sum())),
        "supuesto": "cada brigada evita ~15% de los casos restantes del distrito (calibrar con DIRESA)",
        "asignacion": res.to_dict(orient="records"),
    }


def _cobertura_calibrada() -> dict:
    """Cobertura real de los rangos calibrados en semanas con 10+ casos (reports/calibracion.json)."""
    f = METRICAS.parent / "calibracion.json"
    if not f.exists():
        return {}
    t = json.loads(f.read_text(encoding="utf-8"))["evaluacion"]["semanas_con_10+_casos"]
    return {"cobertura_real_rango_80pct_en_semanas_con_10_o_mas_casos":
            round(100 * t["Vigía Dengue calibrado (p10-p90)"]["cobertura"]),
            "cobertura_real_rango_50pct_en_semanas_con_10_o_mas_casos":
            round(100 * t["Vigía Dengue calibrado 50% (p25-p75)"]["cobertura"]),
            "nota_cobertura": "la cobertura de 'todas las semanas' está inflada por semanas con 0 casos"}


def desempeno_modelo() -> dict:
    """Qué tan bueno fue el modelo en el backtest (fuera de muestra)."""
    m = json.loads(METRICAS.read_text(encoding="utf-8"))
    return {
        "mejora_vs_benchmark_persistencia_pct": round(100 * m["skill_vs_persistencia"]),
        "mejora_vs_benchmark_estacional_pct": round(100 * m["skill_vs_estacional"]),
        "cobertura_intervalo_80pct": round(100 * m["cobertura_intervalo_80"]),
        **_cobertura_calibrada(),
        "auc_deteccion_brotes": round(m.get("auc_brote", float("nan")), 2),
        "falsas_alarmas_por_cada_100_alertas": round(m.get("falsas_alarmas_por_cada_100_alertas", 0)),
        "anticipacion_en_el_mayor_brote": m["anticipacion"],
    }


def recursos_hospitalarios(alcance: str = "region", camas_disponibles: float | None = None,
                           uci_disponibles: float | None = None) -> dict:
    """Monte Carlo: camas y camas UCI necesarias en la semana pico (próximas 4 semanas)."""
    from .montecarlo import resumen, simular
    pron = _pron()
    a = _norm(alcance)
    if a not in ("region", "region total", "todo", "departamento", ""):
        sel = pron[(pron["provincia"].map(_norm) == a) | (pron["distrito"].map(_norm) == a)]
        if sel.empty:
            return {"error": f"No encontré '{alcance}' como provincia o distrito."}
        pron = sel
    out = resumen(simular(pron), camas_disponibles, uci_disponibles)
    out["alcance"] = alcance
    out["nota"] = ("Mediana = escenario central; p90 = solo 10% de escenarios necesitan más. "
                   "Días de estancia y factor pico son supuestos.")
    return out


# Catálogo que se le muestra a Gemma (nombre -> función y descripción)
HERRAMIENTAS = {
    "ranking_riesgo": (ranking_riesgo, "Lista de distritos con mayor probabilidad de brote. "
                       "Argumentos: top (int, opcional)."),
    "detalle_distrito": (detalle_distrito, "Pronóstico, casos recientes y clima de UN distrito. "
                         "Argumentos: distrito (str)."),
    "plan_brigadas": (plan_brigadas, "Reparto óptimo de brigadas entre distritos. "
                      "Argumentos: n_brigadas (int), escenario ('central' o 'pesimista')."),
    "recursos_hospitalarios": (recursos_hospitalarios, "Simulación Monte Carlo de camas y camas "
                               "UCI necesarias. Argumentos: alcance ('region', una provincia o un "
                               "distrito), camas_disponibles (opcional), uci_disponibles (opcional)."),
    "desempeno_modelo": (desempeno_modelo, "Precisión del modelo en el backtest histórico. "
                         "Sin argumentos."),
}


def ejecutar(nombre: str, argumentos: dict | None = None) -> dict:
    if nombre not in HERRAMIENTAS:
        return {"error": f"Herramienta desconocida: {nombre}"}
    try:
        return HERRAMIENTAS[nombre][0](**(argumentos or {}))
    except TypeError as e:
        return {"error": f"Argumentos inválidos para {nombre}: {e}"}

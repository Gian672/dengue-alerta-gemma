"""Ablación: ¿cuánto aporta el clima y El Niño al pronóstico?

Compara el backtest SIN clima (reports/metricas_sin_clima.json) contra el
backtest CON clima (reports/metricas.json).

    python -m src.ablacion --regenerar  # entrena sin clima y compara
    python -m src.ablacion              # compara los informes existentes
"""
import argparse
import json

from .config import METRICAS, REPORTS

SIN = REPORTS / "metricas_sin_clima.json"
SALIDA = REPORTS / "ablacion.json"
CLAVES = {
    "mae_modelo_q50": ("Error medio (MAE, casos por distrito)", "menor"),
    "skill_vs_persistencia": ("Mejora vs. persistencia", "mayor"),
    "cobertura_intervalo_80": ("Cobertura intervalo 80%", "cerca de 0.80"),
    "auc_brote": ("AUC detección de brotes", "mayor"),
    "recall_alerta": ("Brotes detectados (recall)", "mayor"),
    "precision_alerta": ("Precisión de las alertas", "mayor"),
}


def comparar() -> dict:
    sin, con = json.loads(SIN.read_text(encoding="utf-8")), json.loads(METRICAS.read_text(encoding="utf-8"))
    filas = {}
    for k, (nombre, mejor) in CLAVES.items():
        if k in sin and k in con:
            filas[nombre] = {"sin_clima": round(sin[k], 3), "con_clima": round(con[k], 3),
                             "mejor_si": mejor}
    a_sin, a_con = sin["anticipacion"], con["anticipacion"]
    filas["Distritos alertados a tiempo (año de mayor brote)"] = {
        "sin_clima": f"{a_sin['alertados_a_tiempo']} de {a_sin['distritos_con_brote']}",
        "con_clima": f"{a_con['alertados_a_tiempo']} de {a_con['distritos_con_brote']}",
        "mejor_si": "mayor"}
    out = {"comparacion": filas,
           "reduccion_error_pct": round(100 * (1 - con["mae_modelo_q50"] / sin["mae_modelo_q50"]), 1)}
    SALIDA.write_text(json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
    return out


def regenerar():
    """Repite la evaluación sin meteorología local ni índices de El Niño."""
    import pandas as pd
    from . import features, modelo
    from .config import PANEL

    clima = {"lluvia4", "lluvia8", "lluvia_anomalia", "temp4", "hum4",
             "icen", "icen_lag2m", "oni", "e_index", "e_index_lag2m", "c_index"}
    variables = [v for v in features.FEATURES if v not in clima]
    df = features.construir(pd.read_csv(PANEL, dtype={"ubigeo": str}))
    pred = modelo.backtest(df, variables=variables, guardar=False)
    modelo.metricas(pred, salida=SIN, casos=df)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--regenerar", action="store_true", help="reentrenar sin clima")
    if parser.parse_args().regenerar:
        regenerar()
    print(json.dumps(comparar(), indent=2, ensure_ascii=False))

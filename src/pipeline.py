"""Corre todo el flujo de punta a punta.

    python -m src.pipeline --sintetico          # prueba con datos inventados
    python -m src.pipeline --departamento PIURA # con datos reales en data/raw/
"""
import argparse
import json

import pandas as pd

from . import actualizar, calibracion, datos_sinteticos, features, modelo, procesar
from .config import PANEL, PRON_ACTUAL


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sintetico", action="store_true", help="usar datos inventados")
    ap.add_argument("--departamento", default=None)
    ap.add_argument("--usar-panel", action="store_true",
                    help="no reconstruir: usar data/processed/panel.csv existente")
    a = ap.parse_args()

    print("1) Datos")
    if a.sintetico:
        actualizar.limpiar_operativo()
    if a.usar_panel:
        panel = pd.read_csv(PANEL, dtype={"ubigeo": str}, parse_dates=["fecha"])
    elif a.sintetico:
        panel = datos_sinteticos.generar()
    else:
        panel = procesar.construir_panel(a.departamento)

    print("2) Features")
    df = features.construir(panel)

    print("3) Backtest walk-forward")
    pred = modelo.backtest(df)
    m = modelo.metricas(pred, casos=df)
    modelo.grafico_backtest(pred)

    print("4) Pronóstico actual")
    modelo.pronostico_actual(df)

    print("5) Calibración conformal de los intervalos (80% y 50%)")
    calibracion.main()

    if not a.sintetico:
        print("6) Pronóstico operativo con los casos más recientes (CDC 2026)")
        actualizar.main()   # si no hay CSV 2026, deja el pronóstico del paso 4
    pron = pd.read_csv(PRON_ACTUAL)

    print("\n=== RESULTADOS ===")
    resumen = {k: (round(v, 3) if isinstance(v, float) else v)
               for k, v in m.items() if k != "por_anio"}
    print(json.dumps(resumen, indent=2, ensure_ascii=False))
    print("\nTop 5 distritos por riesgo:")
    print(pron[["distrito", "prob_brote", "q10", "q25", "q50", "q75", "q90"]].head().round(2).to_string(index=False))


if __name__ == "__main__":
    main()

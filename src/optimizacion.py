"""Asignación óptima de brigadas con recursos limitados.

Problema: hay N brigadas y muchos distritos. ¿Dónde las mando para evitar
la mayor cantidad de casos?

Modelo (supuesto a calibrar con la DIRESA):
    casos_evitados(d, n) = E_d · (1 − (1 − e)^n)
donde E_d son los casos esperados en el distrito d y e la eficacia de una
brigada. Cada brigada extra en el mismo distrito rinde menos que la anterior
(rendimientos decrecientes), igual que diversificar un portafolio.

Con rendimientos decrecientes y separables, el algoritmo "greedy" (asignar
cada brigada donde su beneficio marginal es mayor) da la solución óptima.
"""
import heapq

import pandas as pd

from .config import EFICACIA_BRIGADA


def asignar_brigadas(pron: pd.DataFrame, n_brigadas: int,
                     eficacia: float = EFICACIA_BRIGADA,
                     criterio: str = "q50") -> pd.DataFrame:
    """criterio: 'q50' (escenario central) o 'q90' (escenario pesimista,
    análogo a gestionar el riesgo de cola en finanzas)."""
    # Hay distritos con el mismo nombre en provincias distintas (p. ej. SALITRAL en
    # Morropón y en Sullana): en ese caso se agrega la provincia al nombre.
    etiqueta = pron["distrito"].astype(str)
    if "provincia" in pron:
        dup = etiqueta.duplicated(keep=False)
        etiqueta = etiqueta.where(~dup, etiqueta + " (" + pron["provincia"].astype(str) + ")")
    esperados = pron.assign(etiqueta=etiqueta).set_index("etiqueta")[criterio].clip(lower=0)
    asign = {d: 0 for d in esperados.index}
    # beneficio marginal de la (n+1)-ésima brigada en d: E·(1−e)^n·e
    heap = [(-E * eficacia, d) for d, E in esperados.items()]
    heapq.heapify(heap)
    for _ in range(n_brigadas):
        gan, d = heapq.heappop(heap)
        asign[d] += 1
        n = asign[d]
        heapq.heappush(heap, (-esperados[d] * (1 - eficacia) ** n * eficacia, d))

    res = pd.DataFrame({"distrito": list(asign), "brigadas": list(asign.values())})
    res["casos_esperados"] = res["distrito"].map(esperados)
    res["casos_evitados"] = res["casos_esperados"] * (1 - (1 - eficacia) ** res["brigadas"])
    res = res[res["brigadas"] > 0].sort_values("casos_evitados", ascending=False)
    return res.round(1).reset_index(drop=True)

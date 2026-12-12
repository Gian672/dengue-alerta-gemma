"""Ejecutar con python -m tests.test_verificador."""
import json
from pathlib import Path

from src.boletin import a_markdown, verificar_cifras


CORRECTOS = [
    ("12 casos", {"casos": 12}),
    ("2 camas UCI", {"camas_uci": 2}),
    ("con 80% de confianza, entre 0 y 101 casos", {"rango_80pct": [0, 101]}),
    ("rango 80%, intervalo del 80%, rango del 50%", {}),
    ("Rango de casos (80% confianza)", {}),
    ("(80% de confianza)", {}),
    ("80 % de confianza", {}),
    ("rango del 80%", {}),
    ("intervalo de 80%", {}),
    ("50% confianza y 90% confianza", {}),
    ("p90", {}),
    ("p10 p25 p50 p75 p90 p95 q10 q25 q50 q75 q90", {}),
    ("1. Eliminar criaderos", {}),
    ("20) Revisar", {}),
    ("Acciones urgentes: 1. Eliminar criaderos 2. Fumigar 3. Preparar unidades", {}),
    ("Acciones: 19) Revisar 20) Informar", {}),
    ("próximas 4 semanas", {}),
    ("402.6 mm en 8 semanas", {"lluvia_ultimas_8_semanas_mm": 402.6}),
    ("8 semanas", {"8_semanas": 402.6}),
    ("8 semanas", {"datos": [{"ultimas_8": 402.6}]}),
    ("8,714 casos", {"casos": 8714}),
    ("35% de probabilidad", {"prob": 0.35}),
    ("35% de probabilidad", {"prob": 35}),
    ("CURA MORI (100% de probabilidad) ... casos", {"prob": 1}),
    ("100% de probabilidad de casos", {"prob": 100}),
    ("Camas de hospital: Escenario central 327; Escenario pesimista (p90) 1,002; Camas UCI: 16",
     {"camas": [327, 1002], "camas_uci": 16}),
    ("SULLANA: 1).\nCasos esperados", {"brigadas": 1}),
    ("12. Camas UCI: 2", {"casos": 12, "camas_uci": 2}),
    ("12\nCamas UCI: 2", {"casos": 12, "camas_uci": 2}),
    ("12 y 2 camas UCI", {"casos": 12, "camas_uci": 2}),
    ("102 casos", {"casos": 100}),
]
AUSENTES = [
    ("12 semanas", {"lluvia_ultimas_8_semanas_mm": 402.6}),
    ("12 semanas", {"casos": 12}),
    ("Se necesitan 100 camas UCI", {"camas_uci": 1}),
    ("80% de probabilidad de brote", {"probabilidad": 5}),
    ("50% de probabilidad", {}), ("90% de probabilidad", {}),
    ("3 fallecidos", {}), ("4 hospitales", {}), ("p999", {}), ("q95", {}),
    ("999. Hay riesgo", {}), ("21) Revisar", {}), ("1.Sin espacio", {}),
    ("Se esperan 7. Hay riesgo", {}),
    ("Se esperan 7. Hay riesgo\n8. Revisar", {}),
    ("70% confianza", {}),
    ("Acciones: 2. Revisar", {}), ("103 casos", {"casos": 100}),
]
MAL_ETIQUETADOS = [
    ("Hay 12 camas UCI", {"casos": 12}),
    ("UCI: 12", {"casos": 12}),
    ("Camas UCI: 12", {"casos": 12}),
    ("12 camas", {"camas_uci": 12}),
    ("12 casos", {"brigadas": 12}),
    ("12 brigadas", {"plan_brigadas": {"casos_evitados": 12}}),
    ("12 distritos", {"casos": 12}),
    ("80% de probabilidad", {"casos": 80, "prob": 5}),
    ("35%", {"rango_80pct": [35, 100]}),
    ("35 casos", {"prob": 0.35}),
]


def comprobar(texto, datos, motivo):
    v = verificar_cifras(texto, datos)
    assert v["ok"] == (motivo == "ok") and v[motivo], v


def sello():
    v = verificar_cifras("12 camas UCI; 999 casos", {"casos": 12})
    b = dict(replay=None, generado="", semana_base="", distritos=[],
             regional=dict(texto="", verificacion=v))
    md = a_markdown(b)
    assert "no encontradas en los datos: 999" in md and "etiqueta incorrecta: 12 uci" in md
    b["regional"]["verificacion"] = verificar_cifras(" ", {})
    md = a_markdown(b)
    assert "texto vacío" in md and "no encontradas" not in md


def regresion(seccion):
    datos = seccion["datos"]
    nombre = seccion.get("distrito", "regional")
    if nombre == "regional":
        extras = (len(datos["distritos_con_mayor_riesgo"]),
                  datos["plan_brigadas"]["brigadas_disponibles"])
        v = verificar_cifras(seccion["texto"], datos, permitidos_extra=extras)
    else:
        texto = seccion["alerta_tecnica"] + "\n" + seccion["mensaje_comunidad"]
        v = verificar_cifras(texto, datos)
    print("  ", v)
    assert not v["cifras_no_encontradas"]
    assert not v["cifras_con_etiqueta_incorrecta"] and not v["texto_vacio"]
    assert v["ok"]


def main():
    fallas = 0

    def probar(nombre, funcion, *args):
        nonlocal fallas
        try:
            funcion(*args)
            print("OK", nombre)
        except Exception as error:
            fallas += 1
            print("FALLA", nombre, repr(error))

    for casos, motivo in [(CORRECTOS, "ok"), (AUSENTES, "cifras_no_encontradas"),
                          (MAL_ETIQUETADOS, "cifras_con_etiqueta_incorrecta")]:
        for texto, datos in casos:
            probar(f"{texto!r} {datos}", comprobar, texto, datos, motivo)
    probar("texto vacío", comprobar, "  ", {}, "texto_vacio")
    probar("sello Markdown", sello)
    carpeta = Path(__file__).resolve().parents[1] / "reports" / "boletines"
    for fecha in ("2026-12-06", "2023-03-05"):
        archivo = carpeta / f"boletin_{fecha}.json"
        if not archivo.exists():   # los boletines se generan localmente con src.boletin
            print("SALTA", archivo.name, "(no existe)")
            continue
        b = json.loads(archivo.read_text(encoding="utf8"))
        for seccion in [b["regional"], *b["distritos"]]:
            probar(fecha + " " + seccion.get("distrito", "regional"), regresion, seccion)
    return int(bool(fallas))


if __name__ == "__main__":
    raise SystemExit(main())

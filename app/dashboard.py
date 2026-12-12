"""Dashboard: mapa de riesgo, plan de brigadas, backtest y chat con Gemma.

    streamlit run app/dashboard.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.config import (GEMMA_MODEL, METRICAS, PRED_BACKTEST, PRON_ACTUAL,  # noqa: E402
                        UMBRAL_ALERTA)
from src.optimizacion import asignar_brigadas  # noqa: E402

st.set_page_config(page_title="Vigía Dengue", page_icon=":material/pest_control:", layout="wide")

# Colores semánticos del riesgo: los mismos en el mapa, la leyenda y los gráficos
COLOR_ALERTA = "#C0392B"      # rojo: distrito en alerta
COLOR_VIGILANCIA = "#D98A1A"  # ámbar: vigilancia
COLOR_BAJO = "#0F766E"        # verde azulado del tema: riesgo bajo
COLOR_TEXTO = "#1B2B2E"

st.markdown("""
<style>
  /* Cifras alineadas en métricas y tablas */
  [data-testid="stMetricValue"], [data-testid="stDataFrame"], [data-testid="stTable"] {
    font-variant-numeric: tabular-nums;
  }
  [data-testid="stMetricValue"] { font-weight: 600; letter-spacing: -0.01em; }
  /* Los botones de preguntas de ejemplo muestran la pregunta completa */
  .stButton button p { white-space: normal; text-align: left; line-height: 1.3; }
  ::selection { background: #0F766E33; }
  /* Leyenda del mapa con los colores reales de los puntos */
  .leyenda { display: flex; flex-wrap: wrap; gap: 0.25rem 1rem; font-size: 0.875rem;
             color: #4A5C5F; margin: 0.25rem 0 0.75rem; }
  .leyenda span { display: inline-flex; align-items: center; gap: 0.4rem; }
  .leyenda i { width: 0.7rem; height: 0.7rem; border-radius: 50%; display: inline-block; }
</style>
""", unsafe_allow_html=True)


def _version_datos():
    """Fecha de modificación de los archivos: si el modelo se reentrena, la caché se renueva."""
    rutas = [PRON_ACTUAL, PRED_BACKTEST, METRICAS, Path(METRICAS).parent / "calibracion.json",
             Path(METRICAS).parent / "validacion_2026.json"]
    return tuple(Path(r).stat().st_mtime if Path(r).exists() else 0 for r in rutas)


@st.cache_data
def cargar(version=None):
    pron = pd.read_csv(PRON_ACTUAL, dtype={"ubigeo": str}, parse_dates=["fecha"])
    back = pd.read_csv(PRED_BACKTEST, dtype={"ubigeo": str}, parse_dates=["fecha"])
    met = json.loads(Path(METRICAS).read_text(encoding="utf-8"))
    f_cal = Path(METRICAS).parent / "calibracion.json"
    cal = json.loads(f_cal.read_text(encoding="utf-8")) if f_cal.exists() else None
    return pron, back, met, cal


if not Path(PRON_ACTUAL).exists():
    st.error("Primero corre el pipeline: `python -m src.pipeline --sintetico` "
             "(o con datos reales).")
    st.stop()

pron, back, met, cal = cargar(_version_datos())
FECHA_ACTUAL = pd.Timestamp(pron["fecha"].max()).strftime("%d/%m/%Y")
TIENE_50 = "q25" in pron.columns

# --- Modo replay: ver lo que el sistema habría dicho en una semana pasada
from src import herramientas  # noqa: E402

DEMO = "2023-03-05"  # semana del brote récord de 2023: la mejor para mostrar el sistema
with st.sidebar:
    st.header("¿Qué semana quieres ver?")
    fechas = sorted(back["fecha"].unique(), reverse=True)
    pasadas = [pd.Timestamp(f).strftime("%Y-%m-%d") for f in fechas]
    modo = st.radio("Modo", ["demo", "actual", "otra"],
                    format_func={"demo": ":material/coronavirus: Demo: brote de marzo 2023",
                                 "actual": f":material/calendar_month: Pronóstico actual ({FECHA_ACTUAL})",
                                 "otra": ":material/history: Otra semana pasada"}.get,
                    help="Demo y semanas pasadas: el pronóstico se hizo SIN conocer el futuro "
                         "(backtest) y se compara con lo que realmente pasó.")
    if modo == "demo":
        eleccion = DEMO if DEMO in pasadas else pasadas[0]
    elif modo == "actual":
        eleccion = "Actual"
    else:
        eleccion = st.selectbox("Semana", pasadas,
                                index=pasadas.index(DEMO) if DEMO in pasadas else 0)
    st.divider()
    st.markdown("**Cómo usarlo**\n\n1. Mira el **mapa**: rojo = distrito en alerta.\n"
                "2. **Pregúntale a Gemma** (botones de ejemplo o tu propia pregunta).\n"
                "3. Descarga el **boletín semanal** que redacta Gemma.")
if eleccion == "Actual":
    herramientas.FECHA_REPLAY = None
else:
    herramientas.FECHA_REPLAY = eleccion
    pron = back[back["fecha"] == pd.Timestamp(eleccion)].copy()
    st.sidebar.info("Modo replay: comparando el pronóstico con lo que realmente pasó.",
                    icon=":material/history:")

st.title(":material/pest_control: Vigía Dengue")
st.caption(f"Alerta temprana de dengue por distrito · Pronóstico para las 4 semanas "
           f"siguientes a {pron['fecha'].max():%d/%m/%Y} · Coordinado por un agente Gemma local "
           f"({GEMMA_MODEL}): los modelos cuantitativos son las herramientas que usa para no inventar cifras")

# --- Modo replay: pronóstico (hecho sin conocer el futuro) vs. realidad
if "y" in pron.columns:
    fecha_r = pd.Timestamp(eleccion)
    anio_r = fecha_r.year
    st.subheader(f":material/history: Replay: lo que el modelo dijo el {fecha_r:%d/%m/%Y} vs. lo que pasó")
    st.caption(f"Este pronóstico se hizo con un modelo entrenado SOLO con datos anteriores a "
               f"{anio_r} (backtest walk-forward con purga): el modelo no conocía lo que vino después.")
    real = pron["y"].sum()
    alertados = pron["prob_brote"] >= UMBRAL_ALERTA
    con_brote = pron["brote_real"] == 1
    r1, r2, r3, r4 = st.columns(4)
    r1.metric("Casos pronosticados (mediana)", f"{pron['q50'].sum():,.0f}",
              help="Suma de las medianas distritales, próximas 4 semanas")
    r2.metric("Suma de p90 distritales", f"{pron['q90'].sum():,.0f}",
              help="Cada distrito aporta su p90 calibrado. La suma puede diferir del p90 regional.")
    r3.metric("Casos reales (4 semanas)", f"{real:,.0f}")
    r4.metric("Brotes reales que fueron alertados",
              f"{int((alertados & con_brote).sum())} de {int(con_brote.sum())}",
              help=f"Distritos con brote real y probabilidad pronosticada ≥ {UMBRAL_ALERTA:.0%}")
    q_cols = ["q10", "q25", "q50", "q75", "q90"] if TIENE_50 else ["q10", "q50", "q90"]
    q_nom = ["p10", "p25", "Mediana", "p75", "p90"] if TIENE_50 else ["p10", "Mediana", "p90"]
    comp = pron.sort_values("y", ascending=False).head(10)[
        ["distrito", "provincia", "prob_brote"] + q_cols + ["y"]].copy()
    comp["¿Dentro del rango 80%?"] = np.where((comp["y"] >= comp["q10"]) & (comp["y"] <= comp["q90"]),
                                             "Sí", "No")
    nombres_comp = ["Distrito", "Provincia", "Prob. brote"] + q_nom + ["Casos reales", "¿Dentro del rango 80%?"]
    if TIENE_50:
        comp["¿Dentro del rango 50%?"] = np.where((comp["y"] >= comp["q25"]) & (comp["y"] <= comp["q75"]),
                                                 "Sí", "No")
        nombres_comp.append("¿Dentro del rango 50%?")
    comp.columns = nombres_comp
    with st.expander("Los 10 distritos con más casos reales: pronóstico vs. realidad", expanded=False,
                     icon=":material/table_chart:"):
        st.dataframe(comp.round({c: 0 for c in q_nom + ["Casos reales"]}), hide_index=True, width="stretch",
                     column_config={"Prob. brote": st.column_config.ProgressColumn(
                         format="percent", min_value=0, max_value=1)})
    st.divider()

# --- Indicadores del modelo (backtest fuera de muestra)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Distritos en alerta", int((pron["prob_brote"] >= UMBRAL_ALERTA).sum()),
          help=f"Probabilidad de brote ≥ {UMBRAL_ALERTA:.0%}")
c2.metric("Mejora vs. benchmark", f"{met['skill_vs_persistencia']:.0%}",
          help="Reducción del error frente a 'seguirá igual que las últimas semanas'")
if cal:
    _t = cal["evaluacion"]["semanas_con_10+_casos"]
    c3.metric("Cobertura real del rango 80%", f"{_t['Vigía Dengue calibrado (p10-p90)']['cobertura']:.0%}",
              help="En semanas con 10 o más casos (las que importan), después de la calibración "
                   f"conformal; antes era {_t['Vigía Dengue original (p10-p90)']['cobertura']:.0%}. "
                   "Contando todas las semanas sale más alto, pero inflado por semanas con 0 casos.")
else:
    c3.metric("Cobertura intervalo 80%", f"{met['cobertura_intervalo_80']:.0%}",
              help="Idealmente cerca de 80%: el intervalo está bien calibrado")
ant = met["anticipacion"]
# La tarjeta usa la validación con datos reales de 2026 (la misma cifra que el README);
# si no existe, cae al peor año del backtest
_f26 = Path(METRICAS).parent / "validacion_2026.json"
ant_tarjeta = (json.loads(_f26.read_text(encoding="utf-8")).get("anticipacion") if _f26.exists() else None) or ant
c4.metric(f"Anticipación en {ant_tarjeta['anio']}",
          f"{ant_tarjeta['semanas_anticipacion_mediana'] or '–'} sem.",
          help=f"Mediana entre los {ant_tarjeta['alertados_a_tiempo']} de "
               f"{ant_tarjeta['distritos_con_brote']} distritos con brote alertados a tiempo. "
               "Se cuenta la primera alerta cuyas 4 semanas pronosticadas incluyen "
               "la primera semana con casos del primer brote.")

if eleccion == "Actual" and int((pron["prob_brote"] >= UMBRAL_ALERTA).sum()) == 0:
    st.info(f"El pronóstico parte de la semana del {FECHA_ACTUAL} y hoy no hay "
            "distritos en alerta, por eso el mapa sale en verde. Para ver el sistema en un brote real, elige "
            "**Demo: brote de marzo 2023** en la barra lateral.", icon=":material/info:")

EJEMPLOS = ["¿Qué distritos debo priorizar esta semana?", "Tengo 12 brigadas, ¿dónde las mando?",
            "¿Alcanzan las camas de hospital en la región?", "¿Qué tan confiable es el pronóstico?"]

col_mapa, col_chat = st.columns([1, 1])
with col_mapa:
    st.subheader(":material/map: Mapa de riesgo")
    mapa = pron.dropna(subset=["lat", "lon"]).copy()
    mapa["color"] = mapa["prob_brote"].map(
        lambda p: COLOR_ALERTA if p >= UMBRAL_ALERTA else (COLOR_VIGILANCIA if p >= UMBRAL_ALERTA / 2
                                                           else COLOR_BAJO))
    mapa["tam"] = 1500 + 9000 * mapa["prob_brote"]
    st.map(mapa, latitude="lat", longitude="lon", color="color", size="tam", zoom=7, height=430)
    st.markdown(
        f'<div class="leyenda">'
        f'<span><i style="background:{COLOR_ALERTA}"></i>En alerta (≥{UMBRAL_ALERTA:.0%})</span>'
        f'<span><i style="background:{COLOR_VIGILANCIA}"></i>Vigilancia '
        f'({UMBRAL_ALERTA / 2:.0%}–{UMBRAL_ALERTA:.0%})</span>'
        f'<span><i style="background:{COLOR_BAJO}"></i>Riesgo bajo</span>'
        f'<span>Punto más grande = mayor probabilidad de brote</span></div>',
        unsafe_allow_html=True)
    top_alerta = pron.sort_values("prob_brote", ascending=False).head(5)
    st.markdown("**Mayor riesgo:** " + " · ".join(
        f"{r.distrito} ({r.prob_brote:.0%})" for r in top_alerta.itertuples()))

with col_chat:
    st.subheader(":material/forum: Pregúntale a Gemma")
    if "chat" not in st.session_state:
        st.session_state.chat = []
    caja = st.container(height=430)
    with caja:
        if not st.session_state.chat:
            st.caption("Gemma (local, sin internet) decide qué herramienta del modelo usar y responde "
                       "solo con sus cifras. Elige una pregunta de ejemplo o escribe la tuya; "
                       "tarda unos 30 segundos.")
        for m in st.session_state.chat:
            st.chat_message(m["role"]).write(m["content"])
    b1, b2 = st.columns(2)
    elegida = None
    for i, q in enumerate(EJEMPLOS):
        if (b1 if i % 2 == 0 else b2).button(q, key=f"ejemplo_{i}", width="stretch"):
            elegida = q
    escrita = st.chat_input("Escribe tu pregunta a Gemma")
    pregunta = escrita or elegida
    if pregunta:
        with caja:
            st.chat_message("user").write(pregunta)
            with st.chat_message("assistant"):
                with st.spinner("Gemma está consultando el modelo... (unos 30 segundos)"):
                    try:
                        from src.agente import responder
                        out = responder(pregunta, historial=st.session_state.chat)
                        st.write(out["respuesta"])
                        with st.expander("Herramientas que usó Gemma"):
                            st.json(out["herramientas_usadas"])
                        texto = out["respuesta"]
                    except RuntimeError as e:
                        st.error(str(e))
                        texto = None
        st.session_state.chat.append({"role": "user", "content": pregunta})
        if texto:
            st.session_state.chat.append({"role": "assistant", "content": texto})
    if st.session_state.chat and st.button("Borrar conversación", icon=":material/delete:"):
        st.session_state.chat = []
        st.rerun()

st.divider()
tab6, tab7, tab1, tab2, tab5, tab3 = st.tabs([":material/description: Boletín semanal (Gemma)",
                                              ":material/new_releases: 2026 real",
                                              ":material/table_rows: Tabla de distritos",
                                              ":material/groups: Plan de brigadas",
                                              ":material/bed: Recursos (Monte Carlo)",
                                              ":material/show_chart: Backtest"])

with tab1:
    if TIENE_50:
        cols = ["distrito", "provincia", "prob_brote", "q10", "q25", "q50", "q75", "q90"]
        nombres = ["Distrito", "Provincia", "Prob. brote", "p10", "p25", "Casos (mediana)", "p75", "p90"]
    else:
        cols = ["distrito", "provincia", "prob_brote", "q10", "q50", "q90"]
        nombres = ["Distrito", "Provincia", "Prob. brote", "Casos (p10)",
                   "Casos (mediana)", "Casos (p90)"]
    if "y" in pron.columns:  # replay: mostrar lo que realmente ocurrió
        cols, nombres = cols + ["y"], nombres + ["Casos reales"]
    tabla = pron.sort_values("prob_brote", ascending=False)[cols].copy()
    tabla.columns = nombres
    st.dataframe(tabla.round({c: 1 for c in nombres[3:]}), hide_index=True, width="stretch", height=420,
                 column_config={"Prob. brote": st.column_config.ProgressColumn(
                     format="percent", min_value=0, max_value=1)})
    if TIENE_50:
        st.caption("Casos de las próximas 4 semanas. Lo más probable: entre p25 y p75 (rango 50%). "
                   "El rango p10–p90 tiene una cobertura objetivo del 80%. La cobertura observada se muestra en el backtest.")

with tab2:
    n = st.slider("Brigadas disponibles esta semana", 1, 60, 15)
    esc = st.radio("Escenario", ["Central (mediana)", "Pesimista (p90)"], horizontal=True)
    plan = asignar_brigadas(pron, n, criterio="q90" if "Pesimista" in esc else "q50")
    st.metric("Casos evitados (estimado)", f"{plan['casos_evitados'].sum():,.0f}")
    st.bar_chart(plan.set_index("distrito")["brigadas"])
    st.dataframe(plan, hide_index=True, width="stretch")
    st.caption("Supuesto: cada brigada evita ~15% de los casos restantes del distrito "
               "(rendimientos decrecientes). Calibrar con la DIRESA.")

with tab5:
    from src.montecarlo import resumen, simular
    opciones = ["Toda la región"] + sorted(pron["provincia"].dropna().unique().tolist())
    c1, c2, c3 = st.columns(3)
    alcance = c1.selectbox("Alcance", opciones)
    cap = c2.number_input("Camas disponibles para dengue", 0, 5000, 50)
    cap_uci = c3.number_input("Camas UCI disponibles", 0, 500, 5)
    sel = pron if alcance == "Toda la región" else pron[pron["provincia"] == alcance]
    sim = simular(sel)
    r = resumen(sim, cap, cap_uci)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Camas (mediana)", f"{r['camas']['mediana']:.0f}")
    m2.metric("Camas (p90)", f"{r['camas']['p90']:.0f}", help="Solo 10% de los escenarios necesitan más")
    m3.metric("Prob. superar camas", f"{r['prob_superar_camas_pct']}%")
    m4.metric("Prob. superar UCI", f"{r['prob_superar_uci_pct']}%")
    import altair as alt
    conteo, bordes = np.histogram(sim["camas"], bins=30)
    hist = pd.DataFrame({"desde": bordes[:-1], "hasta": bordes[1:], "escenarios": conteo,
                         "supera": np.where(bordes[:-1] >= cap, "Sí", "No")})
    graf = alt.Chart(hist).mark_bar().encode(
        x=alt.X("desde:Q", bin="binned", title="Camas ocupadas en la semana pico"),
        x2="hasta:Q",
        y=alt.Y("escenarios:Q", title="Escenarios simulados", scale=alt.Scale(domainMin=0)),
        color=alt.Color("supera:N", legend=alt.Legend(title="Supera la capacidad"),
                        scale=alt.Scale(domain=["No", "Sí"], range=[COLOR_BAJO, COLOR_ALERTA])),
        tooltip=["desde:Q", "hasta:Q", "escenarios:Q"]).properties(height=320)
    regla = alt.Chart(pd.DataFrame({"x": [cap]})).mark_rule(strokeDash=[6, 4], color=COLOR_TEXTO).encode(x="x:Q")
    st.altair_chart(graf + regla, width="stretch")
    st.caption(f"{r['supuestos']['escenarios']:,} escenarios simulados. Tasas de severidad: "
               f"{r['supuestos']['tasas_severidad']}. Supuestos ajustables: estancia "
               f"{r['supuestos']['dias_hospital']} días (hospital), {r['supuestos']['dias_uci']} (UCI), "
               f"factor pico {r['supuestos']['factor_pico']}.")

with tab3:
    anio = st.selectbox("Año de prueba", sorted(back["anio"].unique(), reverse=True),
                        index=sorted(back["anio"].unique(), reverse=True).index(ant["anio"]))
    b = back[back["anio"] == anio].groupby("fecha")[["y", "q50", "bench_persistencia"]].sum()
    b.columns = ["Real", "Modelo (mediana)", "Benchmark persistencia"]
    st.line_chart(b)
    st.caption("Cada punto es un pronóstico hecho SIN conocer el futuro "
               "(entrenado solo con datos previos al año evaluado).")
    from src.config import REPORTS
    if (REPORTS / "benchmark_sarima.json").exists():
        bs = json.loads((REPORTS / "benchmark_sarima.json").read_text(encoding="utf-8"))
        st.subheader("Benchmark econométrico (nivel provincia)")
        st.dataframe(pd.DataFrame({"MAE (casos, 4 semanas)": bs["mae"]}).round(1))
        st.caption(" · ".join(f"Mejora vs {k.replace('mejora_vs_', '').upper()}: {v:.1%}"
                              for k, v in bs.items() if k.startswith("mejora_vs_")))
    if (REPORTS / "ablacion.json").exists():
        ab = json.loads((REPORTS / "ablacion.json").read_text(encoding="utf-8"))
        st.subheader("Ablación: ¿cuánto aporta el clima y El Niño?")
        st.dataframe(pd.DataFrame(ab["comparacion"]).T.astype(str), width="stretch")
    if (REPORTS / "importancia_variables.json").exists():
        iv = json.loads((REPORTS / "importancia_variables.json").read_text(encoding="utf-8"))
        st.subheader(f"¿Qué explica las alertas? (importancia de variables, {iv['anio_evaluado']})")
        st.bar_chart(pd.Series(iv["por_grupo_pct"], name="% de la caída total del AUC"), horizontal=True)
        st.caption("Se desordena cada variable cinco veces y se mide la caída media del AUC. "
                   "El gráfico agrupa las caídas positivas y muestra su porcentaje del total. "
                   "La correlación entre variables puede afectar estos pesos.")
    if cal:
        st.subheader("¿Qué tan angostos y confiables son los rangos?")
        tc = pd.DataFrame(cal["evaluacion"]["semanas_con_10+_casos"]).T
        tc = tc[["cobertura", "ancho_mediano", "ancho_relativo_mediano", "interval_score"]]
        tc.columns = ["Cobertura real", "Ancho mediano (casos)", "Ancho relativo mediano",
                      "Interval score (menor = mejor)"]
        tc["Cobertura real"] = (100 * tc["Cobertura real"]).round(0).astype(int).astype(str) + "%"
        st.dataframe(tc, width="stretch")
        st.caption("Semanas con 10 o más casos, 2008-2025, fuera de muestra. "
                   "El ancho relativo es el ancho dividido por (p50 + 1). El interval score suma el "
                   "ancho del rango y castiga cada caso que quedó fuera: un rango 'de 1 a un millón' "
                   "sale pésimo. El rango 50% se mide con su propio nivel (meta 50%).")
        from src.config import DOCS
        if (DOCS / "intervalos_vs_ingenuos.png").exists():
            st.image(str(DOCS / "intervalos_vs_ingenuos.png"), width=900)
    st.json({k: v for k, v in met.items() if k != "por_anio"}, expanded=False)

with tab6:
    from src import boletin
    st.write("Gemma **redacta el boletín semanal completo**: un resumen ejecutivo para la DIRESA y, "
             "para cada distrito en alerta, una alerta técnica para el centro de salud y un mensaje "
             "en lenguaje simple para la comunidad (WhatsApp, radio). Un verificador revisa que "
             "**cada cifra** que escribe Gemma exista en los resultados del modelo.")
    clave = eleccion if eleccion != "Actual" else pron["fecha"].max().strftime("%Y-%m-%d")
    archivo = boletin.CARPETA / f"boletin_{clave}.json"
    b1, b2 = st.columns(2)
    n_top = b1.slider("Distritos a incluir (los de mayor riesgo)", 1, 5, 3)
    n_brig = b2.number_input("Brigadas disponibles", 1, 60, 15, key="brig_boletin")
    st.caption("Gemma tarda unos 20-30 segundos por texto: un boletín de 3 distritos toma 1-2 minutos. "
               "Genéralo antes de la presentación; queda guardado en reports/boletines/.")
    if st.button("Generar boletín con Gemma", type="primary", icon=":material/edit_note:"):
        try:
            with st.status("Gemma está redactando el boletín...", expanded=True) as estado:
                bol = boletin.generar(n_top, int(n_brig),
                                      replay=None if eleccion == "Actual" else eleccion,
                                      avance=st.write)
                boletin.guardar(bol)
                estado.update(label="Boletín listo", state="complete")
        except RuntimeError as e:
            st.error(str(e))
    if archivo.exists():
        bol = json.loads(archivo.read_text(encoding="utf-8"))
        verifs = [bol["regional"]["verificacion"]] + [d["verificacion"] for d in bol["distritos"]]
        total = sum(v["cifras_revisadas"] for v in verifs)
        malas = sum(len(v["cifras_no_encontradas"]) for v in verifs)
        v1, v2, v3 = st.columns(3)
        v1.metric("Distritos en el boletín", len(bol["distritos"]))
        v2.metric("Cifras escritas por Gemma", total)
        v3.metric("Cifras verificadas contra el modelo", f"{total - malas} de {total}",
                  help="Una cifra está verificada si aparece en los datos que entregaron las "
                       "herramientas (con tolerancia de redondeo). Si Gemma inventa un número, se marca.")
        md = boletin.a_markdown(bol)
        st.download_button("Descargar boletín (.md)", md, file_name=f"boletin_dengue_{clave}.md",
                           icon=":material/download:")
        with st.container(border=True):
            st.markdown(md)
    else:
        st.info("Todavía no hay un boletín para esta semana. Pulsa **Generar boletín con Gemma**.",
                icon=":material/info:")


with tab7:
    f26 = Path(METRICAS).parent / "validacion_2026.json"
    fes = Path(METRICAS).parent / "estadistica.json"
    if f26.exists():
        v = json.loads(f26.read_text(encoding="utf-8"))
        e = json.loads(fes.read_text(encoding="utf-8")) if fes.exists() else None
        st.subheader("Prueba con datos reales de 2026 (fuera de muestra)")
        st.caption("Modelo entrenado solo hasta 2025 y comparado con los casos que el CDC publicó en 2026 "
                   f"para Piura ({v['casos_2026_piura']:,} casos, corte {v['fuente'].split('corte ')[-1]}). "
                   "Esta validación se hizo sin incorporar el clima de 2026.")
        a, b, c, d = st.columns(4)
        a.metric("Distritos con brote alertados",
                 f"{v['distritos_con_brote_alertados']} de {v['distritos_con_brote']}")
        b.metric("Distritos alertados sin brote", v["distritos_alertados_sin_brote"])
        c.metric("Precisión / recall de alertas",
                 f"{v['precision_alerta']:.0%} / {v['recall_alerta']:.0%}")
        d.metric("AUC de la probabilidad de brote", f"{v['auc_brote']:.2f}")
        img = Path(METRICAS).parent.parent / "docs" / "validacion_2026.png"
        if img.exists():
            st.image(str(img))
        h = v["pronostico_hoy"]
        st.markdown(f"**Proyección del modelo congelado en 2025 sin clima de 2026** (desde {h['desde_semana']}): **{h['casos_region_q50']:,} casos** "
                    f"en las próximas 4 semanas en la región (rango 80%: {h['casos_region_q10_q90'][0]:,}–"
                    f"{h['casos_region_q10_q90'][1]:,}); **{h['distritos_en_alerta']} distritos en alerta**.")
        if e:
            v26 = e["validacion_2026"]
            st.markdown(
                f"**Pruebas estadísticas.** En 2026 el conteo de casos del modelo ML fue peor que la "
                f"persistencia (Diebold-Mariano p = {v26['diebold_mariano_ml_vs_persistencia']['p_valor']:.2f}): "
                "el brote de fin de año fue atípico y la validación excluyó el clima de 2026. La **combinación Bates-Granger** "
                f"(pondera modelo y persistencia por su error reciente) no muestra una diferencia significativa frente a la persistencia "
                f"(p = {v26['diebold_mariano_combinacion_vs_persistencia']['p_valor']:.2f}). "
                f"La probabilidad de brote sí funciona: Brier skill score {v26['brier_skill_score']:.2f}.")
    else:
        st.info("Corre `python -m src.validacion_2026` y `python -m src.estadistica`.", icon=":material/info:")

"""Prototipo de consulta (objetivo específico 6): modo repetición.

Muestra, para Belisario y Centro, el pronóstico, el intervalo del 90 % y la probabilidad de
excedencia que YA se calcularon en la evaluación única de 2025. No emite pronósticos en vivo, no
carga modelos y solo lee archivos de `reports/auditoria/`.

Ejecutar (desde la raíz del proyecto):
    .venv\\Scripts\\python.exe -m streamlit run prototipo\\app_repeticion.py
"""
from __future__ import annotations

from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

AUDITORIA = Path(__file__).resolve().parents[1] / "reports" / "auditoria"
F_HORARIA = "predicciones_horarias_con_intervalos_prueba_2025.csv"
F_DIARIA = "probabilidades_diarias_excedencia_prueba_2025.csv"
F_COBERTURA = "cobertura_amplitud_intervalos_90_prueba_2025.csv"
F_CONTRASTE = "contraste_hipotesis_prueba_2025.csv"
F_FIABILIDAD = "curva_fiabilidad_15_prueba_2025.csv"
F_EXCEDENCIA = "metricas_excedencia_15_y_25_por_estacion_horizonte_prueba_2025.csv"

st.set_page_config(page_title="PM2.5 Quito - repetición", layout="wide")


@st.cache_data
def leer(nombre: str) -> pd.DataFrame:
    return pd.read_csv(AUDITORIA / nombre)


st.title("PM2.5 en Quito: consulta en modo repetición")
st.warning(
    "PROTOTIPO EXPERIMENTAL. Repite resultados ya guardados de la evaluación única de 2025 "
    "(modelo LightGBM operativo entrenado con 2021-2024). No es un pronóstico en vivo, no es "
    "operativo y no debe usarse para decisiones de salud pública."
)

horaria = leer(F_HORARIA)
horaria["HORA"] = pd.to_datetime(horaria["HORA"])
diaria = leer(F_DIARIA)

col1, col2, col3 = st.columns(3)
estacion = col1.selectbox("Estación", sorted(diaria["ESTACION"].unique()))
horizonte = col2.selectbox("Horizonte", sorted(diaria["HORIZONTE"].unique()))
dias = diaria[(diaria["ESTACION"] == estacion) & (diaria["HORIZONTE"] == horizonte) & diaria["VALIDO"]]
fechas = sorted(dias["FECHA_OBJETIVO"].unique())
if not fechas:
    st.error("No hay días válidos para esta combinación.")
    st.stop()
fecha = col3.selectbox("Día objetivo (2025)", fechas, index=0)

fila = dias[dias["FECHA_OBJETIVO"] == fecha].iloc[0]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Pronóstico del promedio diario (µg/m³)", f"{fila['PRED_DIA']:.1f}".replace(".", ","))
c2.metric("Probabilidad de superar 15 µg/m³", f"{fila['P_EXCEDE_15']:.2f}".replace(".", ","))
c3.metric("Alerta (probabilidad ≥ 0,5)", "Sí" if fila["ALERTA_MODELO_15"] == 1 else "No")
c4.metric("Observado, repetición (µg/m³)", f"{fila['Y_DIA']:.1f}".replace(".", ","))
p25 = f"{fila['P_EXCEDE_25']:.2f}".replace(".", ",")
st.caption(
    f"Probabilidad de superar 25 µg/m³: {p25} "
    f"(solo descriptiva, sin regla de alerta). La alerta usa la probabilidad sin redondear (por eso 0,50 puede dar «No»). "
    f"El observado diario es el promedio de las horas con dato, y solo se listan los días con observado suficiente (VALIDO). Fuente: {F_DIARIA}."
)

st.subheader("Pronóstico horario con intervalo del 90 % (ACI)")
horas = horaria[(horaria["ESTACION"] == estacion) & (horaria["HORIZONTE"] == horizonte)
                & (horaria["HORA"].dt.strftime("%Y-%m-%d") == fecha)]
base = alt.Chart(horas).encode(x=alt.X("HORA:T", title="Hora local"))
banda = base.mark_area(opacity=0.25).encode(y=alt.Y("INF_ACI:Q", title="PM2.5 (µg/m³)"), y2="SUP_ACI:Q")
linea = base.mark_line(color="#1f77b4").encode(y="PRED_LGBM:Q")
obs = base.mark_line(color="#d62728", strokeDash=[4, 3]).encode(y="Y:Q")
st.altair_chart(banda + linea + obs, width="stretch")
st.caption(
    "Azul: pronóstico horario; banda: intervalo del 90 %; rojo discontinuo: observado (repetición). "
    f"El intervalo es horario y la probabilidad es diaria. Fuente: {F_HORARIA}."
)

st.subheader("Desempeño en 2025 (resultados guardados)")
t1, t2, t3, t4 = st.tabs(["Hipótesis", "Intervalos 90 %", "Excedencia 15 y 25", "Fiabilidad 15"])
with t1:
    st.dataframe(leer(F_CONTRASTE), width="stretch")
    st.caption(f"Fuente: {F_CONTRASTE}.")
with t2:
    cob = leer(F_COBERTURA)
    st.dataframe(cob, width="stretch")
    st.caption(f"Fuente: {F_COBERTURA}.")
with t3:
    st.dataframe(leer(F_EXCEDENCIA), width="stretch")
    st.caption(f"El nivel de 25 µg/m³ es descriptivo: revise la columna EVENTOS antes de interpretarlo. Fuente: {F_EXCEDENCIA}.")
with t4:
    st.dataframe(leer(F_FIABILIDAD), width="stretch")
    st.caption(f"Compare PROBABILIDAD_MEDIA con FRECUENCIA_OBSERVADA en cada intervalo. Fuente: {F_FIABILIDAD}.")

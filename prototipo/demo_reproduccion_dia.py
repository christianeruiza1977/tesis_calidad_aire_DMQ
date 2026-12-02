"""Demostración: reproduce un día ya guardado con el modelo LightGBM operativo.

Alcance (prototipo experimental, objetivo específico 6):
- Solo LEE `models/*.joblib` y la base consolidada. No entrena, no ajusta, no calcula métricas de 2025.
- Reconstruye los 27 predictores de las 24 horas de un día objetivo con la misma lógica de
  `construir_muestras` del cuaderno congelado (se COPIA, el cuaderno no se toca) y compara la
  predicción del modelo guardado con la que ya está en `reports/auditoria/`.
- No es un pronóstico en vivo: el día objetivo debe existir en el archivo de predicciones guardadas.

Uso (desde la raíz del proyecto):
    .venv\\Scripts\\python.exe prototipo\\demo_reproduccion_dia.py --fecha 2025-01-15
"""
from __future__ import annotations

import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parents[1]
BASE = RAIZ / "data" / "processed" / "consolidated" / "calidad_aire_centro_belisario_2021_2025_horaria_validada.csv"
PREDICCIONES = RAIZ / "reports" / "auditoria" / "predicciones_horarias_con_intervalos_prueba_2025.csv"
MODELOS = {"D+1 (24 h)": ("D1", 2), "D+2 (48 h)": ("D2", 3)}   # horizonte -> (etiqueta, k)
ESTACIONES = ["BELISARIO", "CENTRO"]                           # el código de estación es el orden de esta lista
METEO = ["TMP", "HUM", "VEL", "PRE", "RS", "LLU"]
TOLERANCIA = 1e-6


def leer_ventana(fecha: pd.Timestamp) -> pd.DataFrame:
    """Lee la base y conserva solo los 12 días previos y el día objetivo (lo mínimo para los rezagos)."""
    columnas = ["ESTACION", "HORA", "PM2.5", "DIR"] + METEO
    base = pd.read_csv(BASE, usecols=columnas, parse_dates=["HORA"])
    inicio = fecha - pd.Timedelta(days=12)
    fin = fecha + pd.Timedelta(days=1)
    return base[(base["HORA"] >= inicio) & (base["HORA"] < fin)].copy()


def construir_muestras_dia(ventana: pd.DataFrame, k: int, fecha: pd.Timestamp) -> pd.DataFrame:
    """Copia de `construir_muestras` (sección 17.2 del cuaderno), recortada al día objetivo."""
    partes = []
    for codigo, estacion in enumerate(ESTACIONES):
        t = ventana[ventana["ESTACION"] == estacion].sort_values("HORA").set_index("HORA")
        assert t.index.is_unique, f"{estacion}: horas repetidas"
        assert (t.index.to_series().diff().dropna() == pd.Timedelta(hours=1)).all(), f"{estacion}: faltan horas"
        pm = t["PM2.5"]
        meteo = t[METEO].copy()
        radianes = np.deg2rad(t["DIR"])
        meteo["DIR_SEN"] = np.sin(radianes)
        meteo["DIR_COS"] = np.cos(radianes)

        m = pd.DataFrame(index=t.index)
        m["ESTACION"] = estacion
        m["ESTACION_COD"] = codigo
        m["PM_ULT_DIA_MISMA_HORA"] = pm.shift(24 * k)
        m["PM_PEN_DIA_MISMA_HORA"] = pm.shift(24 * (k + 1))
        m["PM_HACE_7D_MISMA_HORA"] = pm.shift(24 * (k + 6))
        for c in meteo.columns:
            m[f"{c}_ULT_DIA_MISMA_HORA"] = meteo[c].shift(24 * k)

        diario = pd.DataFrame({"PM_MEDIA_ULT_DIA": pm.resample("D").mean(), "PM_MAX_ULT_DIA": pm.resample("D").max()})
        diario["PM_MEDIA_7D"] = diario["PM_MEDIA_ULT_DIA"].rolling(7, min_periods=4).mean()
        for c in meteo.columns:
            if c == "LLU":
                diario["LLU_TOTAL_ULT_DIA"] = meteo[c].resample("D").sum(min_count=1)
            else:
                diario[f"{c}_MEDIA_ULT_DIA"] = meteo[c].resample("D").mean()
        fecha_ultimo_dia = t.index.normalize() - pd.Timedelta(days=k)
        resumen = diario.reindex(fecha_ultimo_dia)
        resumen.index = t.index
        m = m.join(resumen)

        m["HORA_DIA"] = t.index.hour
        m["DIA_SEMANA"] = t.index.day_of_week
        m["MES"] = t.index.month
        m["ES_FIN_SEMANA"] = (t.index.day_of_week >= 5).astype(int)
        partes.append(m[m.index.normalize() == fecha])
    return pd.concat(partes).reset_index()


def reproducir(fecha_texto: str) -> pd.DataFrame:
    """Devuelve la comparación hora a hora entre lo reproducido y lo guardado para el día pedido."""
    fecha = pd.Timestamp(fecha_texto)
    guardadas = pd.read_csv(PREDICCIONES, parse_dates=["HORA"])
    guardadas = guardadas[guardadas["HORA"].dt.normalize() == fecha]
    if guardadas.empty:
        raise SystemExit(f"{fecha.date()} no está en las predicciones guardadas: la demo solo reproduce días ya guardados.")
    ventana = leer_ventana(fecha)
    filas = []
    for horizonte, (etiqueta, k) in MODELOS.items():
        paquete = joblib.load(next((RAIZ / "models").glob(f"lightgbm_operativo_{etiqueta}_entrenado_*.joblib")))
        muestras = construir_muestras_dia(ventana, k, fecha)
        assert len(paquete["columnas"]) == 27 and set(paquete["columnas"]) <= set(muestras.columns), "los 27 predictores del modelo no coinciden con los construidos"
        muestras["PRED_REPRODUCIDA"] = paquete["modelo"].predict(muestras[paquete["columnas"]])
        ref = guardadas[guardadas["HORIZONTE"] == horizonte][["ESTACION", "HORA", "PRED_LGBM"]]
        union = muestras[["ESTACION", "HORA", "PRED_REPRODUCIDA"]].merge(ref, on=["ESTACION", "HORA"], how="inner")
        union["HORIZONTE"] = horizonte
        union["DIFERENCIA_ABS"] = (union["PRED_REPRODUCIDA"] - union["PRED_LGBM"]).abs()
        filas.append(union)
    return pd.concat(filas, ignore_index=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fecha", default="2025-01-15", help="día objetivo AAAA-MM-DD (debe estar en las predicciones guardadas)")
    comparacion = reproducir(ap.parse_args().fecha)
    resumen = comparacion.groupby(["HORIZONTE", "ESTACION"]).agg(
        HORAS=("HORA", "size"), DIFERENCIA_MAX=("DIFERENCIA_ABS", "max"))
    print(resumen.to_string())
    peor = comparacion["DIFERENCIA_ABS"].max()
    assert len(comparacion) == 96, f"se esperaban 96 horas (2 horizontes x 2 estaciones x 24) y hay {len(comparacion)}"
    assert peor < TOLERANCIA, f"la reproducción difiere de lo guardado en {peor:.3e}"
    print(f"OK: las 96 predicciones se reproducen con el modelo guardado (diferencia máxima {peor:.2e} < {TOLERANCIA:g}).")


if __name__ == "__main__":
    main()

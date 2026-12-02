"""Derivados descriptivos a partir de archivos ya existentes (no toca el notebook).

Genera dos CSV nuevos en reports/auditoria/:
1. f1_alerta_climatologica_15ugm3_derivado.csv
2. pm25_promedio_diario_maximo_y_percentil98_derivado.csv

Uso: .venv\\Scripts\\python.exe scripts\\derivados_descriptivos.py
"""
import os

import numpy as np
import pandas as pd

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA_AUDITORIA = os.path.join(RAIZ, "reports", "auditoria")
RUTA_PROB_VALIDACION = os.path.join(CARPETA_AUDITORIA, "probabilidades_diarias_excedencia_2022_2024.csv")
RUTA_PROB_PRUEBA = os.path.join(CARPETA_AUDITORIA, "probabilidades_diarias_excedencia_prueba_2025.csv")
RUTA_BASE = os.path.join(RAIZ, "data", "processed", "consolidated",
                         "calidad_aire_centro_belisario_2021_2025_horaria_validada.csv")
RUTA_SALIDA_F1 = os.path.join(CARPETA_AUDITORIA, "f1_alerta_climatologica_15ugm3_derivado.csv")
RUTA_SALIDA_PM25 = os.path.join(CARPETA_AUDITORIA, "pm25_promedio_diario_maximo_y_percentil98_derivado.csv")

UMBRAL_PROBABILIDAD = 0.5   # alerta del modelo si p >= 0,5 (misma regla del notebook)
MIN_HORAS_DIA = 18          # dia valido con al menos 18 horas con dato
ESTACIONES = ["BELISARIO", "CENTRO"]
HORIZONTES = ["D+1 (24 h)", "D+2 (48 h)"]


# ---------------------------------------------------------------- Parte 1: F1

def precision_exhaustividad_f1(observado, alerta):
    """Calcula precision, exhaustividad y F1 con listas 0/1 (bucle explicito)."""
    tp = 0
    fp = 0
    fn = 0
    for i in range(len(observado)):
        if alerta[i] == 1 and observado[i] == 1:
            tp += 1
        elif alerta[i] == 1 and observado[i] == 0:
            fp += 1
        elif alerta[i] == 0 and observado[i] == 1:
            fn += 1
    precision = tp / (tp + fp) if (tp + fp) > 0 else float("nan")
    exhaustividad = tp / (tp + fn) if (tp + fn) > 0 else float("nan")
    if tp > 0:
        f1 = 2 * precision * exhaustividad / (precision + exhaustividad)
    else:
        f1 = float("nan")
    return precision, exhaustividad, f1


def filas_f1(datos, periodo):
    """Una fila por horizonte con las tres alertas (modelo, persistencia, climatologia)."""
    filas = []
    for horizonte in HORIZONTES:
        sub = datos[(datos["HORIZONTE"] == horizonte) & (datos["VALIDO"] == True)]  # noqa: E712
        observado = sub["O_15"].astype(int).tolist()
        # Regla del notebook: alerta del modelo si p >= 0,5
        alerta_modelo = (sub["P_EXCEDE_15"] >= UMBRAL_PROBABILIDAD).astype(int).tolist()
        alerta_pers = sub["ALERTA_PERS_15"].astype(int).tolist()
        alerta_clim = sub["ALERTA_CLIM_15"].astype(int).tolist()
        fila = {"PERIODO": periodo, "HORIZONTE": horizonte, "DIAS_VALIDOS": len(sub),
                "EVENTOS": sum(observado)}
        for nombre, alerta in [("MODELO", alerta_modelo), ("PERSISTENCIA", alerta_pers),
                               ("CLIMATOLOGIA", alerta_clim)]:
            p, e, f = precision_exhaustividad_f1(observado, alerta)
            fila["PRECISION_" + nombre] = round(p, 5)
            fila["EXHAUSTIVIDAD_" + nombre] = round(e, 5)
            fila["F1_" + nombre] = round(f, 5)
            fila["ALERTAS_" + nombre] = sum(alerta)
        filas.append(fila)
    return filas


def calcular_f1():
    validacion = pd.read_csv(RUTA_PROB_VALIDACION)
    # Validacion agrupada = 2023 y 2024 (2022 es el primer pliegue sin probabilidades)
    validacion = validacion[validacion["ANIO_VALIDACION"].isin([2023, 2024])]
    prueba = pd.read_csv(RUTA_PROB_PRUEBA)
    filas = filas_f1(validacion, "VALIDACION_2023_2024_AGRUPADA") + filas_f1(prueba, "PRUEBA_2025")
    return pd.DataFrame(filas)


# ------------------------------------------------------------ Parte 2: PM2.5

def promedios_diarios(base):
    """Devuelve dict {(estacion, fecha): promedio} solo con dias de >= 18 horas."""
    sumas = {}
    cuentas = {}
    for i in range(len(base)):
        if not base["PM2.5_VALIDO"].iloc[i]:
            continue
        valor = base["PM2.5"].iloc[i]
        if np.isnan(valor):
            continue
        clave = (base["ESTACION"].iloc[i], base["HORA"].iloc[i].date())
        sumas[clave] = sumas.get(clave, 0.0) + valor
        cuentas[clave] = cuentas.get(clave, 0) + 1
    resultado = {}
    for clave in sumas:
        if cuentas[clave] >= MIN_HORAS_DIA:
            resultado[clave] = sumas[clave] / cuentas[clave]
    return resultado


def resumen_dias(dias, estacion, etiqueta):
    """dias: lista de (fecha, promedio). Calcula las estadisticas de una fila."""
    valores = [v for (_, v) in dias]
    maximo = -1.0
    fecha_maximo = None
    for fecha, v in dias:
        if v > maximo:
            maximo = v
            fecha_maximo = fecha
    sobre15 = sum(1 for v in valores if v > 15)
    sobre25 = sum(1 for v in valores if v > 25)
    n = len(valores)
    return {
        "ESTACION": estacion, "PERIODO": etiqueta, "DIAS_VALIDOS": n,
        "MAXIMO_PROMEDIO_DIARIO": round(maximo, 2), "FECHA_MAXIMO": str(fecha_maximo),
        "P98_PROMEDIO_DIARIO": round(float(np.percentile(valores, 98)), 2),
        "DIAS_PROMEDIO_MAYOR_IGUAL_50": sum(1 for v in valores if v >= 50),
        "DIAS_SOBRE_15": sobre15, "PCT_SOBRE_15": round(100 * sobre15 / n, 2),
        "DIAS_SOBRE_25": sobre25, "PCT_SOBRE_25": round(100 * sobre25 / n, 2),
    }


def calcular_pm25():
    base = pd.read_csv(RUTA_BASE, usecols=["ESTACION", "HORA", "PM2.5", "PM2.5_VALIDO"])
    base["HORA"] = pd.to_datetime(base["HORA"])
    diarios = promedios_diarios(base)
    filas = []
    for estacion in ESTACIONES:
        # Dias de la estacion ordenados por fecha
        dias_est = sorted([(k[1], v) for k, v in diarios.items() if k[0] == estacion])
        for anio in range(2021, 2026):
            dias = [(f, v) for (f, v) in dias_est if f.year == anio]
            filas.append(resumen_dias(dias, estacion, str(anio)))
        # Filas de total por periodo
        filas.append(resumen_dias([(f, v) for (f, v) in dias_est if f.year <= 2024], estacion, "2021-2024"))
        filas.append(resumen_dias(dias_est, estacion, "2021-2025"))
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- Principal

def buscar(df, **condiciones):
    sub = df
    for col, val in condiciones.items():
        sub = sub[sub[col] == val]
    assert len(sub) == 1, condiciones
    return sub.iloc[0]


def main():
    f1 = calcular_f1()
    f1.to_csv(RUTA_SALIDA_F1, index=False)
    pm = calcular_pm25()
    pm.to_csv(RUTA_SALIDA_PM25, index=False)
    print(f1[["PERIODO", "HORIZONTE", "DIAS_VALIDOS", "F1_CLIMATOLOGIA", "F1_MODELO", "F1_PERSISTENCIA"]])
    print(pm.to_string())

    # --- asserts F1 (valores esperados del validador y de los CSV existentes)
    tol = 0.001
    p25 = "PRUEBA_2025"
    val = "VALIDACION_2023_2024_AGRUPADA"
    assert abs(buscar(f1, PERIODO=p25, HORIZONTE=HORIZONTES[0])["F1_CLIMATOLOGIA"] - 0.5552) < tol
    assert abs(buscar(f1, PERIODO=p25, HORIZONTE=HORIZONTES[1])["F1_CLIMATOLOGIA"] - 0.5556) < tol
    assert abs(buscar(f1, PERIODO=val, HORIZONTE=HORIZONTES[0])["F1_CLIMATOLOGIA"] - 0.4595) < tol
    assert abs(buscar(f1, PERIODO=val, HORIZONTE=HORIZONTES[1])["F1_CLIMATOLOGIA"] - 0.4571) < tol
    assert abs(buscar(f1, PERIODO=p25, HORIZONTE=HORIZONTES[0])["F1_MODELO"] - 0.581) < tol
    assert abs(buscar(f1, PERIODO=p25, HORIZONTE=HORIZONTES[1])["F1_MODELO"] - 0.542) < tol
    assert abs(buscar(f1, PERIODO=p25, HORIZONTE=HORIZONTES[0])["F1_PERSISTENCIA"] - 0.464) < tol
    assert abs(buscar(f1, PERIODO=p25, HORIZONTE=HORIZONTES[1])["F1_PERSISTENCIA"] - 0.409) < tol

    # --- asserts PM2.5
    bel = buscar(pm, ESTACION="BELISARIO", PERIODO="2021-2025")
    cen = buscar(pm, ESTACION="CENTRO", PERIODO="2021-2025")
    assert abs(bel["MAXIMO_PROMEDIO_DIARIO"] - 34.1) < 0.05 and bel["FECHA_MAXIMO"] == "2024-09-27"
    assert abs(cen["MAXIMO_PROMEDIO_DIARIO"] - 43.1) < 0.05 and cen["FECHA_MAXIMO"] == "2024-11-12"
    assert bel["DIAS_PROMEDIO_MAYOR_IGUAL_50"] == 0 and cen["DIAS_PROMEDIO_MAYOR_IGUAL_50"] == 0
    assert abs(buscar(pm, ESTACION="BELISARIO", PERIODO="2024")["P98_PROMEDIO_DIARIO"] - 27.7) < 0.05
    assert abs(buscar(pm, ESTACION="CENTRO", PERIODO="2024")["P98_PROMEDIO_DIARIO"] - 27.9) < 0.05
    assert (bel["DIAS_SOBRE_15"], bel["DIAS_VALIDOS"], bel["DIAS_SOBRE_25"]) == (788, 1744, 53)
    assert (cen["DIAS_SOBRE_15"], cen["DIAS_VALIDOS"], cen["DIAS_SOBRE_25"]) == (719, 1754, 40)
    print("Todos los asserts pasaron.")


if __name__ == "__main__":
    main()

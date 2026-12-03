# Pronóstico probabilístico de PM2.5 en Quito — Calidad del aire

Proyecto de ciencia de datos para pronosticar PM2.5 a 24 y 48 horas (D+1 y D+2) en las estaciones **Belisario** y **Centro** de la Red Metropolitana de Monitoreo Atmosférico de Quito (REMMAQ).

**Integrantes:** Kevin Ambuludi, Rodrigo Soria, Christian Ruiz.

## Estado

| Etapa                                             | Notebook                                       |
| ------------------------------------------------- | ---------------------------------------------- |
| 1. Adquisición, consolidación y QA/QC (2021–2025) | `notebooks/Project_CalidadAire_final_v3.ipynb` |
| 2. Modelado (24 y 48 h)                           | `notebooks/Project_CalidadAire_final_v3.ipynb` |

> **ADVERTENCIA: el notebook está congelado.** Reejecutarlo vuelve a leer 2025, y la evaluación de 2025 se hizo una sola vez. Cambiar cualquier código de modelado (variables, hiperparámetros, X, Z, regla de alerta) invalida los resultados. Los modelos entrenados están en `models/`  y el sello de congelación en `reports/auditoria/sello_congelacion_pre_2025.json`.

El notebook canónico es `notebooks/Project_CalidadAire_final_v3.ipynb` (36 secciones). La sección 17 fija el margen X = 15 % de mejora mínima sobre la persistencia con validación cronológica 2022–2024. La etapa 2 incluye climatología y margen Z (Z = 0 %), modelo estadístico, gradient boosting (LightGBM como modelo principal y HGB como contraste), intervalos conformes al 90 %, probabilidad de superar 15 µg/m³ y evaluación única en 2025 (secciones 29 a 36).


Enlaces principales:

- Modelos: `models/` modelos entrenados
- Scripts: `scripts/sellar_congelacion.py` (sello de congelación), `scripts/derivados_descriptivos.py` (CSV derivados).

## Estructura

```text
ProjectCalidadAire/
├── data/
│   ├── raw/ambiente_quito/  # 14 RAR + Marco_QAQC_REMMAQ.pdf tal como se descargan (no editar)
│   ├── interim/extraidos/   # Un Excel por variable, en su propia carpeta
│   ├── interim/cache/       # Copias rápidas de los Excel (se regeneran solas)
│   └── processed/consolidated/  # Base horaria validada
├── notebooks/               # Notebook canónico (final_v3) y Prototipo_Objetivo6_comprobaciones.ipynb
├── reports/
│   ├── auditoria/           # Inventarios, cobertura, duplicados, QA/QC, disponibilidad, metadatos, umbrales
│   ├── figures/
├── models/                  # 10 modelos .joblib entrenados con 2021–2024 (Etapa 2)
├── prototipo/               # Prototipo del objetivo 6: app_repeticion.py y demo_reproduccion_dia.py
├── scripts/                 # sellar_congelacion.py, derivados_descriptivos.py, construir_anteproyecto_docx.py
├── requirements.txt         # Rangos de versiones
└── requirements.lock.txt    # Versiones exactas (sellado)
```

## Cómo reproducir

1. Instalar Python 3.11 o superior y la herramienta **UnRAR** (WinRAR en Windows, `unrar` en Linux/macOS).
2. Crear el entorno e instalar las versiones exactas (`requirements.lock.txt`, sellado; `requirements.txt` solo lista rangos):

   ```bash
   python -m venv .venv
   .venv/Scripts/activate        # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.lock.txt
   python -m ipykernel install --user --name calidad-aire-venv
   ```

   El notebook debe ejecutarse con el kernel `calidad-aire-venv` (Python 3.14.3).
3. Solo para consultar la Etapa 1 o reproducir desde cero en una copia: ejecutar el notebook.

   ```bash
   cd notebooks
   jupyter nbconvert --to notebook --execute --inplace Project_CalidadAire_final_v3.ipynb
   ```

   La primera ejecución descarga ~130 MB del portal y lee los Excel (unos 5 minutos). Las siguientes reutilizan los archivos validados por hash.

## Prototipo de consulta 

Prototipo **experimental** en `prototipo/`. No es un pronóstico en vivo, no es operativo y no debe usarse para decisiones de salud pública. 

- `prototipo/app_repeticion.py`: aplicación **Streamlit en modo repetición**. Muestra, por estación (Belisario, Centro), horizonte (D+1, D+2) y día de 2025, el pronóstico del LightGBM operativo, el intervalo del 90 % y la probabilidad de superar 15 µg/m³ que ya se calcularon en la evaluación única. **Solo lee `reports/auditoria/`**: no importa `joblib`, no carga modelos y no lee `data/`.
- `prototipo/demo_reproduccion_dia.py`: reproduce un día ya guardado. Lee en solo lectura `models/*.joblib` y la base consolidada, reconstruye los 27 predictores con la lógica de `construir_muestras` (copiada, el notebook congelado no se toca) y la compara con las predicciones guardadas en `reports/auditoria/` con tolerancia de 1e-6. El día debe existir en las predicciones guardadas.
- `notebooks/Prototipo_Objetivo6_comprobaciones.ipynb`: comprobaciones independientes (versiones frente al lock, la app solo lee `reports/auditoria/`, conteos del calendario de 2025, coincidencia con `resultado_evaluacion_2025.json`, modelos sin cambios) y captura de la app.
- Fuera de alcance: reentrenar, ajustar, recalcular métricas de 2025, reejecutar o editar el notebook congelado, y tocar `respaldos/`, `models/` o el sello de congelación.

Ejecutar desde la raíz del proyecto (con el entorno `.venv` del paso 2 de «Cómo reproducir»):

```bash
.venv/Scripts/python.exe -m streamlit run prototipo/app_repeticion.py                # app (Linux/macOS: .venv/bin/python)
.venv/Scripts/python.exe prototipo/demo_reproduccion_dia.py         # demostración
```

**Enlace:** Publicado en la plataforma STREAMLIT de acceso público.
https://tesiscalidadairedmq-zecttazyvmkrjtxwgos4cq.streamlit.app

Nota: El código vive en el notebook y en `prototipo/`.

## Productos

- `data/processed/consolidated/calidad_aire_centro_belisario_2021_2025_horaria_validada.csv`: 87.648 filas (2 estaciones × 43.824 horas), clave única `ESTACION–HORA`, columna `PARTICION`
  (ENTRENAMIENTO 2021–2024 / PRUEBA 2025). Por cada variable: `VAR_RAW`, `VAR`, `VAR_VALIDO`, `VAR_MOTIVO`.
- `reports/figures/dias_superan_15ugm3_estacion_anio.png` y `reports/auditoria/dias_superan_15ugm3_estacion_*.csv`:
  proporción de días con PM2.5 > 15 µg/m³ (guía OMS 2021, promedio de 24 h) por estación y año, con sensibilidad al criterio de día válido (sección 16 del notebook; supuesto propio de ≥ 18 h válidas).
- `reports/auditoria/`: inventario de fuentes con SHA-256, matriz de cobertura variable–estación–año, catálogo de estaciones, excepciones temporales, duplicados y conflictos, umbrales y resumen QA/QC, disponibilidad, diccionario
  de datos y `metadatos_ejecucion.json`.

## Fuente

Secretaría de Ambiente del DMQ — <https://datosambiente.quito.gob.ec/>. Las reglas de validación siguen el documento `Marco_QAQC_REMMAQ.pdf` publicado en el mismo portal.


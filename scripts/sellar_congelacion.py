"""Sella la congelación previa a 2025: agrega al sello el hash del notebook sin salidas.

El notebook (sección 28.6) ya guardó en reports/auditoria/sello_congelacion_pre_2025.json el SHA-256 de los
archivos de configuración, de las dependencias y de la base. Un notebook no puede calcular su propio hash,
así que este script lo hace desde fuera:

1. Comprueba que los archivos ya sellados no cambiaron (si cambió alguno, se detiene).
2. Lee el .ipynb y se queda SOLO con el tipo y el texto de cada celda de código y de markdown.
   Se descartan las salidas, los números de ejecución y los metadatos, que cambian en cada ejecución.
   Así el hash solo cambia si alguien cambia el código o el texto.
3. Calcula el SHA-256 de ese contenido y lo agrega al sello.

Uso (desde la raíz del proyecto):
    .venv\\Scripts\\python.exe scripts\\sellar_congelacion.py
"""
import hashlib
import json
from datetime import datetime
from pathlib import Path

RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
RUTA_NOTEBOOK = RAIZ_PROYECTO / "notebooks" / "Project_CalidadAire_final_v3.ipynb"
RUTA_SELLO = RAIZ_PROYECTO / "reports" / "auditoria" / "sello_congelacion_pre_2025.json"


def calcular_sha256(ruta_archivo):
    """Calcula el SHA-256 de un archivo leyéndolo por bloques de 1 MB."""
    hash_sha = hashlib.sha256()
    with open(ruta_archivo, "rb") as archivo:
        bloque = archivo.read(1024 * 1024)
        while bloque:
            hash_sha.update(bloque)
            bloque = archivo.read(1024 * 1024)
    return hash_sha.hexdigest()


def hash_notebook_sin_salidas(ruta_notebook):
    """Devuelve (hash, número de celdas) del notebook considerando solo el tipo y el texto de cada celda."""
    with open(ruta_notebook, encoding="utf-8") as archivo:
        notebook = json.load(archivo)

    celdas_limpias = []
    for celda in notebook["cells"]:
        if celda["cell_type"] not in ("code", "markdown"):
            continue
        fuente = celda["source"]
        if isinstance(fuente, list):
            fuente = "".join(fuente)
        celdas_limpias.append({"tipo": celda["cell_type"], "texto": fuente})

    # Serialización fija (claves ordenadas, sin espacios variables) para que el hash sea estable
    contenido = json.dumps(celdas_limpias, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(contenido.encode("utf-8")).hexdigest(), len(celdas_limpias)


def main():
    assert RUTA_SELLO.exists(), "No existe el sello: ejecutar primero el notebook completo (sección 28.6)"
    with open(RUTA_SELLO, encoding="utf-8") as archivo:
        sello = json.load(archivo)

    # 1. Los archivos ya sellados no deben haber cambiado
    for nombre, datos in sello["archivos"].items():
        ruta = RAIZ_PROYECTO / datos["ruta"]
        assert ruta.exists(), f"Falta el archivo sellado: {datos['ruta']}"
        assert calcular_sha256(ruta) == datos["sha256"], f"{nombre} cambió después del sello"
    print(f"Archivos sellados verificados: {len(sello['archivos'])}")

    # 2 y 3. Hash del notebook sin salidas
    huella, n_celdas = hash_notebook_sin_salidas(RUTA_NOTEBOOK)

    anterior = sello.get("notebook_sin_salidas", {})
    if anterior.get("estado") == "sellado":
        # Ya estaba sellado: no se sobrescribe, solo se informa si coincide
        assert anterior["sha256"] == huella, "El notebook cambió después del sello"
        print("El notebook ya estaba sellado y coincide:", huella)
        return

    sello["notebook_sin_salidas"] = {
        "estado": "sellado",
        "ruta": RUTA_NOTEBOOK.relative_to(RAIZ_PROYECTO).as_posix(),
        "sha256": huella,
        "celdas_codigo_y_markdown": n_celdas,
        "criterio": "SHA-256 del JSON [{tipo, texto}] de las celdas de codigo y markdown, sin salidas ni metadatos",
        "fecha_hora_sello_notebook": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(RUTA_SELLO, "w", encoding="utf-8") as archivo:
        json.dump(sello, archivo, ensure_ascii=False, indent=2)
    print(f"Notebook sellado ({n_celdas} celdas): {huella}")


if __name__ == "__main__":
    main()

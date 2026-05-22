"""
scripts/eval_show.py

Lee un experimento de eval de LangSmith y muestra una tabla compacta
(nombre, esperado, obtenido, score) marcando los desvíos y su dirección.
NO llama al LLM — solo lee runs/ejemplos. Sin costo de tokens OpenAI.

Uso:
    python scripts/eval_show.py <nombre_experimento>
    python scripts/eval_show.py            (usa el más reciente del dataset)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

from dotenv import load_dotenv
load_dotenv()
from langsmith import Client

DATASET = "anabasis-leads-calificacion-v1"
client = Client()


def experimento_objetivo() -> str:
    if len(sys.argv) > 1:
        return sys.argv[1]
    # más reciente asociado al dataset
    ds = client.read_dataset(dataset_name=DATASET)
    sesiones = list(client.list_projects(reference_dataset_id=ds.id))
    sesiones.sort(key=lambda p: p.start_time or "", reverse=True)
    return sesiones[0].name


def main():
    exp = experimento_objetivo()
    print(f"Experimento: {exp}\n")
    cache_examples = {}

    filas = []
    for run in client.list_runs(project_name=exp, is_root=True):
        nombre = (run.extra or {}).get("metadata", {}).get("ls_example_nombre", "?")
        got = (run.outputs or {}).get("clasificacion")
        score = (run.outputs or {}).get("score")
        ref_id = run.reference_example_id
        if ref_id not in cache_examples:
            ex = client.read_example(ref_id)
            cache_examples[ref_id] = (ex.outputs or {}).get("clasificacion_esperada")
        esperado = cache_examples[ref_id]
        ok = got == esperado
        filas.append((nombre, esperado, got, score, ok))

    filas.sort(key=lambda f: (f[4], f[0]))  # primero los fallos
    print(f"{'caso':<34}{'esperado':<10}{'obtenido':<10}{'score':<7}{'ok'}")
    aciertos = 0
    for nombre, esperado, got, score, ok in filas:
        marca = "✓" if ok else "✗"
        if ok:
            aciertos += 1
        else:
            # dirección del error
            orden = {"frio": 0, "tibio": 1, "caliente": 2}
            dirn = "↑ sube" if orden.get(got, 1) > orden.get(esperado, 1) else "↓ baja"
            marca = f"✗ {dirn}"
        print(f"{nombre:<34}{esperado:<10}{str(got):<10}{str(score):<7}{marca}")
    print(f"\nAciertos de banda: {aciertos}/{len(filas)} = {aciertos/len(filas)*100:.1f}%")


if __name__ == "__main__":
    main()

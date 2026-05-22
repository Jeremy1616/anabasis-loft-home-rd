"""
scripts/debug_langsmith_deep.py

Debuggear a fondo la estructura de los runs padre.
"""

import os
import json
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("LANGCHAIN_API_KEY")
project = os.getenv("LANGCHAIN_PROJECT")

from langsmith import Client

client = Client(api_key=api_key)

# Obtener runs
all_runs = list(client.list_runs(project_name=project, limit=100))

# Filtrar runs padre
padre_runs = []
for run in all_runs:
    has_children = hasattr(run, 'child_runs') and run.child_runs and len(run.child_runs) > 0
    if has_children:
        padre_runs.append(run)

if not padre_runs:
    print("No hay runs padre (con child_runs)")
else:
    run = padre_runs[0]  # Primer run padre
    print("="*70)
    print("  RUN PADRE (con child_runs)")
    print("="*70 + "\n")

    print(f"run.name: {run.name}")
    print(f"run.status: {run.status}")
    print(f"run.session_id: {run.session_id}")
    print(f"Num child_runs: {len(run.child_runs) if run.child_runs else 0}")
    print()

    print("run.inputs (keys):")
    if run.inputs:
        print(f"  {list(run.inputs.keys())}")
    else:
        print("  (vacío)")
    print()

    print("run.outputs (keys):")
    if run.outputs:
        print(f"  {list(run.outputs.keys())}")
        # Mostrar contenido truncado
        print("\nrun.outputs (contenido):")
        print(json.dumps(run.outputs, indent=2, default=str)[:800])
    else:
        print("  (vacío o None)")
    print()

    print("run.metadata (keys):")
    if run.metadata:
        print(f"  {list(run.metadata.keys())}")
    else:
        print("  (vacío o None)")
    print()

    print("Child runs:")
    for i, child in enumerate(run.child_runs[:5]):  # Primeros 5
        print(f"  {i+1}. {child.name} — status: {child.status}")
        if child.outputs:
            print(f"     outputs (keys): {list(child.outputs.keys())}")

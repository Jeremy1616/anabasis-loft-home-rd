import os
import json
from dotenv import load_dotenv
load_dotenv()

from langsmith import Client

client = Client(api_key=os.getenv("LANGCHAIN_API_KEY"))

all_runs = list(client.list_runs(project_name=os.getenv("LANGCHAIN_PROJECT"), limit=20))

# Buscar run raíz
root_run = None
for run in all_runs:
    depth = run.metadata.get("ls_run_depth", -1) if run.metadata else -1
    if depth == 0:
        root_run = run
        break

if root_run:
    print("="*70)
    print(f"  RUN RAIZ ENCONTRADO")
    print("="*70 + "\n")

    print(f"name: {root_run.name}")
    print(f"status: {root_run.status}")
    print(f"ls_run_depth: {root_run.metadata.get('ls_run_depth') if root_run.metadata else 'N/A'}")
    print()

    print("outputs:")
    if root_run.outputs:
        print(f"  Type: {type(root_run.outputs)}")
        print(f"  Keys: {list(root_run.outputs.keys())}")
        print("\n  Contenido:")
        print(json.dumps(root_run.outputs, indent=2, default=str)[:1000])
    else:
        print("  (None o vacío)")
    print()

    print("inputs:")
    if root_run.inputs:
        print(f"  Type: {type(root_run.inputs)}")
        print(f"  Keys: {list(root_run.inputs.keys())}")
    else:
        print("  (None o vacío)")
else:
    print("No se encontró run raíz")

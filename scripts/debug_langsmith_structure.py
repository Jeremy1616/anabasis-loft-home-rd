"""
scripts/debug_langsmith_structure.py

Debuggear qué estructura tienen los runs en LangSmith.
"""

import os
import json
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("LANGCHAIN_API_KEY")
project = os.getenv("LANGCHAIN_PROJECT")

from langsmith import Client

client = Client(api_key=api_key)

print(f"Proyecto: {project}\n")

# Obtener UNA traza
runs = list(client.list_runs(project_name=project, limit=1))

if not runs:
    print("Sin trazas")
else:
    run = runs[0]
    print("="*70)
    print("  ESTRUCTURA DE UN RUN EN LANGSMITH")
    print("="*70 + "\n")

    print(f"run.name: {run.name}")
    print(f"run.id: {run.id}")
    print(f"run.status: {run.status}")
    print(f"run.start_time: {run.start_time}")
    print(f"run.end_time: {run.end_time}")
    print()

    print("run.inputs:")
    print(json.dumps(run.inputs, indent=2, default=str)[:500])
    print()

    print("run.outputs:")
    print(json.dumps(run.outputs, indent=2, default=str)[:500])
    print()

    print("run.metadata:")
    print(json.dumps(run.metadata, indent=2, default=str)[:500])
    print()

    print("run.error:")
    print(run.error)
    print()

    if hasattr(run, 'child_runs') and run.child_runs:
        print(f"Child runs: {len(run.child_runs)}")
        for child in run.child_runs[:2]:
            print(f"  - {child.name}")
            print(f"    outputs: {json.dumps(child.outputs, indent=6, default=str)[:200]}")
    else:
        print("No child runs encontrados")

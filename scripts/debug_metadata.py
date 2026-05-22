import os
import json
from dotenv import load_dotenv
load_dotenv()

from langsmith import Client

client = Client(api_key=os.getenv("LANGCHAIN_API_KEY"))

runs = list(client.list_runs(project_name=os.getenv("LANGCHAIN_PROJECT"), limit=10))

print(f"Total runs: {len(runs)}\n")
for i, run in enumerate(runs[:10]):
    print(f"Run {i+1}: {run.name}")
    print(f"  status: {run.status}")
    if run.metadata:
        for k in ['langgraph_step', 'langgraph_node', 'langgraph_path', 'ls_run_depth', 'parent_run_id']:
            if k in run.metadata:
                print(f"  {k}: {run.metadata[k]}")
    print()

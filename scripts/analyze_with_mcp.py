"""
scripts/analyze_with_mcp.py

Conectarse al MCP server de LangSmith y analizar trazas en detalle.
"""

import os
import json
import httpx
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("LANGCHAIN_API_KEY")
project = os.getenv("LANGCHAIN_PROJECT")

if not api_key or not project:
    print("[ERROR] LANGCHAIN_API_KEY o LANGCHAIN_PROJECT no configuradas")
    exit(1)

# URL del servidor MCP hosteado
MCP_URL = "https://langsmith-mcp-server.onrender.com/mcp"

print("\n" + "="*70)
print("  CONECTARSE AL MCP SERVER DE LANGSMITH")
print("="*70 + "\n")

print(f"MCP URL: {MCP_URL}")
print(f"Project: {project}")
print(f"API Key: {api_key[:20]}...\n")

# El MCP server de LangSmith es un servidor HTTP que expone herramientas vía JSON-RPC
# Vamos a intentar listar las herramientas disponibles

try:
    # Listar las herramientas disponibles (JSON-RPC list_tools)
    request_body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/list"
    }

    print("[1] Listing available tools from MCP server...\n")

    with httpx.Client() as client:
        response = client.post(
            MCP_URL,
            json=request_body,
            headers={
                "Authorization": f"Bearer {api_key}",
                "X-LangSmith-Project": project,
            }
        )

        print(f"Status: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"Response: {json.dumps(result, indent=2)[:500]}")
        else:
            print(f"Error: {response.text[:300]}")

except Exception as e:
    print(f"[ERROR] {str(e)}")
    print("\nNota: El MCP server puede no estar disponible o requiere configuración diferente.")
    print("Alternativa: Usamos el SDK de LangSmith directamente.\n")

    # Fallback: usar el SDK de LangSmith que ya instalamos
    print("Usando SDK de LangSmith en su lugar...\n")

    from langsmith import Client

    client = Client(api_key=api_key)

    print("[ANÁLISIS DETALLADO VÍA SDK]\n")

    # Obtener runs (trazas)
    all_runs = list(client.list_runs(
        project_name=project,
        limit=100
    ))

    # Filtrar solo los runs raíz
    root_runs = [r for r in all_runs
                 if r.metadata and r.metadata.get("ls_run_depth") == 0]

    print(f"Runs encontrados: {len(root_runs)}\n")

    for idx, run in enumerate(root_runs, 1):
        print(f"{'='*70}")
        print(f"RUN {idx} — {run.id}")
        print(f"{'='*70}\n")

        outputs = run.outputs or {}

        # Inputs del grafo
        inputs = run.inputs or {}
        current_msg = inputs.get("current_message", "")
        print(f"INPUT (mensaje del lead):")
        print(f"  {current_msg}\n")

        # Output del Agente 2 (Qualification)
        qualification = outputs.get("qualification", {})
        print(f"AGENTE 2 (Calificación):")
        print(f"  Score: {qualification.get('score')}/100")
        print(f"  Classification: {qualification.get('classification')}")
        print(f"  Lead Profile: {json.dumps(qualification.get('lead_profile', {}), indent=4, ensure_ascii=False)}\n")

        # Output del Agente 3 (Decision)
        final_response = outputs.get("final_response", {})
        print(f"AGENTE 3 (Decisión):")
        print(f"  Action: {final_response.get('action')}")
        print(f"  Message to Lead: {final_response.get('message_to_lead', '')[:100]}...")
        print(f"  Advisor Summary: {final_response.get('advisor_summary', '')[:100]}...\n")

        # Tokens
        tokens = outputs.get("tokens_used", 0)
        print(f"TOKENS TOTALES: {tokens}\n")

        # Análisis: ¿qué salió bien o mal?
        print(f"ANÁLISIS:")
        score = qualification.get('score', 0)
        if score < 30:
            print(f"  ⚠️  Score muy bajo ({score}). Posibles problemas:")
            print(f"     - Agente 2 es muy estricto en la evaluación")
            print(f"     - El prompt del Agente 2 no reconoce bien los datos del lead")
            print(f"     - Falta contexto en el histórico de mensajes")

        action = final_response.get('action')
        if action == "save_history" and score < 40:
            print(f"  💾 Lead guardado como frío — no se notificó al asesor")

        if tokens > 5000:
            print(f"  ⚡ Tokens altos ({tokens}). Posibles mejoras:")
            print(f"     - Reducir tamaño del prompt del Agente 2")
            print(f"     - Limitar el historial de mensajes")

        print()

except Exception as e2:
    print(f"[ERROR fallback] {str(e2)}")
    import traceback
    traceback.print_exc()

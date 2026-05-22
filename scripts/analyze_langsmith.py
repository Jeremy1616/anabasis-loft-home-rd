"""
scripts/analyze_langsmith.py

Conectarse a LangSmith, leer trazas y analizar el comportamiento de los agentes.
Uso: python scripts/analyze_langsmith.py
"""

import os
import sys
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("LANGCHAIN_API_KEY")
project = os.getenv("LANGCHAIN_PROJECT")

if not api_key or not project:
    print("[ERROR] LANGCHAIN_API_KEY o LANGCHAIN_PROJECT no configuradas en .env")
    sys.exit(1)

# Importar cliente de LangSmith
from langsmith import Client

def analyze_traces():
    """Lee trazas de LangSmith y analiza el comportamiento de los agentes."""

    client = Client(api_key=api_key)

    print("\n" + "="*70)
    print("  ANALISIS DE AGENTES EN LANGSMITH")
    print("="*70)
    print(f"\nProyecto: {project}")
    print(f"Conectando a LangSmith...\n")

    try:
        # Obtener todas las trazas del proyecto
        all_runs = list(client.list_runs(
            project_name=project,
            limit=100  # Últimas 100 invocaciones (incluye sub-nodos)
        ))

        if not all_runs:
            print("[INFO] No hay trazas en el proyecto aún.")
            print("Ejecuta: python scripts/test_langsmith.py")
            print("O inicia: python scripts/interactive_agent.py")
            return

        # Filtrar solo los runs raíz (ls_run_depth == 0)
        # Estos son las ejecuciones completas del grafo
        runs = []
        for run in all_runs:
            depth = run.metadata.get("ls_run_depth", -1) if run.metadata else -1
            if depth == 0:
                runs.append(run)

        if not runs:
            print("[INFO] No hay ejecuciones del grafo aún.")
            print(f"(Se encontraron {len(all_runs)} trazas de sub-nodos, pero ninguna raíz)")
            print("\nEjecuta: python scripts/test_langsmith.py")
            print("O inicia: python scripts/interactive_agent.py")
            return

        print(f"[OK] {len(runs)} ejecuciones del grafo raíz encontradas\n"
              f"     (filtradas de {len(all_runs)} trazas totales)\n")

        # Analizar trazas
        total_tokens = 0
        total_latency = 0.0
        agent_metrics = {
            "agent1_reception": {"calls": 0, "tokens": 0, "latency": 0.0},
            "agent2_qualification": {"calls": 0, "tokens": 0, "latency": 0.0},
            "agent3_decision": {"calls": 0, "tokens": 0, "latency": 0.0},
        }

        scores = []
        classifications = {"caliente": 0, "tibio": 0, "frio": 0}
        actions = {"save_history": 0, "nurturing": 0, "notify_advisor": 0}
        errors_found = []

        print("="*70)
        print("  ANALISIS POR TRAZA")
        print("="*70 + "\n")

        for idx, run in enumerate(runs, 1):
            # Información de la traza
            run_name = run.name or "sin_nombre"
            run_id = str(run.id)[:8]

            # Outputs del grafo completo
            outputs = run.outputs or {}

            # Extraer datos del final_response (output del Agente 3)
            final_response = outputs.get("final_response", {})
            score = 0
            classification = "desconocida"
            action = "unknown"
            reply = ""

            # Extraer del qualification (output del Agente 2)
            qualification = outputs.get("qualification", {})
            if qualification:
                score = qualification.get("score", 0)
                classification = qualification.get("classification", "desconocida")

            # Extraer del final_response (output del Agente 3)
            if final_response:
                action = final_response.get("action", "unknown")
                reply = final_response.get("message_to_lead", "")[:50]

            # Latencia
            if hasattr(run, 'end_time') and hasattr(run, 'start_time') and run.end_time and run.start_time:
                latency = (run.end_time - run.start_time).total_seconds()
            else:
                latency = 0.0

            # Tokens gastados
            tokens = outputs.get("tokens_used", 0)
            if tokens > 0:
                total_tokens += tokens

            total_latency += latency

            # Actualizar métricas
            scores.append(score)
            if classification in classifications:
                classifications[classification] += 1
            if action in actions:
                actions[action] += 1

            # Mostrar resumen de esta traza
            print(f"[TRAZA {idx}] {run_id}")
            print(f"  Mensaje: {reply}...")
            print(f"  Score: {score}/100 ({classification})")
            print(f"  Accion: {action}")
            print(f"  Tokens: {tokens}  |  Latencia: {latency:.2f}s")


            # Detectar errores
            if run.error:
                errors_found.append({
                    "run_id": run_id,
                    "error": str(run.error)[:100]
                })
                print(f"  [ERROR] {run.error}")

            print()

        # RESUMEN FINAL
        print("="*70)
        print("  RESUMEN EJECUTIVO")
        print("="*70 + "\n")

        if len(runs) > 0:
            avg_score = sum(scores) / len(scores)
            avg_latency = total_latency / len(runs)

            print(f"Total de ejecuciones: {len(runs)}")
            print(f"Score promedio: {avg_score:.1f}/100")
            print(f"Latencia promedio: {avg_latency:.2f}s")
            print(f"Tokens totales gastados: {total_tokens:,}")
            print()

        print("Clasificacion de leads:")
        for cls, count in classifications.items():
            pct = (count / len(runs) * 100) if runs else 0
            print(f"  - {cls}: {count} ({pct:.0f}%)")
        print()

        print("Acciones tomadas:")
        for act, count in actions.items():
            pct = (count / len(runs) * 100) if runs else 0
            print(f"  - {act}: {count} ({pct:.0f}%)")
        print()

        # Ahora extraer métricas de los agentes (ls_run_depth == 1)
        agent_name_mapping = {
            "agent1": "agent1_reception",
            "agent2": "agent2_qualification",
            "agent3": "agent3_decision",
        }

        for agent_run in all_runs:
            depth = agent_run.metadata.get("ls_run_depth", -1) if agent_run.metadata else -1
            if depth == 1:  # Nodos de los agentes
                node_name = agent_run.metadata.get("langgraph_node", "unknown") if agent_run.metadata else "unknown"
                agent_name = agent_name_mapping.get(node_name, node_name)

                if agent_name in agent_metrics:
                    # Latencia
                    if hasattr(agent_run, 'end_time') and hasattr(agent_run, 'start_time') and agent_run.end_time and agent_run.start_time:
                        agent_latency = (agent_run.end_time - agent_run.start_time).total_seconds()
                    else:
                        agent_latency = 0.0

                    # Tokens del output del agente
                    agent_tokens = 0
                    if agent_run.outputs and isinstance(agent_run.outputs, dict):
                        agent_tokens = agent_run.outputs.get("tokens_used", 0)

                    agent_metrics[agent_name]["calls"] += 1
                    agent_metrics[agent_name]["tokens"] += agent_tokens
                    agent_metrics[agent_name]["latency"] += agent_latency

        print("Metricas por agente:")
        for agent, metrics in agent_metrics.items():
            if metrics["calls"] > 0:
                avg_tokens = metrics["tokens"] / metrics["calls"]
                avg_lat = metrics["latency"] / metrics["calls"]
                print(f"  - {agent}:")
                print(f"      Llamadas: {metrics['calls']}")
                print(f"      Tokens totales: {metrics['tokens']:,}")
                print(f"      Tokens promedio/llamada: {avg_tokens:.0f}")
                print(f"      Latencia promedio: {avg_lat:.2f}s")
        print()

        if errors_found:
            print(f"Errores detectados: {len(errors_found)}")
            for err in errors_found[:5]:  # Mostrar primeros 5
                print(f"  - [{err['run_id']}] {err['error']}")
            print()

        print("="*70)
        print("  RECOMENDACIONES")
        print("="*70 + "\n")

        # Generar recomendaciones basadas en métricas
        recommendations = []

        if avg_score < 40:
            recommendations.append("ATENCIÓN: Score promedio bajo (<40). Revisar prompts del Agente 2 (calificación).")

        agent2_metrics = agent_metrics.get("agent2_qualification", {})
        if agent2_metrics["tokens"] > 0:
            agent2_avg = agent2_metrics["tokens"] / max(agent2_metrics["calls"], 1)
            if agent2_avg > 2000:
                recommendations.append(f"Agente 2 gasta {agent2_avg:.0f} tokens/llamada — muy alto. Considerar prompt más conciso.")

        if classifications["tibio"] > classifications["caliente"]:
            recommendations.append("Pocos leads calientes. Revisar criterios de puntuación (Agente 2 es muy estricto).")

        if total_latency / max(len(runs), 1) > 10:
            recommendations.append("Latencia alta (>10s promedio). Posible: modelo lento, retry loops, o network.")

        if not recommendations:
            recommendations.append("Sistema funcionando normalmente. Continuar monitoreando.")

        for rec in recommendations:
            print(f"• {rec}\n")

        print("="*70)
        print("Para ver detalles en vivo, abre:")
        print(f"https://smith.langchain.com/projects/p/{project}")
        print("="*70 + "\n")

    except Exception as e:
        print(f"[ERROR] {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    analyze_traces()

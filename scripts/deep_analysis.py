"""
Analisis profundo de trazas con enfoque en problemas de prompts.
"""

import os
import json
import sys
from dotenv import load_dotenv

# Resolver encoding en Windows
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

load_dotenv()

from langsmith import Client

client = Client(api_key=os.getenv("LANGCHAIN_API_KEY"))
project = os.getenv("LANGCHAIN_PROJECT")

all_runs = list(client.list_runs(project_name=project, limit=100))
root_runs = [r for r in all_runs if r.metadata and r.metadata.get("ls_run_depth") == 0]

print("\n" + "="*70)
print("  ANALISIS PROFUNDO - PROBLEMAS DE PROMPTS")
print("="*70 + "\n")

print(f"Ejecuciones encontradas: {len(root_runs)}\n")

for idx, run in enumerate(root_runs, 1):
    print("="*70)
    print(f"EJECUCION {idx}")
    print("="*70)

    outputs = run.outputs or {}
    inputs = run.inputs or {}

    # Input
    msg = inputs.get("current_message", "")
    print(f"\nINPUT (Mensaje del lead):")
    print(f"  '{msg}'\n")

    # Agente 2 (Calificacion)
    qual = outputs.get("qualification", {})
    score = qual.get('score', 0)
    classification = qual.get('classification', 'unknown')
    lead_profile = qual.get('lead_profile', {})

    print(f"AGENTE 2 (Calificacion):")
    print(f"  Score: {score}/100")
    print(f"  Classification: {classification}")
    print(f"  Lead Profile (extraccion):")
    for k, v in lead_profile.items():
        print(f"    - {k}: {v}")

    # Agente 3 (Decision)
    final = outputs.get("final_response", {})
    print(f"\nAGENTE 3 (Decision):")
    print(f"  Action: {final.get('action')}")
    msg_to_lead = final.get('message_to_lead', '')
    if msg_to_lead:
        print(f"  Message to Lead: {msg_to_lead[:80]}...")
    else:
        print(f"  Message to Lead: (vacio)")

    advisor_summary = final.get('advisor_summary', '')
    if advisor_summary:
        # Limpiar caracteres especiales para evitar encoding issues en Windows
        cleaned = advisor_summary.encode('utf-8', errors='ignore').decode('utf-8')
        print(f"  Advisor Summary: {cleaned[:80]}...")
    else:
        print(f"  Advisor Summary: (vacio)")

    # Analisis y problemas
    print(f"\n[DIAGNOSTICO]")

    problems = []

    # Problema 1: Score bajo
    if score < 30:
        problems.append({
            "severity": "CRITICO",
            "issue": f"Score muy bajo: {score}/100",
            "cause": "Agente 2 es demasiado estricto en la evaluacion",
            "symptoms": [
                "- Lead no extrae datos correctamente",
                "- Criteria de puntuacion no calibrados",
                "- Prompt del Agente 2 ignora informacion importante",
            ],
            "fix": "Revisar prompts/agent2_es.txt - bajar los umbrales de scoring"
        })

    elif score < 50:
        problems.append({
            "severity": "ALTO",
            "issue": f"Score bajo: {score}/100",
            "cause": "Agente 2 subestima el potencial del lead",
            "symptoms": [
                "- Lead va a 'nurturing' en lugar de 'notify_advisor'",
                "- Oportunidades perdidas",
            ],
            "fix": "Ajustar criterios de calificacion en Agente 2"
        })

    # Problema 2: Profile vacio
    profile_empty = not lead_profile or all(v is None or v == "" for v in lead_profile.values())
    if profile_empty:
        problems.append({
            "severity": "CRITICO",
            "issue": "Lead profile VACIO - no se extrajo informacion",
            "cause": "Agente 2 falla al parsear el mensaje",
            "symptoms": [
                "- JSON parsing fallido",
                "- Prompt no genera estructura esperada",
                "- Falta context en el mensaje del lead",
            ],
            "fix": "Revisar el prompt del Agente 2 y el parsing de JSON"
        })

    # Problema 3: Action inconsistente
    action = final.get('action')
    if action == "save_history" and score >= 50:
        problems.append({
            "severity": "MEDIO",
            "issue": f"Inconsistencia: score={score} pero action={action}",
            "cause": "Logica de decision del Agente 3 incorrecta",
            "symptoms": [
                "- Lead merecia notify_advisor pero se guardo como historico",
                "- Decisor no respeta el score del Agente 2",
            ],
            "fix": "Revisar logica en Agente 3: prompts/agent3_es.txt"
        })

    # Problema 4: Tokens altos
    tokens = outputs.get("tokens_used", 0)
    if tokens > 5000:
        problems.append({
            "severity": "BAJO",
            "issue": f"Tokens muy altos: {tokens}",
            "cause": "Prompts demasiado largos o verbose",
            "symptoms": [
                "- Latencia alta",
                "- Costo innecesario",
            ],
            "fix": "Acortar prompts - reducir ejemplos o contexto"
        })

    if not problems:
        print("  [OK] Sin problemas detectados")
    else:
        for p in problems:
            print(f"\n  [{p['severity']}] {p['issue']}")
            print(f"    Causa: {p['cause']}")
            print(f"    Sintomas:")
            for s in p['symptoms']:
                print(f"      {s}")
            print(f"    Solucion: {p['fix']}")

    print()

print("="*70)
print("  RECOMENDACIONES GLOBALES")
print("="*70 + "\n")

# Estadisticas globales
scores = []
actions_count = {"save_history": 0, "nurturing": 0, "notify_advisor": 0}

for run in root_runs:
    outputs = run.outputs or {}
    qual = outputs.get("qualification", {})
    scores.append(qual.get('score', 0))

    outputs = run.outputs or {}
    final = outputs.get("final_response", {})
    action = final.get('action', 'unknown')
    if action in actions_count:
        actions_count[action] += 1

if scores:
    avg_score = sum(scores) / len(scores)
    print(f"Score promedio: {avg_score:.1f}/100")

    if avg_score < 40:
        print("\n[ALERTA] PROBLEMA PRINCIPAL:")
        print("   Los agentes NO estan calificando correctamente los leads.")
        print("   Accion recomendada:")
        print("   1. Revisar TODOS los prompts (agent1, agent2, agent3)")
        print("   2. Especialmente Agent2 - su scoring es muy conservador")
        print("   3. Hacer test con leads reales y evaluar manualmente")
        print("   4. Ajustar criterios hasta que los scores sean realistas")

print(f"\nDistribucion de acciones: {actions_count}")

if actions_count["notify_advisor"] == 0:
    print("\n[ADVERTENCIA] Ningun lead llego a 'notify_advisor'")
    print("   -> Los asesores no estan siendo notificados")
    print("   -> Revisar criterios de score en Agente 2")

print()

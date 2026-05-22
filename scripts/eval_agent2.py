"""
scripts/eval_agent2.py

Mide la exactitud de clasificación de Agent2 contra el dataset dorado.
Llama a Agent2 DIRECTAMENTE (no al grafo completo) para aislar el scoring:
así medimos al calificador, sin la varianza de la extracción de Agent1.

Evaluators:
  - acierto_banda: la clasificación coincide con la esperada.
  - no_falso_caliente: NUNCA marcar caliente algo que no lo es (el peor error de negocio).

Uso:
    AGENT2_MODEL=gpt-4o-mini  python scripts/eval_agent2.py        (iterar barato)
    AGENT2_MODEL=gpt-4o       python scripts/eval_agent2.py        (validación final)
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()
os.environ.setdefault("AGENT2_MODEL", "gpt-4o-mini")

from langsmith import Client, evaluate

from core.agents.agent2_qualification import agent2_node
from core.utils.config_loader import load_agency_config

DATASET = "anabasis-leads-calificacion-v1"
_CONFIG = load_agency_config("test_agency")


def target(inputs: dict) -> dict:
    """Construye el state mínimo y llama a Agent2 directamente."""
    state = {
        "agency_config": _CONFIG,
        "lead_data": inputs.get("lead_data", {}),
        "messages": inputs.get("messages", []),
        "tokens_used": 0,
    }
    out = agent2_node(state)
    q = out.get("qualification", {})
    return {"clasificacion": q.get("classification"), "score": q.get("score")}


def acierto_banda(outputs: dict, reference_outputs: dict) -> bool:
    return outputs.get("clasificacion") == reference_outputs.get("clasificacion_esperada")


def no_falso_caliente(outputs: dict, reference_outputs: dict) -> bool:
    """True = OK. False = marcó caliente algo que NO era caliente (quema al asesor)."""
    real = outputs.get("clasificacion")
    esperado = reference_outputs.get("clasificacion_esperada")
    return not (real == "caliente" and esperado != "caliente")


def accion_no_falso_caliente(outputs: dict, reference_outputs: dict) -> bool:
    """
    El de verdad importante: la ACCIÓN la decide el SCORE (agent3: score>=70 →
    notify_advisor). Mide si el score haría notificar al asesor un lead que NO
    es caliente, sin importar qué diga la clasificación. Captura el falso-caliente
    "escondido" (score 70 + clasificación tibio).
    """
    score = outputs.get("score") or 0
    esperado = reference_outputs.get("clasificacion_esperada")
    notificaria = score >= 70
    return not (notificaria and esperado != "caliente")


def main():
    modelo = os.getenv("AGENT2_MODEL", "gpt-4o-mini")
    results = evaluate(
        target,
        data=DATASET,
        evaluators=[acierto_banda, no_falso_caliente, accion_no_falso_caliente],
        experiment_prefix=f"agent2-{modelo}",
        client=Client(),
    )
    print(f"\nExperimento enviado (modelo Agent2 = {modelo}).")
    print("Ver con list_experiments o en LangSmith.")
    return results


if __name__ == "__main__":
    main()

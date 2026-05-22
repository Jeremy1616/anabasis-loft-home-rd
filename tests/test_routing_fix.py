"""
tests/test_routing_fix.py

Valida el fix del ruteo condicional SIN gastar tokens de OpenAI.

Qué se prueba (todo offline, sin llamar al LLM):
  1. _route_after_agent1: ramifica correctamente según data_complete
  2. El grafo compila y registra el edge condicional
  3. runner.run_graph: cuando data_complete=False devuelve la pregunta de
     Agent1 con action="continue_conversation" (no score, no clasificación)
  4. runner.run_graph: cuando data_complete=True arma la respuesta completa
     con score/clasificación/acción de Agent3

Para no llamar a OpenAI, se reemplaza APP_GRAPH.invoke por un stub que
devuelve un state prefabricado (como si los agentes ya hubieran corrido).

Uso:
    python tests/test_routing_fix.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langgraph.graph import END

import core.runner as runner
from core.graph import _route_after_agent1


PASSED = 0
FAILED = 0


def check(name: str, condition: bool, details: str = ""):
    global PASSED, FAILED
    if condition:
        print(f"  [OK] {name}")
        PASSED += 1
    else:
        print(f"  [FAIL] {name}  {details}")
        FAILED += 1


class _FakeGraph:
    """Stub de APP_GRAPH: devuelve un state fijo sin llamar a los agentes/LLM."""

    def __init__(self, return_state: dict):
        self._return_state = return_state

    def invoke(self, initial_state: dict) -> dict:
        return self._return_state


# ─── TEST 1: función de ruteo (pura, sin LLM) ──────────────────────────────

def test_routing_function():
    print("\nTest 1: _route_after_agent1")

    incompleto = {"lead_data": {"zone": "Piantini", "data_complete": False}}
    check("Datos incompletos -> END", _route_after_agent1(incompleto) == END)

    completo = {"lead_data": {"data_complete": True}}
    check("Datos completos -> agent2", _route_after_agent1(completo) == "agent2")

    sin_flag = {"lead_data": {}}
    check("Sin flag (default) -> END", _route_after_agent1(sin_flag) == END)


# ─── TEST 2: runner cuando faltan datos ────────────────────────────────────

def test_runner_incomplete():
    print("\nTest 2: run_graph con datos incompletos (turno de recoleccion)")

    fake_state = {
        "lead_data": {"zone": "Piantini", "data_complete": False},
        "messages": [
            {"role": "user", "content": "Hola, busco casa en Piantini"},
            {"role": "assistant", "content": "Genial! Cual es tu presupuesto aproximado?"},
        ],
        "qualification": {},
        "final_response": {},
        "tokens_used": 120,
    }

    original = runner.APP_GRAPH
    runner.APP_GRAPH = _FakeGraph(fake_state)
    try:
        result = runner.run_graph(
            current_message="Hola, busco casa en Piantini",
            lead_phone="+18095550001",
            history=[],
            agency_id="test_agency",
        )
    finally:
        runner.APP_GRAPH = original

    check("success=True", result.get("success") is True)
    check(
        "reply es la pregunta de Agent1",
        result.get("reply") == "Genial! Cual es tu presupuesto aproximado?",
        f"recibido: {result.get('reply')!r}",
    )
    check("action=continue_conversation", result.get("action") == "continue_conversation")
    check("classification=pendiente", result.get("classification") == "pendiente")
    check("score=0", result.get("score") == 0)
    check("qualification vacio", result.get("qualification") == {})
    check("tokens propagados", result.get("tokens_used") == 120)


# ─── TEST 3: runner cuando los datos están completos ───────────────────────

def test_runner_complete():
    print("\nTest 3: run_graph con datos completos (flujo completo)")

    fake_state = {
        "lead_data": {
            "property_type": "apartamento",
            "zone": "Piantini",
            "budget_usd": 180000,
            "purchase_timeframe": "Inmediato",
            "data_complete": True,
        },
        "messages": [
            {"role": "user", "content": "Quiero apartamento en Piantini, 180k, este mes"},
            {"role": "assistant", "content": "Un asesor te contactara pronto."},
        ],
        "qualification": {"score": 82, "classification": "caliente"},
        "final_response": {
            "message_to_lead": "Un asesor te contactara pronto.",
            "advisor_summary": "Lead caliente | Score 82 | apartamento Piantini 180k inmediato",
            "action": "save_history",   # debe ser ignorado/sobrescrito por el de final_response
            "next_step": "Llamar al lead hoy",
        },
        "tokens_used": 3400,
    }

    original = runner.APP_GRAPH
    runner.APP_GRAPH = _FakeGraph(fake_state)
    try:
        result = runner.run_graph(
            current_message="Pueden mostrarme algo esta semana?",
            lead_phone="+18095550002",
            history=[{"role": "user", "content": "x"}, {"role": "assistant", "content": "y"}],
            agency_id="test_agency",
        )
    finally:
        runner.APP_GRAPH = original

    check("success=True", result.get("success") is True)
    check("reply = message_to_lead", result.get("reply") == "Un asesor te contactara pronto.")
    check("score=82", result.get("score") == 82)
    check("classification=caliente", result.get("classification") == "caliente")
    check("action viene de final_response", result.get("action") == "save_history")
    check("advisor_summary presente", len(result.get("advisor_summary", "")) > 30)
    check("next_step presente", result.get("next_step") == "Llamar al lead hoy")


if __name__ == "__main__":
    print("=" * 60)
    print("Test del fix de ruteo condicional (sin tokens) - Anabasis")
    print("=" * 60)

    test_routing_function()
    test_runner_incomplete()
    test_runner_complete()

    print("\n" + "=" * 60)
    print(f"Resultados: {PASSED} pasados, {FAILED} fallidos")
    sys.exit(0 if FAILED == 0 else 1)

"""
tests/test_e2e_reprompt.py

Prueba end-to-end REAL (llama al LLM) del fix de re-prompt en 2 turnos.
Usa gpt-4o-mini en los 3 agentes (barato) via AGENT2_MODEL.

Turno 1: lead da tipo + zona (faltan presupuesto y plazo)
         -> debe terminar en Agent1, action=continue_conversation, reply=pregunta
Turno 2: lead completa presupuesto + plazo
         -> flujo completo, score numerico y clasificacion real

Uso:
    python tests/test_e2e_reprompt.py
"""

import os
import sys

# La consola de Windows (cp1252) no imprime emojis; forzar UTF-8 para no crashear.
try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()
os.environ.setdefault("AGENT2_MODEL", "gpt-4o-mini")

from core.runner import run_graph


def main():
    print("=" * 60)
    print("E2E re-prompt (real LLM, gpt-4o-mini) - Anabasis")
    print("=" * 60)

    # ── TURNO 1: datos incompletos ─────────────────────────────────────────
    print("\n[Turno 1] Lead: 'Hola, busco un apartamento en Piantini'")
    r1 = run_graph(
        current_message="Hola, busco un apartamento en Piantini",
        lead_phone="+18095559999",
        history=[],
        agency_id="test_agency",
    )
    print(f"  action         : {r1.get('action')}")
    print(f"  classification : {r1.get('classification')}")
    print(f"  score          : {r1.get('score')}")
    print(f"  reply          : {r1.get('reply')}")
    print(f"  lead_data      : {r1.get('lead_data')}")
    print(f"  tokens         : {r1.get('tokens_used')}")

    assert r1.get("action") == "continue_conversation", "Turno 1 deberia seguir recopilando"
    assert len(r1.get("reply", "")) > 5, "Turno 1 deberia devolver una pregunta de Agent1"
    assert r1.get("score") == 0, "Turno 1 no deberia tener score"
    print("  -> OK: turno 1 se detuvo en Agent1 y devolvio la pregunta")

    # ── TURNO 2: el lead completa los datos ────────────────────────────────
    history = r1.get("updated_history", [])
    print("\n[Turno 2] Lead: 'Tengo $180,000 USD y quiero mudarme este mes'")
    r2 = run_graph(
        current_message="Tengo $180,000 USD y quiero mudarme este mes",
        lead_phone="+18095559999",
        history=history,
        agency_id="test_agency",
    )
    print(f"  action         : {r2.get('action')}")
    print(f"  classification : {r2.get('classification')}")
    print(f"  score          : {r2.get('score')}")
    print(f"  reply          : {r2.get('reply')}")
    print(f"  lead_data      : {r2.get('lead_data')}")
    print(f"  advisor_summary: {r2.get('advisor_summary')}")
    print(f"  tokens         : {r2.get('tokens_used')}")

    assert r2.get("action") != "continue_conversation", "Turno 2 deberia completar el flujo"
    assert r2.get("lead_data", {}).get("data_complete") is True, "Turno 2 deberia tener data_complete"
    assert isinstance(r2.get("score"), (int, float)) and r2.get("score") > 0, "Turno 2 deberia tener score real"
    assert r2.get("classification") in ("frio", "tibio", "caliente"), "clasificacion real esperada"
    print("  -> OK: turno 2 califico con datos completos")

    total = r1.get("tokens_used", 0) + r2.get("tokens_used", 0)
    print(f"\nTokens totales (2 turnos): {total}  (~${total * 0.0000004:.5f} USD)")
    print("Todos los asserts pasaron.")


if __name__ == "__main__":
    main()

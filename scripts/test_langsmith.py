"""
scripts/test_langsmith.py

Test rápido para verificar que LangSmith captura trazas correctamente.
Ejecutar con: python scripts/test_langsmith.py
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()

if not os.getenv("OPENAI_API_KEY"):
    print("[ERROR] OPENAI_API_KEY no configurada en .env")
    sys.exit(1)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.runner import run_graph

def test_langsmith():
    """Envía un mensaje de prueba y verifica que se capture en LangSmith."""

    print("\n" + "="*60)
    print("  TEST LANGSMITH — Captura de trazas")
    print("="*60)

    # Mensaje de prueba en español
    test_message = "Hola, estoy buscando una casa en Santo Domingo Este con presupuesto de $150,000"

    print(f"\n[TEST] Mensaje de prueba: {test_message}")
    print("\n[ESPERANDO] Procesando con agentes (esto genera una traza en LangSmith)...\n")

    try:
        result = run_graph(
            current_message=test_message,
            lead_phone="+1-555-0001",
            history=[],
            lead_id=None,
            agency_id="test_agency"
        )

        if result.get("success"):
            print("[OK] Grafo ejecutado correctamente\n")

            # Mostrar resultado
            print(f"[RESPUESTA] {result.get('reply', '(vacío)')}\n")
            print(f"[SCORE] {result.get('score')}/100")
            print(f"[CLASIFICACION] {result.get('classification')}")
            print(f"[ACCION] {result.get('action')}\n")

            tokens = result.get("tokens_used", 0)
            print(f"[TOKENS] {tokens} gastados")

            print("\n" + "="*60)
            print("  VERIFICAR EN LANGSMITH:")
            print("="*60)
            print("\n1. Abre: https://smith.langchain.com/projects/p/anabasis-loft-home-rd-dev")
            print("2. Click en la pestaña 'Rastreo'")
            print("3. Deberias ver UNA traza nueva con 3 sub-nodos:")
            print("   - agent1_reception (Agente 1)")
            print("   - agent2_qualification (Agente 2)")
            print("   - agent3_decision (Agente 3)")
            print("\n4. Haz click en cada sub-nodo para ver tokens gastados por agente")
            print("\n" + "="*60)

        else:
            print(f"❌ ERROR: {result.get('error', 'Error desconocido')}")
            sys.exit(1)

    except Exception as e:
        print(f"❌ EXCEPTION: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    test_langsmith()

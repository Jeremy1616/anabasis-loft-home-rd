"""
scripts/interactive_agent.py

Chat interactivo con los agentes Anabasis.
Prueba los 3 agentes en conversaciones reales manteniendo histórico.

Uso:
    python scripts/interactive_agent.py

Comandos especiales:
    /agencia [nombre]    - Cambiar agencia (default: test_agency)
    /reset               - Limpiar histórico
    /score               - Ver score y clasificación actual
    /salir               - Terminar sesión
"""

import os
import sys
from dotenv import load_dotenv
from datetime import datetime

load_dotenv()

if not os.getenv("OPENAI_API_KEY"):
    print("[ERROR] OPENAI_API_KEY no encontrada en .env")
    sys.exit(1)

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.runner import run_graph
from core.utils.config_loader import load_agency_config


def format_output(result: dict) -> str:
    """Formatea el resultado de run_graph de forma legible."""
    lines = []

    # Respuesta al lead
    reply = result.get("reply", "")
    if reply:
        lines.append("\n📱 RESPUESTA AL LEAD:")
        lines.append(f"   {reply}\n")

    # Análisis de agentes
    qual = result.get("qualification", {})
    lead_profile = qual.get("lead_profile", {})

    if lead_profile:
        lines.append("📊 ANÁLISIS:")
        if lead_profile.get("property_type"):
            lines.append(f"   • Propiedad: {lead_profile['property_type']}")
        if lead_profile.get("zone"):
            lines.append(f"   • Zona: {lead_profile['zone']}")
        if lead_profile.get("budget"):
            lines.append(f"   • Presupuesto: {lead_profile['budget']}")
        if lead_profile.get("timeframe"):
            lines.append(f"   • Plazo: {lead_profile['timeframe']}")
        lines.append("")

    # Score y acción
    score = result.get("score", 0)
    classification = result.get("classification", "desconocida")
    action = result.get("action", "unknown")

    lines.append(f"🎯 PUNTUACIÓN: {score}/100 ({classification})")

    # Interpretación de acción
    action_labels = {
        "save_history": "💾 Guardar en histórico (lead frío)",
        "nurturing": "🌱 Enviar contenido educativo",
        "notify_advisor": "🔔 NOTIFICAR ASESOR (lead caliente)",
    }
    lines.append(f"✉️  ACCIÓN: {action_labels.get(action, action)}")

    if action == "notify_advisor":
        summary = result.get("advisor_summary", "")
        if summary:
            lines.append(f"\n📋 RESUMEN PARA ASESOR:")
            lines.append(f"   {summary}\n")

    # Tokens
    tokens = result.get("tokens_used", 0)
    if tokens > 0:
        lines.append(f"\n⚡ Tokens usados: {tokens}")

    return "\n".join(lines)


def main():
    print("╔════════════════════════════════════════════════════════════╗")
    print("║  CHAT INTERACTIVO — Agentes Anabasis                       ║")
    print("║  (escribe /ayuda para comandos)                            ║")
    print("╚════════════════════════════════════════════════════════════╝\n")

    agency_id = "test_agency"
    history = []
    lead_phone = "+1-555-0000"
    lead_id = None

    # Verificar que la agencia existe
    try:
        load_agency_config(agency_id)
    except Exception as e:
        print(f"[ERROR] No se pudo cargar la agencia '{agency_id}': {e}")
        sys.exit(1)

    print(f"Agencia: {agency_id}")
    print(f"Teléfono del lead: {lead_phone}")
    print("\nEscribe un mensaje para hablar con los agentes:\n")

    total_tokens = 0
    session_start = datetime.now()

    while True:
        try:
            user_input = input("Tú: ").strip()
        except (KeyboardInterrupt, EOFError):
            print("\n\n[Sesión terminada]")
            break

        if not user_input:
            continue

        # Comandos especiales
        if user_input.lower() == "/salir":
            print(f"\n[Sesión finalizada — Tokens totales: {total_tokens}]")
            break

        if user_input.lower() == "/ayuda":
            print("""
Comandos disponibles:
  /agencia [nombre]    - Cambiar agencia
  /reset               - Limpiar histórico (como nuevo lead)
  /score               - Ver puntuación actual
  /tokens              - Ver tokens usados en sesión
  /salir               - Terminar chat
            """)
            continue

        if user_input.lower() == "/reset":
            history = []
            lead_id = None
            print("[✓ Histórico limpiado — nuevo lead]\n")
            continue

        if user_input.lower() == "/score":
            if not history:
                print("[Sin histórico aún]\n")
                continue
            # Ejecutar sin mensaje nuevo para ver score actual
            result = run_graph(
                current_message="",
                lead_phone=lead_phone,
                history=history,
                lead_id=lead_id,
                agency_id=agency_id,
            )
            print(f"\nScore actual: {result.get('score')}/100")
            print(f"Clasificación: {result.get('classification')}\n")
            continue

        if user_input.lower() == "/tokens":
            print(f"\nTokens usados en sesión: {total_tokens}\n")
            continue

        if user_input.lower().startswith("/agencia "):
            new_agency = user_input.split(" ", 1)[1].strip()
            try:
                load_agency_config(new_agency)
                agency_id = new_agency
                print(f"[✓ Agencia cambiada a: {agency_id}]\n")
            except Exception as e:
                print(f"[ERROR] No se pudo cargar agencia '{new_agency}': {e}\n")
            continue

        # Procesar mensaje normal
        print(f"\n[Procesando con agentes...]")

        try:
            result = run_graph(
                current_message=user_input,
                lead_phone=lead_phone,
                history=history,
                lead_id=lead_id,
                agency_id=agency_id,
            )

            if result.get("success"):
                # Actualizar histórico local
                history = result.get("updated_history", history)
                lead_id = result.get("lead_data", {}).get("id", lead_id)
                total_tokens += result.get("tokens_used", 0)

                # Mostrar respuesta formateada
                output = format_output(result)
                print(output)
            else:
                print(f"\n[ERROR] {result.get('error', 'Error desconocido')}")

        except Exception as e:
            print(f"\n[ERROR] {str(e)}")

        print()


if __name__ == "__main__":
    main()

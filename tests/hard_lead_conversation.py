"""
tests/hard_lead_conversation.py

Corre UNA conversación DIFÍCIL contra el grafo, turno a turno, acumulando historial.
Genera trazas en LangSmith (LANGCHAIN_TRACING_V2=true en .env).

Por qué es difícil (para estresar al sistema a propósito):
  - Presupuesto en PESOS dominicanos (RD$), no en USD → el extractor regex (USD) no lo agarra.
  - Zona FUERA del catálogo (Los Cacicazgos) → el extractor (que matchea catálogo) no la agarra.
  - Urgencia contradictoria ("no tengo apuro... pero si aparece algo bueno lo cierro ya").
  - Objeción de precio + desconfianza.
  - Mensajes cortos, algo secos, info a cuentagotas.
  - Cambia de opinión sobre el tipo de propiedad a mitad de camino.

Esto prueba: extracción (pesos/zona no-catálogo), flujo (¿loop infinito?), y calibración del score.

Uso:
    python tests/hard_lead_conversation.py
"""

import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()
os.environ.setdefault("AGENT2_MODEL", "gpt-4o-mini")

from core.runner import run_graph

LEAD_PHONE = "+18099990007"   # distintivo para encontrar las trazas

# Guion del lead difícil (turno a turno)
TURNOS_LEAD = [
    "buenas, vi un anuncio de ustedes y quiero info",
    "algo en Los Cacicazgos, casa o apartamento no sé todavía",
    "mira mi presupuesto es como RD$ 9 millones, eso cuánto es en dólares?",
    "no tengo apuro la verdad, pero si aparece algo bueno lo cierro ya mismo",
    "el precio me parece alto para la zona, ustedes inflan los precios?",
    "ok mejor un apartamento entonces, y necesito mudarme antes de que empiece la escuela en agosto",
]


def main():
    print("=" * 70)
    print("Conversación DIFÍCIL contra el grafo (genera trazas en LangSmith)")
    print(f"Lead phone: {LEAD_PHONE}")
    print("=" * 70)

    history = []
    lead_data = {}   # round-trip como hará n8n: persistir entre turnos
    total_tokens = 0

    for i, msg in enumerate(TURNOS_LEAD, start=1):
        print(f"\n────────── TURNO {i} ──────────")
        print(f"LEAD: {msg}")
        r = run_graph(
            current_message=msg,
            lead_phone=LEAD_PHONE,
            history=history,
            lead_data=lead_data,
            agency_id="test_agency",
        )
        total_tokens += r.get("tokens_used", 0)
        print(f"SOFÍA: {r.get('reply')}")
        print(f"   [action={r.get('action')} | class={r.get('classification')} | score={r.get('score')}]")
        print(f"   [lead_data={r.get('lead_data')}]")
        if r.get("action") not in ("continue_conversation",):
            print(f"   [advisor_summary={r.get('advisor_summary')!r}]")
        history = r.get("updated_history", history)
        lead_data = r.get("lead_data", lead_data)

    print("\n" + "=" * 70)
    print(f"Tokens totales: {total_tokens}  (~${total_tokens * 0.0000004:.5f} USD con mini)")
    print("Trazas enviadas a LangSmith: proyecto anabasis-loft-home-rd-dev")


if __name__ == "__main__":
    main()

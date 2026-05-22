"""
core/state.py

Define el GraphState — estado compartido entre los 3 agentes del sistema.

REGLA INVIOLABLE: cada nodo debe retornar {**state, "campo": valor}.
Sin el spread, LangGraph pierde campos del state y el sistema crashea
silenciosamente (a veces solo en producción con conversaciones largas).

NOTA DE DISEÑO (DEV vs PRODUCCIÓN):
  - En producción, runner.py llena TODOS los campos antes de invocar el grafo.
  - En LangGraph Studio (Chat mode), solo llega "messages". El resto se
    inicializa con defaults en agent1_node (ver _init_defaults_for_studio).
  - La separación _RequiredState / GraphState hace que Studio solo exija
    "messages" como input obligatorio, habilitando el tab Chat.
  - TODO producción: si se quiere forzar validación estricta en producción,
    revertir a una sola clase TypedDict con total=True.
"""

from typing import TypedDict, List, Dict, Any, Optional, Annotated
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class _RequiredState(TypedDict):
    """Campos que Studio necesita para habilitar Chat mode."""
    messages: Annotated[List[BaseMessage], add_messages]


class GraphState(_RequiredState, total=False):
    """
    Estado completo compartido entre los 3 agentes.

    Flujo de llenado:
      - Producción: runner.py llena todos los campos antes de invocar
      - Studio Chat: solo llega messages; agent1_node rellena el resto con defaults
      - Agente 1 (Recepción)    actualiza: messages, detected_language, lead_data
      - Agente 2 (Calificación) actualiza: qualification
      - Agente 3 (Decisión)     actualiza: final_response
      - run_graph() devuelve el resultado formateado a Modal -> n8n
    """

    # ── Entrada (lo que viene de n8n, ya sanitizado por security.py) ──────────
    current_message: str          # mensaje actual del lead
    lead_phone: str               # número en formato +18095551234
    lead_id: Optional[str]        # ID del lead en Airtable; None si es nuevo

    # ── Configuración de la agencia ───────────────────────────────────────────
    agency_config: Dict[str, Any]  # cargada desde config/agencies/{agency_id}.json

    # ── Output del Agente 1 ───────────────────────────────────────────────────
    detected_language: str         # 'es' o 'en' — detectado del mensaje, no del config
    lead_data: Dict[str, Any]      # datos extraídos del lead, crece turno a turno:
    #   {
    #     "property_type": str | None,
    #     "zone": str | None,
    #     "budget_usd": int | None,
    #     "purchase_timeframe": str | None,
    #     "data_complete": bool   <- True si los 4 anteriores están presentes
    #   }

    # ── Output del Agente 2 ───────────────────────────────────────────────────
    qualification: Dict[str, Any]  # JSON estructurado del calificador:
    #   {
    #     "score": 0-100,
    #     "classification": "caliente" | "tibio" | "frio",
    #     "objections": [...],
    #     "buying_signals": [...],
    #     "lead_profile": {...},
    #     "recommended_action": "notify_advisor" | "nurturing" | "save_history",
    #     "urgency_level": "alta" | "media" | "baja",
    #     "analysis_notes": "...",
    #     "score_breakdown": {"urgency", "budget_clarity",
    #                         "requirements_specificity", "engagement_signals"}
    #   }

    # ── Output del Agente 3 ───────────────────────────────────────────────────
    final_response: Dict[str, Any]  # decisión final:
    #   {
    #     "message_to_lead": "texto exacto a enviar por WhatsApp",
    #     "advisor_summary": "resumen para el asesor humano",
    #     "action": "notify_advisor" | "nurturing" | "save_history",
    #     "next_step": "descripción breve del siguiente paso"
    #   }

    # ── Control y telemetría ──────────────────────────────────────────────────
    conversation_turn: int          # número de turno actual (pares user/assistant)
    tokens_used: int                # acumulado de tokens usados en esta llamada
    error: Optional[str]            # mensaje de error si algo falló; None si todo OK

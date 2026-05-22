"""
core/runner.py

Función principal que ejecuta el grafo completo. Es lo que llama el
endpoint Modal después de autenticar y sanitizar el payload.

Inicializa el GraphState, ejecuta los 3 agentes en secuencia y devuelve
el resultado formateado para que n8n lo consuma directamente.
"""

from typing import List, Dict, Any
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage

from core.state import GraphState
from core.graph import APP_GRAPH
from core.utils.config_loader import load_agency_config
from core.utils.security import safe_error_response


def _dicts_to_messages(history: List[Dict[str, str]]) -> List[BaseMessage]:
    """Convierte el historial de n8n (dicts) a BaseMessage para el grafo."""
    result = []
    for msg in history or []:
        if msg.get("role") == "user":
            result.append(HumanMessage(content=msg.get("content", "")))
        else:
            result.append(AIMessage(content=msg.get("content", "")))
    return result


def _messages_to_dicts(messages) -> List[Dict[str, str]]:
    """Convierte BaseMessage de vuelta a dicts para que n8n los consuma.
    Acepta también dicts legacy (vienen de stubs de tests) para no crashear.
    """
    result = []
    for msg in messages or []:
        if isinstance(msg, dict):
            result.append({"role": msg.get("role", "assistant"), "content": msg.get("content", "")})
        else:
            role = "user" if isinstance(msg, HumanMessage) else "assistant"
            result.append({"role": role, "content": msg.content})
    return result


def run_graph(
    current_message: str,
    lead_phone: str,
    history: List[Dict[str, str]] = None,
    lead_id: str = None,
    agency_id: str = "loft_home_rd",
    lead_data: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """
    Ejecuta el grafo completo y retorna el resultado para n8n.

    Args:
        current_message: mensaje del lead (ya sanitizado por security.py)
        lead_phone: teléfono +18095551234 (ya sanitizado)
        history: lista de mensajes previos de la conversación
        lead_id: ID del lead en Airtable; None si es nuevo
        agency_id: identificador de la agencia (ya sanitizado)
        lead_data: datos ya capturados en turnos previos. OPCIONAL pero RECOMENDADO:
            n8n debe guardar el `lead_data` devuelto y reenviarlo en el siguiente
            turno. Así un dato capturado es "pegajoso" y no depende de que el LLM
            lo vuelva a extraer del historial cada turno. Si no se pasa, Agent1
            lo reconstruye desde el historial (funciona, pero con más variación).

    Returns:
        Dict con la estructura que n8n consume:
        {
            "success": bool,
            "reply": str,              # mensaje a enviar al lead
            "action": str,             # continue_conversation / notify_advisor / nurturing / save_history
            "advisor_summary": str,
            "next_step": str,
            "score": int,
            "classification": str,
            "lead_data": dict,
            "qualification": dict,
            "updated_history": list,
            "tokens_used": int
        }
    """
    # ── Cargar config de la agencia (config_loader ya valida path traversal) ──
    agency_config = load_agency_config(agency_id)

    # ── Construir el state inicial ────────────────────────────────────────────
    # n8n envía el historial como List[Dict]; lo convertimos a BaseMessage
    # para que sea compatible con el add_messages del GraphState.
    initial_state = GraphState(
        current_message=current_message,
        lead_phone=lead_phone,
        lead_id=lead_id,
        messages=_dicts_to_messages(history),
        agency_config=agency_config,
        detected_language="es",   # default; el Agente 1 lo actualiza
        lead_data=lead_data or {},  # datos previos (sticky) o vacío; Agent1 los completa
        qualification={},         # vacío; el Agente 2 lo llena
        final_response={},        # vacío; el Agente 3 lo llena
        conversation_turn=len(history or []) // 2,
        tokens_used=0,
        error=None,
    )

    # ── Ejecutar el grafo ─────────────────────────────────────────────────────
    try:
        result = APP_GRAPH.invoke(initial_state)
    except Exception as e:
        # safe_error_response loguea internamente y devuelve respuesta genérica
        # (nunca expone str(e) al cliente).
        return safe_error_response(e, lead_phone)

    lead_data = result.get("lead_data", {})
    messages = result.get("messages", [])
    final = result.get("final_response", {})

    # ── Caso A: el grafo terminó en Agent1 (sigue recopilando datos) ───────────
    # Si Agent3 no corrió, no hay final_response. La respuesta a enviar es la
    # pregunta (re-prompt) que Agent1 acaba de generar = último mensaje del
    # assistant. (Branch por final_response, no por data_complete: el guardarraíl
    # anti-loop puede mandar a calificar aun con datos incompletos.)
    if not final:
        last_reply = ""
        if messages:
            last = messages[-1]
            # Soporta BaseMessage (producción) y dict (stubs de tests)
            if isinstance(last, dict):
                if last.get("role") == "assistant":
                    last_reply = last.get("content", "")
            elif isinstance(last, AIMessage):
                last_reply = last.content

        return {
            "success": True,
            "reply": last_reply,
            "action": "continue_conversation",  # n8n solo reenvía reply y espera
            "advisor_summary": "",
            "next_step": "Esperando que el lead complete los datos faltantes",
            "score": 0,
            "classification": "pendiente",
            "lead_data": lead_data,
            "qualification": {},
            "updated_history": _messages_to_dicts(messages),
            "tokens_used": result.get("tokens_used", 0),
        }

    # ── Caso B: Agent3 corrió → flujo completo con calificación y decisión ────
    qual = result.get("qualification", {})

    return {
        "success": True,
        "reply": final.get("message_to_lead", ""),
        "action": final.get("action", "save_history"),
        "advisor_summary": final.get("advisor_summary", ""),
        "next_step": final.get("next_step", ""),
        "score": qual.get("score", 0),
        "classification": qual.get("classification", "frio"),
        "lead_data": lead_data,
        "qualification": qual,
        "updated_history": _messages_to_dicts(messages),
        "tokens_used": result.get("tokens_used", 0),
    }

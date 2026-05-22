"""
core/agents/agent3_decision.py

Agente 3 — Decisión y respuesta final.
Modelo: gpt-4o-mini (suficiente para redactar respuestas)
Responsabilidad: generar el mensaje al lead, el resumen para el asesor humano,
y confirmar la acción a tomar. Es la salida del sistema hacia el exterior.

Lo que NO hace: enviar a WhatsApp, escribir en Airtable, notificar al asesor.
Solo decide QUÉ decir y a quién. La ejecución la hace n8n.
"""

import json
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from core.state import GraphState
from core.utils.history_formatter import format_history_for_prompt
from core.utils.prompt_loader import load_prompt
from core.utils.extractors import parse_json_output


def agent3_node(state: GraphState) -> GraphState:
    """
    Genera la respuesta final al lead y el resumen al asesor.

    Lee del state:  messages, lead_data, qualification, agency_config, lead_phone
    Escribe al state: final_response (message_to_lead, advisor_summary, action,
                      next_step), tokens_used (incrementado)
    """
    config = state["agency_config"]
    qualification = state["qualification"]
    score = qualification.get("score", 0)
    classification = qualification.get("classification", "frio")

    # ── Construir prompt ──────────────────────────────────────────────────────
    history_text = format_history_for_prompt(state["messages"])

    system_prompt = load_prompt("agent3_es", {
        "AGENCY_NAME": config["agency_name"],
        "ASESOR_NAME": config.get("asesor_name", "el asesor"),
        "HISTORY": history_text,
        "LEAD_DATA_JSON": json.dumps(state["lead_data"], ensure_ascii=False, indent=2),
        "QUALIFICATION_JSON": json.dumps(qualification, ensure_ascii=False, indent=2),
        "LEAD_PHONE": state["lead_phone"],
        "CLASSIFICATION": classification,
        "SCORE": score,
    })

    # ── Llamar al modelo ──────────────────────────────────────────────────────
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.5,
        model_kwargs={"response_format": {"type": "json_object"}},
    )

    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content="Genera la respuesta final y el resumen."),
    ])

    # ── Parsear con fallback ──────────────────────────────────────────────────
    fallback = _build_fallback_response(state, classification, score)
    final_response = parse_json_output(response.content, fallback)

    # ── REGLA DETERMINÍSTICA: la acción la decide el score, no el LLM ─────────
    # Esto sobrescribe lo que diga el modelo. La acción es un trigger de negocio
    # (¿se notifica al asesor o no?) y debe ser predecible, no creativa.
    final_response["action"] = _determine_action(score)

    # ── Garantizar que SIEMPRE hay un mensaje al lead ─────────────────────────
    if not final_response.get("message_to_lead", "").strip():
        final_response["message_to_lead"] = fallback["message_to_lead"]

    # ── Telemetría de tokens ──────────────────────────────────────────────────
    tokens = response.response_metadata.get("token_usage", {}).get("total_tokens", 0)

    return {
        **state,
        "final_response": final_response,
        "tokens_used": state["tokens_used"] + tokens,
    }


def _determine_action(score: int) -> str:
    """
    Determina la acción según el score. Es DETERMINÍSTICA, no depende del LLM.

    Razón: una regla fija evita que un LLM creativo decida "nurturing"
    para un lead caliente y se pierda la oportunidad de venta.
    """
    if score >= 70:
        return "notify_advisor"
    elif score >= 40:
        return "nurturing"
    else:
        return "save_history"


def _build_fallback_response(state: GraphState, classification: str, score: int) -> dict:
    """
    Construye la respuesta de seguridad si el LLM falla.
    El sistema NUNCA debe quedarse sin algo que enviar al lead.
    """
    agency_name = state["agency_config"]["agency_name"]
    lead_phone = state["lead_phone"]

    # Mensaje genérico según clasificación (seguro, profesional, sin internos)
    if classification == "caliente":
        message = (
            f"¡Gracias por tu interés en {agency_name}! "
            f"Un asesor especializado se comunicará contigo muy pronto. "
            f"¿Tienes alguna preferencia de horario para hablar?"
        )
    elif classification == "tibio":
        message = (
            f"¡Gracias por escribirnos a {agency_name}! "
            f"Tenemos tus datos. En breve te compartiremos opciones que se ajusten a lo que buscas."
        )
    else:
        message = (
            f"¡Gracias por contactar a {agency_name}! "
            f"Guardamos tu información. Cuando estés listo para avanzar, escríbenos."
        )

    return {
        "message_to_lead": message,
        "advisor_summary": f"Lead {classification} | Score: {score}/100 | Número: {lead_phone}",
        "action": _determine_action(score),
        "next_step": "Revisar manualmente — respuesta de fallback",
    }

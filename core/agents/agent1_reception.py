"""
core/agents/agent1_reception.py

Agente 1 — Recepción.
Modelo: gpt-4o-mini (económico, suficiente para conversación + extracción)
Responsabilidad: conversar con el lead y EXTRAER los 4 datos clave
(property_type, zone, budget_usd, purchase_timeframe).

Decisión de arquitectura (2026-05-22): la EXTRACCIÓN la hace el LLM, no regex.
El regex era demasiado frágil para mensajes reales: no capturaba zonas fuera del
catálogo (ej. "Los Cacicazgos"), rompía presupuestos en pesos ("RD$ 9 millones" → 9000),
y leía mal la urgencia matizada. El LLM entiende todo eso. El LLM devuelve un JSON con
los datos extraídos + la respuesta al lead, en una sola llamada.

Lo que NO hace: calificar, decidir acciones, generar scores ni notificar. Eso es de los Agentes 2 y 3.
"""

import json
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage

from core.state import GraphState
from core.utils.history_formatter import format_history_for_prompt
from core.utils.prompt_loader import load_prompt
from core.utils.extractors import parse_json_output
from core.utils.config_loader import load_agency_config


def _init_defaults_for_studio(state: GraphState) -> GraphState:
    """
    Rellena campos faltantes con defaults para Studio Chat mode.

    En producción runner.py ya envía todo completo — esta función es un
    no-op en ese caso (todos los .get() encuentran sus valores).
    En Studio Chat, solo llega "messages"; el resto se inicializa aquí
    con test_agency y valores neutros para poder probar sin contexto.

    TODO producción: este bloque no afecta producción, pero si se quiere
    eliminarlo, revertir GraphState a total=True en state.py y asegurarse
    de que runner.py siempre llene todos los campos.
    """
    if state.get("agency_config"):
        return state  # producción: ya viene completo, no tocar nada

    # Studio Chat: derivar current_message del último HumanMessage
    human_msgs = [m for m in state["messages"] if isinstance(m, HumanMessage)]
    current_msg = human_msgs[-1].content if human_msgs else ""

    return {
        **state,
        "current_message": state.get("current_message") or current_msg,
        "lead_phone": state.get("lead_phone") or "+18090000000",
        "lead_id": state.get("lead_id"),
        "agency_config": load_agency_config("test_agency"),
        "detected_language": state.get("detected_language") or "es",
        "lead_data": state.get("lead_data") or {},
        "qualification": state.get("qualification") or {},
        "final_response": state.get("final_response") or {},
        "conversation_turn": state.get("conversation_turn") or max(0, len(human_msgs) - 1),
        "tokens_used": state.get("tokens_used") or 0,
        "error": state.get("error"),
    }


# Los 4 campos que definen data_complete
REQUIRED_FIELDS = ["property_type", "zone", "budget_usd", "purchase_timeframe"]

# Valores que se consideran "vacío" (el LLM puede devolver null, "", o el string "null")
_EMPTY = (None, "", "null", "None")


def detect_language(message: str) -> str:
    """
    Detecta el idioma del mensaje del lead.
    Simple pero efectivo: busca marcadores frecuentes del inglés.
    El idioma se detecta del MENSAJE, no del config de la agencia.
    """
    msg_lower = message.lower()
    english_markers = [
        "hello", "hi ", "good morning", "good afternoon",
        "looking for", "i want", "i need", "interested in",
        "apartment", "house", "property", "i'm",
    ]
    if any(marker in msg_lower for marker in english_markers):
        return "en"
    return "es"


def _coerce_budget(value):
    """
    Normaliza budget_usd a int. El LLM debería devolver un entero, pero a veces
    manda "150000", "USD 150,000" o "150k". Esto lo limpia sin romper si falla.
    Devuelve int o None.
    """
    if value in _EMPTY:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        digits = "".join(ch for ch in value if ch.isdigit())
        if digits:
            try:
                return int(digits)
            except ValueError:
                return None
    return None


def _merge_lead_data(prior: dict, extracted: dict) -> dict:
    """
    Combina los datos previos con lo recién extraído por el LLM.

    Regla: el dato extraído pisa al previo SOLO si no está vacío. Un valor ya
    capturado nunca se borra porque el LLM lo devuelva null en un turno posterior.
    Recalcula data_complete sobre el resultado.
    """
    merged = {k: v for k, v in prior.items() if k != "data_complete"}

    for field in REQUIRED_FIELDS:
        raw = extracted.get(field)
        value = _coerce_budget(raw) if field == "budget_usd" else (
            None if raw in _EMPTY else raw
        )
        if value is not None:
            merged[field] = value

    merged["data_complete"] = all(
        merged.get(f) not in _EMPTY for f in REQUIRED_FIELDS
    )
    return merged


def agent1_node(state: GraphState) -> GraphState:
    """
    Procesa el mensaje del lead: extrae los 4 datos (vía LLM) y genera la respuesta.

    Lee del state:  current_message, messages, agency_config, lead_data
    Escribe al state: messages (actualizado), detected_language,
                      lead_data (datos extraídos + data_complete), tokens_used

    Una sola llamada al LLM devuelve {"lead_data": {...}, "reply": "..."}.
    """
    state = _init_defaults_for_studio(state)
    config = state["agency_config"]
    catalog = config["catalog"]

    # ── 1. Detectar idioma (define qué prompt usar) ───────────────────────────
    detected_lang = detect_language(state["current_message"])

    # ── 2. Construir el prompt con el historial y lo ya capturado ─────────────
    history_text = format_history_for_prompt(state["messages"])
    prompt_name = "agent1_en" if detected_lang == "en" else "agent1_es"

    # Solo pasamos los 4 campos ya capturados (sin data_complete) como contexto
    prior_known = {
        f: state["lead_data"][f]
        for f in REQUIRED_FIELDS
        if f in state["lead_data"] and state["lead_data"][f] not in _EMPTY
    }

    system_prompt = load_prompt(prompt_name, {
        "ASSISTANT_NAME": config.get("assistant_name", "Sofía"),
        "AGENCY_NAME": config["agency_name"],
        "GREETING_STYLE": config.get("greeting_style", "profesional pero cercano"),
        "PROPERTY_TYPES": ", ".join(catalog["property_types"]),
        "ZONES": ", ".join(catalog["zones"]),
        "HISTORY": history_text,
        "LEAD_DATA_JSON": json.dumps(prior_known, ensure_ascii=False, indent=2),
    })

    # ── 3. Llamar al modelo (extracción + respuesta en un solo JSON) ──────────
    # temperature 0.4: estable para la extracción, suficiente para una respuesta natural.
    # response_format json_object: fuerza JSON parseable.
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.4,
        model_kwargs={"response_format": {"type": "json_object"}},
    )
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=state["current_message"]),
    ])

    # ── 4. Parsear con fallback (nunca crashea aunque el LLM mande basura) ────
    parsed = parse_json_output(response.content, fallback={"lead_data": {}, "reply": ""})
    extracted = parsed.get("lead_data") or {}
    agent1_reply = (parsed.get("reply") or "").strip()

    # Respuesta de seguridad si el LLM no devolvió reply
    if not agent1_reply:
        agent1_reply = (
            "Could you tell me a bit more about what you're looking for?"
            if detected_lang == "en"
            else "¿Podrías contarme un poco más sobre lo que buscas?"
        )

    # ── 5. Combinar datos previos + extraídos y recalcular data_complete ──────
    updated_lead_data = _merge_lead_data(state["lead_data"], extracted)

    # ── Telemetría de tokens ──────────────────────────────────────────────────
    tokens = response.response_metadata.get("token_usage", {}).get("total_tokens", 0)

    # ── Actualizar historial con el turno actual ──────────────────────────────
    # Con add_messages, retornamos solo los mensajes NUEVOS de este turno.
    # LangGraph los acumula automáticamente sobre el historial existente.
    new_messages = [
        HumanMessage(content=state["current_message"]),
        AIMessage(content=agent1_reply),
    ]

    # ── CRÍTICO: retornar con spread para no perder campos del state ──────────
    return {
        **state,
        "messages": new_messages,
        "detected_language": detected_lang,
        "lead_data": updated_lead_data,
        "tokens_used": state["tokens_used"] + tokens,
    }

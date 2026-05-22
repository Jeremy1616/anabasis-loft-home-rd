"""
core/agents/agent2_qualification.py

Agente 2 — Calificación.
Modelo: gpt-4o (máxima precisión; su output define toda la acción siguiente)
Responsabilidad: analizar la conversación completa y generar un score 0-100
con clasificación caliente/tibio/frío en formato JSON estructurado.

Es el agente más crítico del sistema. Un score mal calculado hace que el
asesor pierda tiempo con leads fríos o ignore leads calientes.
"""

import json
import os
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from core.state import GraphState
from core.utils.history_formatter import format_history_for_prompt
from core.utils.prompt_loader import load_prompt
from core.utils.extractors import parse_json_output


# Fallback usado si el LLM falla al generar JSON válido.
# Clasifica conservadoramente como frío para no crashear el sistema.
FALLBACK_QUALIFICATION = {
    "score": 5,
    "classification": "frio",
    "objections": [],
    "buying_signals": [],
    "lead_profile": {
        "property_type": None,
        "zone": None,
        "budget_usd": None,
        "purchase_timeframe": None,
    },
    "recommended_action": "save_history",
    "urgency_level": "baja",
    "analysis_notes": "Error al parsear calificación. Revisar manualmente.",
    "score_breakdown": {
        "urgency": 0,
        "budget_clarity": 0,
        "requirements_specificity": 0,
        "engagement_signals": 5,
    },
}


def agent2_node(state: GraphState) -> GraphState:
    """
    Analiza la conversación y genera el JSON de calificación.

    Lee del state:  messages (historial completo), lead_data, agency_config
    Escribe al state: qualification (JSON estructurado), tokens_used
    """
    config = state["agency_config"]

    # ── Construir prompt ──────────────────────────────────────────────────────
    # max_turns=20 para que el calificador vea TODA la conversación, no truncada
    history_text = format_history_for_prompt(state["messages"], max_turns=20)

    system_prompt = load_prompt("agent2_es", {
        "AGENCY_NAME": config["agency_name"],
        "PROPERTY_TYPES": ", ".join(config["catalog"]["property_types"]),
        "ZONES": ", ".join(config["catalog"]["zones"]),
        "PRICE_MIN": f"{config['catalog']['price_range_min_usd']:,}",
        "PRICE_MAX": f"{config['catalog']['price_range_max_usd']:,}",
        "HISTORY": history_text,
        "LEAD_DATA_JSON": json.dumps(state["lead_data"], ensure_ascii=False, indent=2),
    })

    # ── Llamar al modelo ──────────────────────────────────────────────────────
    # gpt-4o por defecto (precisión crítica). AGENT2_MODEL permite override:
    # durante desarrollo se usa gpt-4o-mini para ahorrar tokens del presupuesto.
    # temperature=0.1 → consistencia, no creatividad.
    # response_format json_object → fuerza output JSON puro.
    model_name = os.getenv("AGENT2_MODEL", "gpt-4o")

    llm = ChatOpenAI(
        model=model_name,
        temperature=0.1,
        model_kwargs={"response_format": {"type": "json_object"}},
    )

    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content="Analiza la conversación y genera el JSON de calificación."),
    ])

    # ── Parsear con fallback + validar campos críticos ──────────────────────────
    qualification = parse_json_output(response.content, FALLBACK_QUALIFICATION)
    qualification = _validate_qualification(qualification)

    # ── Telemetría de tokens ──────────────────────────────────────────────────
    tokens = response.response_metadata.get("token_usage", {}).get("total_tokens", 0)

    return {
        **state,
        "qualification": qualification,
        "tokens_used": state["tokens_used"] + tokens,
    }


def _validate_qualification(q: dict) -> dict:
    """
    Normaliza el qualification a rangos y valores seguros.
    Incluso si el LLM devuelve JSON válido con valores raros
    (score=150, classification="urgente"), esto los corrige.
    """
    # Score debe estar entre 0 y 100
    score = q.get("score", 0)
    if not isinstance(score, (int, float)):
        score = 0
    score = max(0, min(100, int(score)))
    q["score"] = score

    # Classification debe ser uno de los 3 valores; si no, inferir del score
    valid_classifications = {"caliente", "tibio", "frio"}
    if q.get("classification") not in valid_classifications:
        if score >= 70:
            q["classification"] = "caliente"
        elif score >= 40:
            q["classification"] = "tibio"
        else:
            q["classification"] = "frio"

    # ── CONSISTENCIA score ↔ clasificación ↔ acción ──────────────────────────
    # La acción la decide el SCORE (ver agent3: score>=70 → notify_advisor). Si
    # el LLM devuelve una clasificación que no concuerda con su score (ej. "tibio"
    # con score 70), la acción contradiría la clasificación y un lead "tibio"
    # terminaría notificando al asesor. La clasificación (juicio categórico del
    # LLM, que respeta mejor la regla de urgencia) manda: ajustamos el score a la
    # banda de la clasificación para que score, clasificación y acción coincidan.
    band = q["classification"]
    if band == "caliente":
        score = max(70, score)
    elif band == "tibio":
        score = min(max(score, 40), 69)
    else:  # frio
        score = min(score, 39)
    q["score"] = score

    # Recommended action debe ser válida
    valid_actions = {"notify_advisor", "nurturing", "save_history"}
    if q.get("recommended_action") not in valid_actions:
        q["recommended_action"] = "save_history"

    # Listas que el LLM puede devolver como None
    if q.get("objections") is None:
        q["objections"] = []
    if q.get("buying_signals") is None:
        q["buying_signals"] = []

    # Asegurar que lead_profile sea un dict
    if not isinstance(q.get("lead_profile"), dict):
        q["lead_profile"] = {
            "property_type": None,
            "zone": None,
            "budget_usd": None,
            "purchase_timeframe": None,
        }

    return q

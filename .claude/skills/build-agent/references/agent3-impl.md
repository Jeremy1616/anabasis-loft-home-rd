# Agente 3 — Decisión y Respuesta

Genera el mensaje final al lead, el resumen para el asesor humano, y confirma la acción a tomar. Es la salida del sistema hacia el mundo exterior.

## Archivo: `core/agents/agent3_decision.py`

```python
"""
core/agents/agent3_decision.py

Agente 3 — Decisión y respuesta final.
Modelo: gpt-4o-mini (suficiente para redactar respuestas)
Responsabilidad: generar mensaje al lead, resumen al asesor, confirmar acción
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
    Genera respuesta final al lead y resumen al asesor.
    
    Lee del state:
    - messages, lead_data, qualification, agency_config, lead_phone
    
    Escribe al state:
    - final_response (con message_to_lead, advisor_summary, action)
    - tokens_used (incrementado)
    """
    config = state["agency_config"]
    qualification = state["qualification"]
    score = qualification.get("score", 0)
    classification = qualification.get("classification", "frio")
    
    # ── Construir prompt ──────────────────────────────────────────────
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
    
    # ── Llamar al modelo ──────────────────────────────────────────────
    llm = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.5,
        model_kwargs={"response_format": {"type": "json_object"}}
    )
    
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content="Genera la respuesta final y el resumen.")
    ])
    
    # ── Fallback genérico ─────────────────────────────────────────────
    fallback = _build_fallback_response(state, classification, score)
    
    # ── Parsear con fallback ──────────────────────────────────────────
    final_response = parse_json_output(response.content, fallback)
    
    # ── REGLA DETERMINÍSTICA: forzar acción según score ───────────────
    # Esto sobrescribe lo que diga el LLM. Es seguro y predecible.
    final_response["action"] = _determine_action(score)
    
    # ── Validar mensaje al lead no vacío ──────────────────────────────
    if not final_response.get("message_to_lead", "").strip():
        final_response["message_to_lead"] = fallback["message_to_lead"]
    
    # ── Tokens usados ─────────────────────────────────────────────────
    tokens = response.response_metadata.get("token_usage", {}).get("total_tokens", 0)
    
    return {
        **state,
        "final_response": final_response,
        "tokens_used": state["tokens_used"] + tokens
    }


def _determine_action(score: int) -> str:
    """
    Determina la acción según el score.
    Es DETERMINÍSTICA — no depende del LLM.
    
    Razón: tener una regla fija evita que un LLM creativo
    decida "nurturing" para un lead caliente y se pierda la oportunidad.
    """
    if score >= 70:
        return "notify_advisor"
    elif score >= 40:
        return "nurturing"
    else:
        return "save_history"


def _build_fallback_response(state: GraphState, classification: str, score: int) -> dict:
    """
    Construye respuesta de seguridad si el LLM falla.
    El sistema NUNCA debe quedarse sin algo que enviar al lead.
    """
    agency_name = state["agency_config"]["agency_name"]
    lead_phone = state["lead_phone"]
    
    # Mensaje genérico según clasificación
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
        "next_step": "Revisar manualmente — respuesta de fallback"
    }
```

## Por qué la acción es determinística

El LLM podría decir cosas como:
- "Este lead parece tibio pero le doy notify_advisor porque me gusta su mensaje"
- "Score 75 pero le pongo nurturing por las dudas"

Eso es problemático. La acción es un **trigger de negocio** — afecta si el asesor humano recibe notificación o no. Debe ser predecible.

La regla simple: el score manda. Si score ≥ 70, notify_advisor. Punto. El LLM solo genera el mensaje y el resumen.

## El fallback siempre tiene un mensaje

Incluso si todo falla, el lead recibe ALGO. Nunca silencio. Tres mensajes por defecto según clasificación que son seguros, profesionales y no exponen nada interno.

## Cómo testear este agente solo

```python
from core.state import GraphState
from core.utils.config_loader import load_agency_config
from core.agents.agent3_decision import agent3_node

# State con qualification ya generada
state = GraphState(
    current_message="¿Pueden mostrarme algo esta semana?",
    lead_phone="+18095551234",
    lead_id=None,
    messages=[
        {"role": "user", "content": "Necesito un apartamento urgente"},
        {"role": "assistant", "content": "¿Zona y presupuesto?"},
        {"role": "user", "content": "Piantini, $180,000 USD aprobados"},
    ],
    agency_config=load_agency_config("test_agency"),
    detected_language="es",
    lead_data={
        "property_type": "apartamento",
        "zone": "Piantini",
        "budget_usd": 180000,
        "purchase_timeframe": "Inmediato",
        "data_complete": True
    },
    qualification={
        "score": 85,
        "classification": "caliente",
        "buying_signals": ["urgencia explícita", "financiamiento aprobado"],
        "objections": [],
        "recommended_action": "notify_advisor",
        "analysis_notes": "Lead muy caliente, alta probabilidad de cierre.",
        "lead_profile": {
            "property_type": "apartamento",
            "zone": "Piantini",
            "budget_usd": 180000,
            "purchase_timeframe": "Inmediato"
        }
    },
    final_response={},
    conversation_turn=2,
    tokens_used=0,
    error=None
)

result = agent3_node(state)

# Lead caliente → action debe ser notify_advisor SIEMPRE
assert result["final_response"]["action"] == "notify_advisor"
assert len(result["final_response"]["message_to_lead"]) > 20
assert "180,000" in result["final_response"]["advisor_summary"] or "180000" in result["final_response"]["advisor_summary"]

print(f"Mensaje al lead: {result['final_response']['message_to_lead']}")
print(f"\nResumen al asesor:\n{result['final_response']['advisor_summary']}")
```

## Lo que NO hace el Agente 3

- NO envía mensajes a WhatsApp (eso es n8n con Meta API)
- NO escribe en Airtable (eso es n8n)
- NO notifica al asesor por sí mismo (genera el mensaje, n8n lo envía)
- NO califica leads (eso es del Agente 2)
- NO conversa más con el lead

Solo decide qué decir y a quién. La ejecución la hace n8n.

## Por qué este es el último agente

El flujo natural:
1. Agente 1 recibe y captura
2. Agente 2 analiza lo capturado
3. Agente 3 decide qué hacer con el análisis

No tiene sentido invertir el orden. El Agente 2 necesita la conversación completa para analizar. El Agente 3 necesita el análisis para decidir.

# Agente 2 — Calificación

Analiza la conversación completa y genera un score 0-100 con clasificación caliente/tibio/frío. Es el agente más crítico — su output define toda la acción siguiente.

## Archivo: `core/agents/agent2_qualification.py`

```python
"""
core/agents/agent2_qualification.py

Agente 2 — Calificación.
Modelo: gpt-4o (máxima precisión para el análisis)
Responsabilidad: analizar conversación, generar score y JSON estructurado
"""

import json
import os
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from core.state import GraphState
from core.utils.history_formatter import format_history_for_prompt
from core.utils.prompt_loader import load_prompt
from core.utils.extractors import parse_json_output


# Fallback usado si el LLM falla al generar JSON válido
FALLBACK_QUALIFICATION = {
    "score": 5,
    "classification": "frio",
    "objections": [],
    "buying_signals": [],
    "lead_profile": {
        "property_type": None,
        "zone": None,
        "budget_usd": None,
        "purchase_timeframe": None
    },
    "recommended_action": "save_history",
    "urgency_level": "baja",
    "analysis_notes": "Error al parsear calificación. Revisar manualmente.",
    "score_breakdown": {
        "urgency": 0,
        "budget_clarity": 0,
        "requirements_specificity": 0,
        "engagement_signals": 5
    }
}


def agent2_node(state: GraphState) -> GraphState:
    """
    Analiza la conversación y genera el JSON de calificación.
    
    Lee del state:
    - messages (historial completo)
    - lead_data (datos capturados por Agente 1)
    - agency_config
    
    Escribe al state:
    - qualification (JSON estructurado)
    - tokens_used (incrementado)
    """
    config = state["agency_config"]
    
    # ── Construir prompt ──────────────────────────────────────────────
    # max_turns=20 para que vea TODA la conversación, no truncada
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
    
    # ── Llamar al modelo ──────────────────────────────────────────────
    # gpt-4o porque la precisión de la calificación es crítica
    # temperature=0.1 para consistencia (no creatividad)
    # response_format json_object fuerza output JSON puro (cuando soportado)
    model_name = os.getenv("AGENT2_MODEL", "gpt-4o")
    
    llm = ChatOpenAI(
        model=model_name,
        temperature=0.1,
        model_kwargs={"response_format": {"type": "json_object"}}
    )
    
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content="Analiza la conversación y genera el JSON de calificación.")
    ])
    
    # ── Parsear con fallback ──────────────────────────────────────────
    qualification = parse_json_output(response.content, FALLBACK_QUALIFICATION)
    
    # ── Validar campos críticos ───────────────────────────────────────
    qualification = _validate_qualification(qualification)
    
    # ── Tokens usados ─────────────────────────────────────────────────
    tokens = response.response_metadata.get("token_usage", {}).get("total_tokens", 0)
    
    return {
        **state,
        "qualification": qualification,
        "tokens_used": state["tokens_used"] + tokens
    }


def _validate_qualification(q: dict) -> dict:
    """
    Asegura que el qualification tenga campos válidos.
    Si el LLM devuelve algo raro, los valores se ajustan a rangos seguros.
    """
    # Score debe estar 0-100
    score = q.get("score", 0)
    if not isinstance(score, (int, float)):
        score = 0
    score = max(0, min(100, int(score)))
    q["score"] = score
    
    # Classification debe ser uno de los 3 valores
    valid_classifications = {"caliente", "tibio", "frio"}
    if q.get("classification") not in valid_classifications:
        # Inferir del score si vino raro
        if score >= 70:
            q["classification"] = "caliente"
        elif score >= 40:
            q["classification"] = "tibio"
        else:
            q["classification"] = "frio"
    
    # Recommended action debe ser válido
    valid_actions = {"notify_advisor", "nurturing", "save_history"}
    if q.get("recommended_action") not in valid_actions:
        q["recommended_action"] = "save_history"
    
    # Listas que pueden venir como None
    if q.get("objections") is None:
        q["objections"] = []
    if q.get("buying_signals") is None:
        q["buying_signals"] = []
    
    # Asegurar que lead_profile existe
    if not isinstance(q.get("lead_profile"), dict):
        q["lead_profile"] = {
            "property_type": None,
            "zone": None,
            "budget_usd": None,
            "purchase_timeframe": None
        }
    
    return q
```

## Por qué este agente es especial

**1. Único que usa GPT-4o (no Mini)** — la calificación define el negocio. Un score mal calculado hace que el asesor pierda tiempo con leads fríos o ignore leads calientes.

**2. response_format json_object** — fuerza al modelo a devolver JSON válido. Reduce drásticamente los fallbacks por markdown accidental.

**3. Tiene validación post-LLM** — incluso si el modelo devuelve JSON válido pero con valores raros (score=150, classification="urgente"), `_validate_qualification` los normaliza.

**4. Fallback robusto** — si TODO falla, devuelve un qualification que clasifica como frio. El sistema no crashea, solo trata al lead conservadoramente.

## Variable de entorno para desarrollo

```env
# Durante desarrollo, usar gpt-4o-mini para ahorrar tokens del presupuesto
AGENT2_MODEL=gpt-4o-mini

# En producción, dejar vacío (usa gpt-4o por default)
# AGENT2_MODEL=
```

Esto permite alternar sin tocar código. Después de validar comportamiento con mini, cambias a gpt-4o.

## Cómo testear este agente solo

```python
from core.state import GraphState
from core.utils.config_loader import load_agency_config
from core.agents.agent2_qualification import agent2_node

# State con conversación completa
state = GraphState(
    current_message="¿Pueden mostrarme algo esta semana?",
    lead_phone="+18095551234",
    lead_id=None,
    messages=[
        {"role": "user", "content": "Hola, busco apartamento en Piantini"},
        {"role": "assistant", "content": "Excelente zona. ¿Presupuesto?"},
        {"role": "user", "content": "Tengo $150,000 USD pre-aprobados"},
        {"role": "assistant", "content": "¿Cuándo piensas mudarte?"},
        {"role": "user", "content": "Necesito mudarme este mes por trabajo"},
    ],
    agency_config=load_agency_config("test_agency"),
    detected_language="es",
    lead_data={
        "property_type": "apartamento",
        "zone": "Piantini",
        "budget_usd": 150000,
        "purchase_timeframe": "Inmediato",
        "data_complete": True
    },
    qualification={},
    final_response={},
    conversation_turn=3,
    tokens_used=0,
    error=None
)

result = agent2_node(state)

# Este caso debería ser caliente (datos completos + urgencia + presupuesto)
assert result["qualification"]["score"] >= 70
assert result["qualification"]["classification"] == "caliente"
assert result["qualification"]["recommended_action"] == "notify_advisor"
print(f"Score: {result['qualification']['score']}")
print(f"Análisis: {result['qualification']['analysis_notes']}")
```

## Lo que NO hace el Agente 2

- NO genera mensaje al lead (eso es del Agente 3)
- NO ejecuta acciones (eso es del Agente 3 y luego n8n)
- NO conversa con el lead
- NO modifica `lead_data` (solo lo lee)
- NO actualiza `messages`

Solo analiza y produce un JSON.

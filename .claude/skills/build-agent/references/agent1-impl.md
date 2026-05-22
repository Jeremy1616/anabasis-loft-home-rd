# Agente 1 — Recepción

Saluda al lead y recopila los 4 datos clave conversacionalmente.

## Archivo: `core/agents/agent1_reception.py`

```python
"""
core/agents/agent1_reception.py

Agente 1 — Recepción.
Modelo: gpt-4o-mini (económico, suficiente para conversación)
Responsabilidad: saludar, recopilar 4 datos (tipo, zona, presupuesto, plazo)
"""

import json
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from core.state import GraphState
from core.utils.history_formatter import format_history_for_prompt
from core.utils.prompt_loader import load_prompt
from core.utils.extractors import extract_lead_data


def detect_language(message: str) -> str:
    """
    Detecta idioma del mensaje del lead.
    Simple pero efectivo: busca palabras clave en inglés.
    """
    msg_lower = message.lower()
    english_markers = [
        "hello", "hi ", "good morning", "good afternoon",
        "looking for", "i want", "i need", "interested in",
        "apartment", "house", "property", "i'm"
    ]
    if any(marker in msg_lower for marker in english_markers):
        return "en"
    return "es"


def agent1_node(state: GraphState) -> GraphState:
    """
    Procesa el mensaje del lead y genera respuesta de recepción.
    
    Lee del state:
    - current_message
    - messages (historial)
    - agency_config
    - lead_data
    
    Escribe al state:
    - messages (actualizado con turno actual)
    - detected_language
    - lead_data (datos extraídos)
    - tokens_used (incrementado)
    """
    config = state["agency_config"]
    
    # ── Detectar idioma ───────────────────────────────────────────────
    detected_lang = detect_language(state["current_message"])
    
    # ── Extraer datos del mensaje (sin LLM, gratis) ──────────────────
    updated_lead_data = extract_lead_data(
        message=state["current_message"],
        current_data=state["lead_data"],
        catalog=config["catalog"]
    )
    
    # ── Construir prompt ──────────────────────────────────────────────
    history_text = format_history_for_prompt(state["messages"])
    
    prompt_name = "agent1_en" if detected_lang == "en" else "agent1_es"
    
    system_prompt = load_prompt(prompt_name, {
        "ASSISTANT_NAME": config.get("assistant_name", "Sofía"),
        "AGENCY_NAME": config["agency_name"],
        "GREETING_STYLE": config.get("greeting_style", "profesional pero cercano"),
        "PROPERTY_TYPES": ", ".join(config["catalog"]["property_types"]),
        "ZONES": ", ".join(config["catalog"]["zones"]),
        "HISTORY": history_text,
        "LEAD_DATA_JSON": json.dumps(updated_lead_data, ensure_ascii=False, indent=2),
        "DATA_COMPLETE_STATUS": str(updated_lead_data.get("data_complete", False)).lower(),
    })
    
    # ── Llamar al modelo ──────────────────────────────────────────────
    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.7)
    response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=state["current_message"])
    ])
    
    agent1_reply = response.content
    
    # ── Tokens usados ─────────────────────────────────────────────────
    tokens = response.response_metadata.get("token_usage", {}).get("total_tokens", 0)
    
    # ── Actualizar historial ──────────────────────────────────────────
    updated_messages = state["messages"] + [
        {"role": "user", "content": state["current_message"]},
        {"role": "assistant", "content": agent1_reply}
    ]
    
    # ── CRÍTICO: retornar con spread ──────────────────────────────────
    return {
        **state,
        "messages": updated_messages,
        "detected_language": detected_lang,
        "lead_data": updated_lead_data,
        "tokens_used": state["tokens_used"] + tokens
    }
```

## Por qué el orden importa

1. **Detectar idioma primero** — antes de construir el prompt, porque el prompt depende del idioma
2. **Extraer datos antes de LLM** — la extracción regex es gratis y rápida; los datos detectados van en el prompt
3. **Construir prompt con datos actualizados** — el LLM ve lo que ya capturamos y no repregunta
4. **Llamar al modelo** — única operación cara
5. **Actualizar state al final** — con spread

## Cómo testear este agente solo

```python
from core.state import GraphState
from core.utils.config_loader import load_agency_config
from core.agents.agent1_reception import agent1_node

# Crear state inicial
state = GraphState(
    current_message="Hola, busco un apartamento en Piantini",
    lead_phone="+18095551234",
    lead_id=None,
    messages=[],
    agency_config=load_agency_config("test_agency"),
    detected_language="es",
    lead_data={},
    qualification={},
    final_response={},
    conversation_turn=0,
    tokens_used=0,
    error=None
)

result = agent1_node(state)

# Verificar
assert result["detected_language"] == "es"
assert result["lead_data"]["property_type"] == "apartamento"
assert result["lead_data"]["zone"] == "Piantini"
assert len(result["messages"]) == 2  # user + assistant
print(f"Respuesta: {result['messages'][-1]['content']}")
print(f"Tokens: {result['tokens_used']}")
```

## Lo que NO hace el Agente 1

- NO califica el lead (eso es del Agente 2)
- NO decide acciones (eso es del Agente 3)
- NO genera scores ni JSON estructurado
- NO notifica al asesor
- NO escribe en Airtable

Solo conversa y captura datos.

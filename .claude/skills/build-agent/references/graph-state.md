# GraphState — Estado Compartido de los 3 Agentes

El GraphState es la "memoria" que viaja entre los nodos del grafo. Cada agente lee lo que necesita y añade sus campos. Si rompes este contrato, el sistema crashea.

## Archivo completo: `core/state.py`

```python
"""
core/state.py

Define el GraphState — estado compartido entre los 3 agentes del sistema.
REGLA: cada nodo debe retornar {**state, "campo": valor}.
Sin el spread, LangGraph pierde campos y el sistema crashea silencioso.
"""

from typing import TypedDict, List, Dict, Any, Optional


class GraphState(TypedDict):
    """
    Estado compartido entre los 3 agentes.
    
    Flujo:
    - n8n llena los campos de entrada al llamar al grafo
    - Agente 1 actualiza: messages, detected_language, lead_data
    - Agente 2 actualiza: qualification
    - Agente 3 actualiza: final_response
    - run_graph() devuelve el resultado a Modal → n8n
    """
    
    # ── Entrada (lo que viene de n8n) ─────────────────────────────────
    current_message: str
    """Mensaje actual del lead (ya sanitizado por security.py)"""
    
    lead_phone: str
    """Número del lead en formato +18095551234"""
    
    lead_id: Optional[str]
    """ID del lead en Airtable. None si es un lead nuevo."""
    
    # ── Historial ─────────────────────────────────────────────────────
    messages: List[Dict[str, str]]
    """
    Lista de mensajes previos. Formato:
    [
        {"role": "user", "content": "Hola", "timestamp": "2026-05-20T10:00:00Z"},
        {"role": "assistant", "content": "Bienvenido...", "timestamp": "..."},
        ...
    ]
    """
    
    # ── Configuración de la agencia ───────────────────────────────────
    agency_config: Dict[str, Any]
    """Config cargada desde config/agencies/{agency_id}.json"""
    
    # ── Output del Agente 1 ──────────────────────────────────────────
    detected_language: str
    """'es' o 'en' — detectado del mensaje del lead, no del config"""
    
    lead_data: Dict[str, Any]
    """
    Datos extraídos del lead. Crece turno a turno.
    {
        "property_type": "apartamento" | None,
        "zone": "Piantini" | None,
        "budget_usd": 150000 | None,
        "purchase_timeframe": "1-3 meses" | None,
        "data_complete": True/False  ← True si los 4 anteriores están
    }
    """
    
    # ── Output del Agente 2 ──────────────────────────────────────────
    qualification: Dict[str, Any]
    """
    JSON estructurado del calificador. Estructura:
    {
        "score": 0-100,
        "classification": "caliente" | "tibio" | "frio",
        "objections": [
            {"type": "...", "description": "...", "severity": "alta|media|baja"}
        ],
        "buying_signals": ["...", "..."],
        "lead_profile": {...},
        "recommended_action": "notify_advisor" | "nurturing" | "save_history",
        "urgency_level": "alta" | "media" | "baja",
        "analysis_notes": "...",
        "score_breakdown": {
            "urgency": 0-30,
            "budget_clarity": 0-25,
            "requirements_specificity": 0-25,
            "engagement_signals": 0-20
        }
    }
    """
    
    # ── Output del Agente 3 ──────────────────────────────────────────
    final_response: Dict[str, Any]
    """
    {
        "message_to_lead": "Texto exacto a enviar por WhatsApp",
        "advisor_summary": "Resumen para el asesor humano",
        "action": "notify_advisor" | "nurturing" | "save_history",
        "next_step": "Descripción breve del siguiente paso"
    }
    """
    
    # ── Control y telemetría ──────────────────────────────────────────
    conversation_turn: int
    """Número de turno actual (pares user/assistant)"""
    
    tokens_used: int
    """Acumulado de tokens usados en esta llamada al grafo"""
    
    error: Optional[str]
    """Mensaje de error si algo falló. None si todo OK."""
```

## Inicialización del state (lo hace `run_graph`)

```python
initial_state = GraphState(
    current_message=current_message,
    lead_phone=lead_phone,
    lead_id=lead_id,
    messages=history or [],
    agency_config=load_agency_config(agency_id),
    detected_language="es",          # default, agente 1 lo actualiza
    lead_data={},                     # vacío, agente 1 lo llena
    qualification={},                 # vacío, agente 2 lo llena
    final_response={},                # vacío, agente 3 lo llena
    conversation_turn=len(history or []) // 2,
    tokens_used=0,
    error=None
)
```

## Por qué el spread `{**state, ...}` es crítico

LangGraph aplica los cambios del nodo al state existente. Si un nodo retorna:

```python
return {"qualification": result}
```

LangGraph mantiene el state anterior y solo añade/sobrescribe `qualification`. **PERO** si el nodo lo retorna así por error:

```python
return {"qualification": result, "messages": []}  # ← messages vacío
```

Se pierden los mensajes previos. El Agente 3 recibe historia vacía y crashea.

**El patrón seguro es spread:**

```python
return {**state, "qualification": result}
```

Esto garantiza que **todos los campos** del state previo se preservan, y solo `qualification` cambia.

## Anti-patrón silencioso

El bug más difícil de detectar: el nodo retorna un dict sin spread y "funciona" en local porque los siguientes nodos sobrescriben los campos faltantes. Pero en producción con conversaciones largas, falla esporádicamente.

**Por eso siempre `{**state, ...}`. No hay excusa.**

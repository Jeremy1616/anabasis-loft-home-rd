# Grafo y run_graph — Construcción y Ejecución

Cómo conectar los 3 agentes en un grafo y la función principal que llama el endpoint Modal.

## Archivo: `core/graph.py`

```python
"""
core/graph.py

Construye y compila el grafo LangGraph con los 3 agentes en secuencia.
La instancia APP_GRAPH se crea UNA vez al importar — Modal la reutiliza.
"""

from langgraph.graph import StateGraph, END

from core.state import GraphState
from core.agents.agent1_reception import agent1_node
from core.agents.agent2_qualification import agent2_node
from core.agents.agent3_decision import agent3_node


def build_graph():
    """
    Construye el grafo: agent1 → agent2 → agent3 → END
    """
    graph = StateGraph(GraphState)
    
    # Añadir los 3 nodos
    graph.add_node("agent1", agent1_node)
    graph.add_node("agent2", agent2_node)
    graph.add_node("agent3", agent3_node)
    
    # Definir flujo secuencial
    graph.set_entry_point("agent1")
    graph.add_edge("agent1", "agent2")
    graph.add_edge("agent2", "agent3")
    graph.add_edge("agent3", END)
    
    return graph.compile()


# Instancia global — se crea UNA vez cuando Modal importa este módulo
# Reutilizar la misma instancia evita reconstruir el grafo en cada request
APP_GRAPH = build_graph()
```

## Archivo: `core/runner.py`

```python
"""
core/runner.py

Función principal que ejecuta el grafo. Es lo que llama el endpoint Modal.
"""

from typing import List, Dict, Any

from core.state import GraphState
from core.graph import APP_GRAPH
from core.utils.config_loader import load_agency_config
from core.utils.security import safe_error_response


def run_graph(
    current_message: str,
    lead_phone: str,
    history: List[Dict[str, str]] = None,
    lead_id: str = None,
    agency_id: str = "loft_home_rd"
) -> Dict[str, Any]:
    """
    Ejecuta el grafo completo y retorna resultado para n8n.
    
    Args:
        current_message: mensaje del lead (ya sanitizado)
        lead_phone: teléfono +18095551234 (ya sanitizado)
        history: lista de mensajes previos
        lead_id: ID en Airtable, None si es nuevo
        agency_id: identificador de la agencia (ya sanitizado)
    
    Returns:
        Dict con la estructura que n8n consume:
        {
            "success": bool,
            "reply": str,                # mensaje a enviar al lead
            "action": str,               # notify_advisor / nurturing / save_history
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
    # ── Cargar config (ya validado por config_loader) ─────────────────
    agency_config = load_agency_config(agency_id)
    
    # ── Construir state inicial ───────────────────────────────────────
    initial_state = GraphState(
        current_message=current_message,
        lead_phone=lead_phone,
        lead_id=lead_id,
        messages=history or [],
        agency_config=agency_config,
        detected_language="es",
        lead_data={},
        qualification={},
        final_response={},
        conversation_turn=len(history or []) // 2,
        tokens_used=0,
        error=None
    )
    
    # ── Ejecutar grafo ────────────────────────────────────────────────
    try:
        result = APP_GRAPH.invoke(initial_state)
    except Exception as e:
        # safe_error_response loguea internamente y retorna respuesta genérica
        return safe_error_response(e, lead_phone)
    
    # ── Construir respuesta para n8n ──────────────────────────────────
    final = result.get("final_response", {})
    qual = result.get("qualification", {})
    
    return {
        "success": True,
        "reply": final.get("message_to_lead", ""),
        "action": final.get("action", "save_history"),
        "advisor_summary": final.get("advisor_summary", ""),
        "next_step": final.get("next_step", ""),
        "score": qual.get("score", 0),
        "classification": qual.get("classification", "frio"),
        "lead_data": result.get("lead_data", {}),
        "qualification": qual,
        "updated_history": result.get("messages", []),
        "tokens_used": result.get("tokens_used", 0)
    }
```

## Por qué APP_GRAPH es global

LangGraph compila el grafo en una estructura interna. Compilar tiene costo (milisegundos). Si lo hicieras en cada `run_graph()`, perderías tiempo en cada request.

Al ponerlo como variable global del módulo:
1. Se compila UNA vez cuando Modal importa el módulo (cold start)
2. Cada request usa la misma instancia compilada (warm requests son rápidos)
3. No hay estado mutable compartido entre requests (LangGraph maneja el state internamente)

## El contrato con el endpoint Modal

El endpoint Modal hace algo así:

```python
# api/modal_endpoint.py (simplificado)
from core.runner import run_graph

@modal.method()
def run(self, payload: dict) -> dict:
    return run_graph(
        current_message=payload["current_message"],
        lead_phone=payload["lead_phone"],
        history=payload.get("history", []),
        lead_id=payload.get("lead_id"),
        agency_id=payload.get("agency_id", "loft_home_rd")
    )
```

Todo lo demás (autenticación, sanitización) ocurre **antes** en el endpoint, no acá.

## Diagrama del flujo completo

```
n8n recibe webhook de Meta
    ↓
n8n llama a Modal /run con payload
    ↓
Modal endpoint:
    1. Verifica token X-Anabasis-Token
    2. Sanitiza payload
    3. Llama a runner.run_graph()
        ↓
        run_graph:
            1. Carga agency_config
            2. Construye initial_state
            3. APP_GRAPH.invoke(state)
                ↓
                Agente 1 → Agente 2 → Agente 3 → END
                ↓
            4. Construye respuesta para n8n
    ↓
n8n recibe respuesta:
    - Envía reply al lead vía Meta API
    - Si action=notify_advisor → envía advisor_summary al asesor
    - Escribe en Airtable
```

## Lo que NO va en core/graph.py

- Lógica de los agentes (cada uno en su archivo)
- Sanitización (ya hecha por security.py)
- Llamadas a Airtable o Meta API (eso es n8n)
- Manejo de tokens o costos (es solo telemetría)
- Configuración de modelos (cada agente la maneja)

El grafo solo conecta nodos. Nada más.

## Cómo añadir un agente en el futuro

Si en V2 quieres añadir un Agente 4 (por ejemplo: "Seguimiento automático"):

```python
def build_graph():
    graph = StateGraph(GraphState)
    
    graph.add_node("agent1", agent1_node)
    graph.add_node("agent2", agent2_node)
    graph.add_node("agent3", agent3_node)
    graph.add_node("agent4", agent4_node)  # ← nuevo
    
    graph.set_entry_point("agent1")
    graph.add_edge("agent1", "agent2")
    graph.add_edge("agent2", "agent3")
    graph.add_edge("agent3", "agent4")     # ← cambia
    graph.add_edge("agent4", END)          # ← nuevo
    
    return graph.compile()
```

Y añadir el campo correspondiente al GraphState. Sin tocar nada más.

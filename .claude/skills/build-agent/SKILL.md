---
name: build-agent
description: Construye el motor LangGraph del sistema Anabasis — GraphState compartido, los 3 agentes (Recepción, Calificación, Decisión), el grafo que los conecta, y los prompts en español para Loft Home RD. Usar SIEMPRE que el usuario quiera construir, modificar o entender los agentes IA, el grafo, el flujo conversacional, los prompts, el GraphState, o cuando mencione "agente 1", "agente 2", "agente 3", "Sofía" (la asistente), "calificación de leads", "score", "clasificación caliente tibio frío", "extraer datos del lead" o "LangGraph". También usar antes de tocar cualquier archivo en core/agents/ o core/state.py.
---

# Build Agent — Anabasis

Construye el motor LangGraph completo. Es el cerebro del sistema. Sin este skill, el sistema no funciona — los otros skills (deployment, integración) son envoltorios alrededor de este motor.

## Prerequisitos

Antes de empezar, verificar que el skill `setup-security` está completo:
- `core/utils/security.py` existe y `test_security.py` pasa
- `core/utils/config_loader.py` existe
- `config/agencies/test_agency.json` existe (lo crea este skill si no)

Si falta algo de seguridad, parar y completar `setup-security` primero.

## Orden de implementación

1. `config/agencies/test_agency.json` — agencia ficticia para desarrollo
2. `core/state.py` — define GraphState
3. `core/utils/history_formatter.py` — formatea historial para prompts
4. `core/utils/extractors.py` — extrae datos del mensaje (tipo, zona, presupuesto, plazo)
5. `prompts/agent1_es.txt`, `prompts/agent2_es.txt`, `prompts/agent3_es.txt`
6. `core/utils/prompt_loader.py` — carga prompts y sustituye variables
7. `core/agents/agent1_reception.py` — Agente 1
8. `core/agents/agent2_qualification.py` — Agente 2
9. `core/agents/agent3_decision.py` — Agente 3
10. `core/graph.py` — construye y compila el grafo
11. Validar con prueba end-to-end usando `test_agency`

## Paso 1 — Crear test_agency.json

Antes de cualquier código, crear el config ficticio. Sin este archivo no podemos testear nada.

```json
{
  "agency_id": "test_agency",
  "agency_name": "Inmobiliaria Demo SA",
  "country": "Dominican Republic",
  "language_primary": "es",
  "asesor_whatsapp": "+18095550000",
  "asesor_name": "Carlos Demo",
  "assistant_name": "Sofía",
  "catalog": {
    "property_types": ["apartamento", "villa", "local comercial", "terreno"],
    "zones": ["Piantini", "Naco", "Bella Vista", "La Esperilla"],
    "price_range_min_usd": 60000,
    "price_range_max_usd": 350000
  },
  "greeting_style": "profesional pero cercano",
  "business_hours": "lunes a sábado 9am-6pm"
}
```

Va en `config/agencies/test_agency.json`. NO incluir datos reales de Loft Home RD acá.

## Paso 2 — GraphState (core/state.py)

El estado compartido entre los 3 agentes. Leer `references/graph-state.md` para la estructura completa.

**REGLA CRÍTICA:** todos los nodos deben retornar `{**state, "campo": valor}`. Sin el spread, LangGraph pierde campos y el sistema crashea silencioso.

## Paso 3 — Utilidades

Dos módulos auxiliares:

- `history_formatter.py` — convierte la lista de mensajes en texto para incluir en el prompt. Trunca a los últimos 10 turnos para controlar tokens.
- `extractors.py` — detecta tipo de propiedad, zona, presupuesto y plazo del mensaje del lead usando regex. NO usa LLM (gratis y rápido).

Implementación completa en `references/utilities.md`.

## Paso 4 — Prompts en español

Los 3 prompts viven en archivos `.txt` separados del código. Esto permite editarlos sin tocar Python.

Cada prompt tiene placeholders tipo `{AGENCY_NAME}`, `{ZONES}`, `{HISTORY}` que el prompt_loader rellena en runtime.

Contenido completo de los 3 prompts en `references/prompts.md`.

## Paso 5 — Los 3 agentes

Cada agente es un archivo en `core/agents/`. Estructura común:

1. Importa el prompt
2. Carga la config de la agencia desde el state
3. Construye el system prompt con variables
4. Llama al modelo (GPT-4o Mini para agente 1 y 3, GPT-4o para agente 2)
5. Procesa el output
6. Retorna `{**state, ...}` con los nuevos campos

Implementación detallada de cada agente en:
- `references/agent1-impl.md` — Recepción
- `references/agent2-impl.md` — Calificación
- `references/agent3-impl.md` — Decisión

## Paso 6 — Grafo (core/graph.py)

Conecta los 3 nodos en secuencia: agent1 → agent2 → agent3 → END.

```python
from langgraph.graph import StateGraph, END
from core.state import GraphState
from core.agents.agent1_reception import agent1_node
from core.agents.agent2_qualification import agent2_node
from core.agents.agent3_decision import agent3_node

def build_graph():
    graph = StateGraph(GraphState)
    graph.add_node("agent1", agent1_node)
    graph.add_node("agent2", agent2_node)
    graph.add_node("agent3", agent3_node)
    graph.set_entry_point("agent1")
    graph.add_edge("agent1", "agent2")
    graph.add_edge("agent2", "agent3")
    graph.add_edge("agent3", END)
    return graph.compile()

APP_GRAPH = build_graph()
```

Más detalles en `references/graph-structure.md`.

## Paso 7 — Función de ejecución

`run_graph()` es lo que llama el endpoint Modal. Inicializa el state, ejecuta el grafo, retorna el resultado formateado para n8n.

Código completo en `references/run-graph.md`.

## Paso 8 — Validación end-to-end

Correr el script de validación:

```bash
python .claude/skills/build-agent/scripts/test_build.py
```

Ejecuta 5 escenarios distintos contra `test_agency` y verifica que:
1. Los 3 agentes se ejecutan en orden
2. El state se propaga correctamente
3. El output tiene la estructura esperada
4. Los tokens usados están dentro del presupuesto

Si falla, NO pasar al siguiente skill.

## Reglas de oro al implementar

**Modelos por agente — respetar exactamente:**
- Agente 1 (Recepción): `gpt-4o-mini` con `temperature=0.7`
- Agente 2 (Calificación): `gpt-4o` con `temperature=0.1`
- Agente 3 (Decisión): `gpt-4o-mini` con `temperature=0.5`

**Durante desarrollo:** usar `gpt-4o-mini` en los 3 para ahorrar tokens del presupuesto de $9. Cambiar a `gpt-4o` en agente 2 solo al final, para validación de calidad.

**Output JSON del Agente 2 y 3:** SIEMPRE usar `parse_json_output()` con fallback. NUNCA `json.loads()` directo. Los LLMs a veces meten markdown y eso crashea.

**El idioma se detecta del mensaje del lead**, no del config. Si el lead escribe "Hello, I'm looking for an apartment", el agente responde en inglés aunque el config diga español.

**Acción del Agente 3 se fuerza por score:**
- score ≥ 70 → action = "notify_advisor"
- score 40-69 → action = "nurturing"
- score < 40 → action = "save_history"

Aunque el LLM diga otra cosa, esta regla determinística manda.

## Patrones que NUNCA usar

```python
# ❌ NUNCA — pierde campos del state
def agent1_node(state):
    return {"messages": new_messages}

# ❌ NUNCA — crashea si el LLM mete markdown
qualification = json.loads(response.content)

# ❌ NUNCA — hardcodear datos de agencia
ZONES = ["Piantini", "Naco"]

# ✅ SIEMPRE
def agent1_node(state):
    return {**state, "messages": new_messages, "lead_data": updated_data}

qualification = parse_json_output(response.content, fallback={...})

zones = state["agency_config"]["catalog"]["zones"]
```

## Criterio de "skill completo"

El skill está completo cuando:
1. Los 10 archivos están creados
2. `python scripts/test_build.py` pasa los 5 escenarios
3. Una conversación de 4-5 turnos llega a Agente 2 con datos completos
4. Agente 2 genera score numérico y clasificación válida
5. Agente 3 genera mensaje al lead que NO contiene info interna
6. Tokens totales por conversación < 5000 en desarrollo (gpt-4o-mini en los 3)

Si algo falla, revisar el prompt correspondiente y reforzar antes de continuar al siguiente skill.

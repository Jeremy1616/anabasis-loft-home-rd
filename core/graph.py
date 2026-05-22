"""
core/graph.py

Construye y compila el grafo LangGraph con los 3 agentes en secuencia.

La instancia APP_GRAPH se crea UNA sola vez al importar el módulo.
Modal la reutiliza entre requests (compilar el grafo tiene costo en ms;
hacerlo una vez evita repetirlo en cada llamada).
"""

from langgraph.graph import StateGraph, END

from core.state import GraphState
from core.agents.agent1_reception import agent1_node
from core.agents.agent2_qualification import agent2_node
from core.agents.agent3_decision import agent3_node


# Tope de turnos de recolección antes de escalar igual al calificador.
# Guardarraíl anti-loop: si tras este número de turnos el lead aún no completó
# los 4 datos, calificamos con lo que haya en vez de preguntar al infinito
# (un lead real abandona si lo seguimos interrogando). conversation_turn lo
# fija runner = len(history)//2, así que crece un turno por mensaje del lead.
MAX_RECEPTION_TURNS = 6


def _route_after_agent1(state: GraphState) -> str:
    """
    Decide a dónde ir tras el Agente 1.

    - Datos completos → agent2: el lead ya dio todo, se puede calificar.
    - Datos incompletos pero se alcanzó MAX_RECEPTION_TURNS → agent2: escalamos
      con lo que haya (anti-loop), para no interrogar indefinidamente.
    - Datos incompletos y aún hay margen → END: el turno termina acá y se
      devuelve la pregunta (re-prompt) que Agent1 generó. NO calificamos sobre
      datos incompletos prematuramente.

    data_complete vive dentro de lead_data (lo recalcula Agent1 al combinar datos).
    """
    if state["lead_data"].get("data_complete"):
        return "agent2"
    if state.get("conversation_turn", 0) >= MAX_RECEPTION_TURNS:
        return "agent2"
    return END


def build_graph():
    """
    Construye el flujo condicional:

        agent1 ─┬─(data_complete=False)─→ END   (sigue recopilando datos)
                └─(data_complete=True) ─→ agent2 → agent3 → END

    - agent1 (Recepción):    saluda y captura datos
    - agent2 (Calificación): analiza y genera score
    - agent3 (Decisión):     redacta respuesta y decide acción
    """
    graph = StateGraph(GraphState)

    # Registrar los 3 nodos
    graph.add_node("agent1", agent1_node)
    graph.add_node("agent2", agent2_node)
    graph.add_node("agent3", agent3_node)

    # Definir el flujo: agent1 ramifica según data_complete
    graph.set_entry_point("agent1")
    graph.add_conditional_edges(
        "agent1",
        _route_after_agent1,
        {"agent2": "agent2", END: END},
    )
    graph.add_edge("agent2", "agent3")
    graph.add_edge("agent3", END)

    return graph.compile()


# Instancia global — se compila UNA vez cuando Modal importa este módulo.
# No hay estado mutable compartido entre requests: LangGraph maneja el state
# internamente por cada invoke().
APP_GRAPH = build_graph()

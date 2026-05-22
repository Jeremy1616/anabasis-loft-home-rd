"""
core/utils/history_formatter.py

Formatea el historial de conversación como texto legible para incluir
en los prompts de los agentes. Trunca a los últimos N turnos para
controlar el consumo de tokens.
"""

from typing import List, Dict


def format_history_for_prompt(
    messages: List[Dict[str, str]],
    max_turns: int = 10,
) -> str:
    """
    Convierte la lista de mensajes en texto legible para el prompt.

    Args:
        messages: lista de dicts {"role": "user"|"assistant", "content": "..."}
        max_turns: máximo de turnos a incluir (cada turno = 1 user + 1 assistant)

    Returns:
        Texto formateado, por ejemplo:
            Lead: Hola, busco un apartamento
            Asistente: ¡Bienvenido! ¿En qué zona?
            Lead: Piantini
    """
    if not messages:
        return "(sin historial previo)"

    # Tomar solo los últimos N turnos (cada turno son 2 mensajes)
    recent = messages[-max_turns * 2:] if len(messages) > max_turns * 2 else messages

    lines = []
    for msg in recent:
        # El lead es "user"; cualquier otro rol se muestra como "Asistente"
        role = "Lead" if msg.get("role") == "user" else "Asistente"
        content = msg.get("content", "")
        lines.append(f"{role}: {content}")

    return "\n".join(lines)

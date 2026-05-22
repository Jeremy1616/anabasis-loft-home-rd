# Utilidades — history_formatter, extractors, prompt_loader, json parser

Los 4 módulos auxiliares que necesitan los agentes. Todos viven en `core/utils/`.

---

## 1. `core/utils/history_formatter.py`

Convierte la lista de mensajes en texto legible para incluir en los prompts. Trunca a los últimos 10 turnos para controlar tokens.

```python
"""
core/utils/history_formatter.py

Formatea el historial de conversación como texto para incluir en prompts.
"""

from typing import List, Dict


def format_history_for_prompt(
    messages: List[Dict[str, str]],
    max_turns: int = 10
) -> str:
    """
    Convierte historial en texto legible.
    
    Args:
        messages: lista de dicts {"role": "user"|"assistant", "content": "..."}
        max_turns: máximo de turnos a incluir (cada turno = 1 user + 1 assistant)
    
    Returns:
        Texto formateado tipo:
        Lead: Hola, busco un apartamento
        Asistente: ¡Bienvenido! ¿En qué zona?
        Lead: Piantini
    """
    if not messages:
        return "(sin historial previo)"
    
    # Tomar solo los últimos N turnos (cada turno = 2 mensajes)
    recent = messages[-max_turns * 2:] if len(messages) > max_turns * 2 else messages
    
    lines = []
    for msg in recent:
        role = "Lead" if msg.get("role") == "user" else "Asistente"
        content = msg.get("content", "")
        lines.append(f"{role}: {content}")
    
    return "\n".join(lines)
```

---

## 2. `core/utils/extractors.py`

Extrae datos del mensaje del lead usando regex y matching simple. NO usa LLM — es gratis y rápido.

```python
"""
core/utils/extractors.py

Extrae datos estructurados del mensaje del lead.
Usa regex y matching contra catálogo de la agencia. Sin LLM.
"""

import re
from typing import Dict, Any


def extract_lead_data(
    message: str,
    current_data: Dict[str, Any],
    catalog: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Detecta tipo de propiedad, zona, presupuesto y plazo del mensaje.
    Solo añade datos que aún no están — no sobrescribe lo ya capturado.
    
    Args:
        message: mensaje del lead
        current_data: lead_data del state (lo ya capturado)
        catalog: agency_config["catalog"] con property_types, zones, etc.
    
    Returns:
        Nuevo dict con lead_data actualizado y campo data_complete
    """
    data = dict(current_data)
    msg_lower = message.lower()
    
    # ── Tipo de propiedad ──────────────────────────────────────────
    if "property_type" not in data:
        for pt in catalog["property_types"]:
            if pt.lower() in msg_lower:
                data["property_type"] = pt
                break
    
    # ── Zona ───────────────────────────────────────────────────────
    if "zone" not in data:
        for zone in catalog["zones"]:
            if zone.lower() in msg_lower:
                data["zone"] = zone
                break
    
    # ── Presupuesto ────────────────────────────────────────────────
    if "budget_usd" not in data:
        budget = _extract_budget(msg_lower)
        if budget:
            data["budget_usd"] = budget
    
    # ── Plazo de compra ────────────────────────────────────────────
    if "purchase_timeframe" not in data:
        timeframe = _extract_timeframe(msg_lower)
        if timeframe:
            data["purchase_timeframe"] = timeframe
    
    # ── Marcar si los 4 campos están completos ─────────────────────
    required = ["property_type", "zone", "budget_usd", "purchase_timeframe"]
    data["data_complete"] = all(field in data for field in required)
    
    return data


def _extract_budget(msg_lower: str) -> int | None:
    """Detecta presupuesto en USD. Maneja $150,000, 150k, 150 mil, etc."""
    
    # Patrón 1: $150,000 o $150000
    match = re.search(r'\$\s*(\d{1,3}(?:[,.]\d{3})+|\d{4,7})', msg_lower)
    if match:
        return int(match.group(1).replace(",", "").replace(".", ""))
    
    # Patrón 2: 150k, 200k usd
    match = re.search(r'(\d{1,4})\s*k(?:\s*(?:usd|dolares))?', msg_lower)
    if match:
        return int(match.group(1)) * 1000
    
    # Patrón 3: 150 mil, doscientos mil
    match = re.search(r'(\d{1,4})\s*mil', msg_lower)
    if match:
        return int(match.group(1)) * 1000
    
    # Patrón 4: número grande con "usd" o "dólares"
    match = re.search(r'(\d{1,3}(?:[,.]\d{3})+|\d{5,7})\s*(?:usd|dolares|dólares)', msg_lower)
    if match:
        return int(match.group(1).replace(",", "").replace(".", ""))
    
    return None


def _extract_timeframe(msg_lower: str) -> str | None:
    """Detecta urgencia de compra del mensaje."""
    
    # Inmediato
    if any(w in msg_lower for w in [
        "ya", "ahora mismo", "inmediato", "urgente", "esta semana",
        "lo antes posible", "asap", "pronto", "este mes"
    ]):
        return "Inmediato"
    
    # 1-3 meses
    if any(w in msg_lower for w in [
        "1 mes", "2 mes", "3 mes", "un mes", "dos meses", "tres meses",
        "próximo mes", "proximo mes"
    ]):
        return "1-3 meses"
    
    # 3-6 meses
    if any(w in msg_lower for w in [
        "4 mes", "5 mes", "6 mes", "seis meses", "medio año", "fin de año"
    ]):
        return "3-6 meses"
    
    # +6 meses
    if any(w in msg_lower for w in [
        "año que viene", "próximo año", "largo plazo", "más adelante",
        "el otro año"
    ]):
        return "+6 meses"
    
    return None
```

---

## 3. `core/utils/prompt_loader.py`

Carga prompts desde archivos `.txt` y reemplaza variables.

```python
"""
core/utils/prompt_loader.py

Carga prompts desde /prompts/ y sustituye placeholders {VARIABLE}.
"""

import os
from typing import Dict, Any


PROMPTS_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "prompts")
)


def load_prompt(prompt_name: str, variables: Dict[str, Any]) -> str:
    """
    Carga un prompt y sustituye sus variables.
    
    Args:
        prompt_name: nombre del archivo sin extensión (ej: "agent1_es")
        variables: dict de variables a sustituir
    
    Returns:
        Prompt con variables reemplazadas
    """
    # Whitelist de nombres permitidos (previene path traversal)
    allowed = {
        "agent1_es", "agent1_en",
        "agent2_es",
        "agent3_es"
    }
    
    if prompt_name not in allowed:
        raise ValueError(f"Prompt no permitido: {prompt_name!r}")
    
    prompt_path = os.path.join(PROMPTS_DIR, f"{prompt_name}.txt")
    
    if not os.path.exists(prompt_path):
        raise FileNotFoundError(f"No existe el prompt: {prompt_name}")
    
    with open(prompt_path, "r", encoding="utf-8") as f:
        template = f.read()
    
    # Sustituir variables tipo {NOMBRE}
    for key, value in variables.items():
        placeholder = "{" + key + "}"
        template = template.replace(placeholder, str(value))
    
    return template
```

---

## 4. JSON parser robusto (parte de `core/utils/extractors.py`)

Los LLMs a veces incluyen markdown en outputs JSON. Esta función lo limpia.

```python
import json
from typing import Any


def parse_json_output(raw: str, fallback: dict) -> dict:
    """
    Parsea JSON del modelo con tolerancia a markdown accidental.
    
    Args:
        raw: respuesta del modelo
        fallback: dict a usar si parseo falla
    
    Returns:
        dict parseado, o fallback si algo falla
    """
    if not raw or not isinstance(raw, str):
        return fallback
    
    try:
        cleaned = raw.strip()
        
        # Remover ```json y ``` si están
        if cleaned.startswith("```"):
            # Quitar primera línea (```json o ```)
            parts = cleaned.split("\n", 1)
            if len(parts) > 1:
                cleaned = parts[1]
            # Quitar última ``` si está
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
        
        cleaned = cleaned.strip()
        
        # Intentar parseo directo
        return json.loads(cleaned)
        
    except (json.JSONDecodeError, IndexError, AttributeError):
        return fallback
```

## Por qué estos módulos van separados

Cada uno tiene una responsabilidad clara:
- `history_formatter` → solo formato visual
- `extractors` → solo extracción de datos
- `prompt_loader` → solo I/O de archivos
- `parse_json_output` → solo robustez de parseo

Si necesitas mejorar la extracción de presupuestos, solo tocas `extractors.py`. Sin riesgo de romper otra cosa.

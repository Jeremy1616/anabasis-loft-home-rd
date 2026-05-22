"""
core/utils/extractors.py

Extrae datos estructurados del mensaje del lead usando regex y matching
contra el catálogo de la agencia. NO usa LLM — es gratis y rápido.

También incluye parse_json_output(): parser robusto para los outputs JSON
de los Agentes 2 y 3 (tolerante a markdown accidental del LLM).
"""

import re
import json
from typing import Dict, Any


def extract_lead_data(
    message: str,
    current_data: Dict[str, Any],
    catalog: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Detecta tipo de propiedad, zona, presupuesto y plazo del mensaje.
    Solo añade datos que aún no están — nunca sobrescribe lo ya capturado.

    Args:
        message: mensaje del lead
        current_data: lead_data del state (lo ya capturado en turnos previos)
        catalog: agency_config["catalog"] con property_types, zones, etc.

    Returns:
        Nuevo dict con lead_data actualizado y el flag data_complete
    """
    data = dict(current_data)  # copia para no mutar el state directamente
    msg_lower = message.lower()

    # ── Tipo de propiedad ─────────────────────────────────────────────────────
    if "property_type" not in data:
        for pt in catalog["property_types"]:
            if pt.lower() in msg_lower:
                data["property_type"] = pt
                break

    # ── Zona ──────────────────────────────────────────────────────────────────
    if "zone" not in data:
        for zone in catalog["zones"]:
            if zone.lower() in msg_lower:
                data["zone"] = zone
                break

    # ── Presupuesto ─────────────────────────────────────────────────────────────
    if "budget_usd" not in data:
        budget = _extract_budget(msg_lower)
        if budget:
            data["budget_usd"] = budget

    # ── Plazo de compra ───────────────────────────────────────────────────────
    if "purchase_timeframe" not in data:
        timeframe = _extract_timeframe(msg_lower)
        if timeframe:
            data["purchase_timeframe"] = timeframe

    # ── Marcar si los 4 datos clave están completos ─────────────────────────────
    required = ["property_type", "zone", "budget_usd", "purchase_timeframe"]
    data["data_complete"] = all(field in data for field in required)

    return data


def _extract_budget(msg_lower: str) -> int | None:
    """
    Detecta presupuesto en USD. Maneja formatos como:
    $150,000 / $150000 / 150k / 200k usd / 150 mil / 150000 dólares
    """
    # Patrón 1: $150,000 o $150000
    match = re.search(r'\$\s*(\d{1,3}(?:[,.]\d{3})+|\d{4,7})', msg_lower)
    if match:
        return int(match.group(1).replace(",", "").replace(".", ""))

    # Patrón 2: 150k, 200k usd
    match = re.search(r'(\d{1,4})\s*k(?:\s*(?:usd|dolares))?', msg_lower)
    if match:
        return int(match.group(1)) * 1000

    # Patrón 3: 150 mil
    match = re.search(r'(\d{1,4})\s*mil', msg_lower)
    if match:
        return int(match.group(1)) * 1000

    # Patrón 4: número grande seguido de "usd" o "dólares"
    match = re.search(r'(\d{1,3}(?:[,.]\d{3})+|\d{5,7})\s*(?:usd|dolares|dólares)', msg_lower)
    if match:
        return int(match.group(1).replace(",", "").replace(".", ""))

    return None


def _extract_timeframe(msg_lower: str) -> str | None:
    """Detecta la urgencia de compra a partir de palabras clave del mensaje."""

    # Inmediato
    if any(w in msg_lower for w in [
        "ya", "ahora mismo", "inmediato", "urgente", "esta semana",
        "lo antes posible", "asap", "pronto", "este mes",
    ]):
        return "Inmediato"

    # 1-3 meses
    if any(w in msg_lower for w in [
        "1 mes", "2 mes", "3 mes", "un mes", "dos meses", "tres meses",
        "próximo mes", "proximo mes",
    ]):
        return "1-3 meses"

    # 3-6 meses
    if any(w in msg_lower for w in [
        "4 mes", "5 mes", "6 mes", "seis meses", "medio año", "fin de año",
    ]):
        return "3-6 meses"

    # +6 meses
    if any(w in msg_lower for w in [
        "año que viene", "próximo año", "largo plazo", "más adelante",
        "el otro año",
    ]):
        return "+6 meses"

    return None


def parse_json_output(raw: str, fallback: dict) -> dict:
    """
    Parsea el JSON devuelto por un LLM con tolerancia a markdown accidental.

    Los LLMs a veces envuelven el JSON en ```json ... ``` aunque se les pida
    JSON puro. Esta función limpia esos delimitadores antes de parsear.

    Args:
        raw: respuesta cruda del modelo
        fallback: dict a devolver si el parseo falla (nunca lanza excepción)

    Returns:
        dict parseado, o el fallback si algo falla
    """
    if not raw or not isinstance(raw, str):
        return fallback

    try:
        cleaned = raw.strip()

        # Remover ```json o ``` al inicio
        if cleaned.startswith("```"):
            parts = cleaned.split("\n", 1)
            if len(parts) > 1:
                cleaned = parts[1]
            # Remover ``` de cierre
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]

        cleaned = cleaned.strip()
        return json.loads(cleaned)

    except (json.JSONDecodeError, IndexError, AttributeError):
        return fallback

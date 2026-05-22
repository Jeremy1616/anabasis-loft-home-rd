"""
core/integrations/airtable_client.py

Cliente para interactuar con Airtable desde el sistema.
Maneja rate limiting, retries y normalizacion.

NOTA: en producción, las operaciones de Airtable las hace n8n con sus nodos
nativos. Estas funciones Python son para scripts de migración, tests, análisis
offline y el sistema de aprendizaje futuro.
"""

import os
import json
import time
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime


AIRTABLE_API_KEY = os.getenv("AIRTABLE_API_KEY")
AIRTABLE_BASE_ID = os.getenv("AIRTABLE_BASE_ID")

if not AIRTABLE_API_KEY or not AIRTABLE_BASE_ID:
    raise EnvironmentError(
        "AIRTABLE_API_KEY o AIRTABLE_BASE_ID no configurados. "
        "Verificar .env o Modal secrets."
    )


HEADERS = {
    "Authorization": f"Bearer {AIRTABLE_API_KEY}",
    "Content-Type": "application/json",
}

BASE_URL = f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}"

# Rate limiting: 5 req/seg en free tier, dejamos margen
MIN_INTERVAL_SECONDS = 0.25


# ─── UTILIDADES INTERNAS ──────────────────────────────────────────────────

_last_request_time = 0


def _rate_limit():
    """Espera lo necesario para no exceder el rate limit de Airtable."""
    global _last_request_time
    elapsed = time.time() - _last_request_time
    if elapsed < MIN_INTERVAL_SECONDS:
        time.sleep(MIN_INTERVAL_SECONDS - elapsed)
    _last_request_time = time.time()


def _normalize_phone(phone: str) -> str:
    """
    Normaliza teléfono a formato +18095551234.
    Acepta variaciones como '+1 809-555-1234' y las normaliza.
    """
    cleaned = "".join(c for c in phone if c.isdigit() or c == "+")
    if not cleaned.startswith("+"):
        cleaned = "+" + cleaned
    return cleaned


def _request_with_retry(method: str, url: str, max_retries: int = 3, **kwargs):
    """Request con retry exponencial en errores 429 y 5xx."""
    _rate_limit()

    response = None
    for attempt in range(max_retries):
        response = requests.request(method, url, headers=HEADERS, **kwargs)

        if response.status_code in (200, 201):
            return response

        if response.status_code == 429:
            wait = 2 ** attempt
            print(f"[Airtable] Rate limited, esperando {wait}s")
            time.sleep(wait)
            continue

        if 500 <= response.status_code < 600:
            wait = 2 ** attempt
            print(f"[Airtable] Server error {response.status_code}, retry en {wait}s")
            time.sleep(wait)
            continue

        # Error no recuperable (4xx que no es 429)
        return response

    return response


# ─── API PÚBLICA ──────────────────────────────────────────────────────────

def get_conversation_history(phone: str) -> List[Dict[str, str]]:
    """
    Recupera el historial de conversación de un número.
    Retorna lista vacía si no hay historial previo.
    """
    phone = _normalize_phone(phone)
    filter_formula = f"{{whatsapp_number}}='{phone}'"

    url = f"{BASE_URL}/Conversaciones"
    params = {"filterByFormula": filter_formula, "maxRecords": 1}

    response = _request_with_retry("GET", url, params=params)
    if response.status_code != 200:
        return []

    records = response.json().get("records", [])
    if not records:
        return []

    history_str = records[0]["fields"].get("history", "[]")
    try:
        return json.loads(history_str)
    except json.JSONDecodeError:
        return []


# Mapea la clasificación interna del sistema al single-select (con emoji) de Airtable
CLASSIFICATION_MAP = {
    "caliente": "🔴 Caliente",
    "tibio": "🟡 Tibio",
    "frio": "🔵 Frío",
    "pendiente": "🔵 Frío",   # turnos aún recopilando datos
}


def upsert_lead(phone: str, lead_data: Dict[str, Any]) -> Optional[str]:
    """
    Crea o actualiza un lead en Airtable. Retorna el record_id de Airtable.

    lead_data esperado (la respuesta de run_graph + agency_id):
    {
        "score": 75,
        "classification": "caliente",
        "lead_data": {...},        # property_type, zone, budget_usd, ...
        "qualification": {...},    # score_breakdown, objections, buying_signals
        "advisor_summary": "...",
        "action": "notify_advisor",
        "current_message": "...",
        "agency_id": "loft_home_rd"
    }
    """
    phone = _normalize_phone(phone)
    now_iso = datetime.utcnow().isoformat() + "Z"

    lead_info = lead_data.get("lead_data", {})
    qual = lead_data.get("qualification", {})

    fields = {
        "whatsapp_number": phone,
        "agency_id": lead_data.get("agency_id", "unknown"),
        "score": int(lead_data.get("score", 0)),
        "classification": CLASSIFICATION_MAP.get(
            lead_data.get("classification", "frio"), "🔵 Frío"
        ),
        "last_message": (lead_data.get("current_message", "") or "")[:1000],
        "last_interaction": now_iso,
        "asesor_summary": lead_data.get("advisor_summary", ""),
        "asesor_notified": lead_data.get("action") == "notify_advisor",
    }

    # Campos opcionales del lead_data (solo si tienen valor)
    if lead_info.get("property_type"):
        fields["property_type"] = lead_info["property_type"]
    if lead_info.get("zone"):
        fields["zone"] = lead_info["zone"]
    if lead_info.get("budget_usd") is not None:
        fields["budget_usd"] = int(lead_info["budget_usd"])
    if lead_info.get("purchase_timeframe"):
        fields["purchase_timeframe"] = lead_info["purchase_timeframe"]

    if "score_breakdown" in qual:
        fields["score_breakdown_json"] = json.dumps(qual["score_breakdown"], ensure_ascii=False)
    if "objections" in qual:
        fields["objections"] = json.dumps(qual["objections"], ensure_ascii=False)
    if "buying_signals" in qual:
        fields["buying_signals"] = json.dumps(qual["buying_signals"], ensure_ascii=False)

    # Buscar si el lead ya existe
    search_params = {"filterByFormula": f"{{whatsapp_number}}='{phone}'", "maxRecords": 1}
    search_response = _request_with_retry("GET", f"{BASE_URL}/Leads", params=search_params)
    if search_response.status_code != 200:
        print(f"[Airtable] Error al buscar lead: {search_response.status_code}")
        return None

    existing = search_response.json().get("records", [])

    if existing:
        record_id = existing[0]["id"]
        prev_count = existing[0]["fields"].get("conversation_count", 0)
        fields["conversation_count"] = prev_count + 1

        update_response = _request_with_retry(
            "PATCH", f"{BASE_URL}/Leads/{record_id}", json={"fields": fields}
        )
        if update_response.status_code == 200:
            return record_id
        print(f"[Airtable] Error update: {update_response.status_code}")
        return None

    # Crear nuevo
    fields["first_contact"] = now_iso
    fields["conversation_count"] = 1
    fields["status"] = "Nuevo"
    fields["outcome"] = "pendiente"

    create_response = _request_with_retry(
        "POST", f"{BASE_URL}/Leads", json={"records": [{"fields": fields}]}
    )
    if create_response.status_code == 200:
        return create_response.json()["records"][0]["id"]
    print(f"[Airtable] Error create: {create_response.status_code}")
    return None


def save_conversation(
    phone: str,
    history: List[Dict[str, str]],
    tokens_used: int = 0,
    cost_usd: float = 0.0,
) -> bool:
    """Guarda (crea o actualiza) el historial completo de conversación."""
    phone = _normalize_phone(phone)
    now_iso = datetime.utcnow().isoformat() + "Z"

    fields = {
        "whatsapp_number": phone,
        "history": json.dumps(history, ensure_ascii=False),
        "token_count": int(tokens_used),
        "cost_usd": float(cost_usd),
        "last_updated": now_iso,
        "turns": len(history) // 2,
    }

    search_params = {"filterByFormula": f"{{whatsapp_number}}='{phone}'", "maxRecords": 1}
    search_response = _request_with_retry("GET", f"{BASE_URL}/Conversaciones", params=search_params)
    if search_response.status_code != 200:
        return False

    existing = search_response.json().get("records", [])

    if existing:
        record_id = existing[0]["id"]
        update_response = _request_with_retry(
            "PATCH", f"{BASE_URL}/Conversaciones/{record_id}", json={"fields": fields}
        )
        return update_response.status_code == 200

    create_response = _request_with_retry(
        "POST", f"{BASE_URL}/Conversaciones", json={"records": [{"fields": fields}]}
    )
    return create_response.status_code == 200


def get_agency_from_airtable(agency_id: str) -> Optional[Dict]:
    """
    Recupera config de agencia desde la tabla Agencias.
    NOTA: la fuente de verdad son los archivos JSON en config/agencies/.
    Esta función es útil solo para visualización o auditoría.
    """
    filter_formula = f"{{agency_id}}='{agency_id}'"
    url = f"{BASE_URL}/Agencias"
    params = {"filterByFormula": filter_formula, "maxRecords": 1}

    response = _request_with_retry("GET", url, params=params)
    if response.status_code != 200:
        return None

    records = response.json().get("records", [])
    if not records:
        return None

    config_str = records[0]["fields"].get("config_json", "{}")
    try:
        return json.loads(config_str)
    except json.JSONDecodeError:
        return None

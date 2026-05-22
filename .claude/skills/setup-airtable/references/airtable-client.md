# Airtable Client — `core/integrations/airtable_client.py`

Cliente Python que el sistema usa para leer y escribir leads. Único punto de contacto con Airtable.

## Por qué un cliente dedicado

En lugar de hacer `requests.post()` regados por todo el código, todas las operaciones con Airtable pasan por este módulo. Beneficios:

1. **Un solo lugar para cambiar** si Airtable cambia su API
2. **Manejo de rate limiting centralizado** (5 req/seg en free tier)
3. **Normalización de teléfonos consistente**
4. **Retries automáticos** ante fallos de red
5. **Testing** — fácil de mockear

## Archivo completo

```python
"""
core/integrations/airtable_client.py

Cliente para interactuar con Airtable desde el sistema.
Maneja rate limiting, retries y normalizacion.
"""

import os
import json
import time
import re
import requests
from typing import Dict, List, Optional, Any
from datetime import datetime
from urllib.parse import quote


AIRTABLE_API_KEY = os.getenv("AIRTABLE_API_KEY")
AIRTABLE_BASE_ID = os.getenv("AIRTABLE_BASE_ID")

if not AIRTABLE_API_KEY or not AIRTABLE_BASE_ID:
    raise EnvironmentError(
        "AIRTABLE_API_KEY o AIRTABLE_BASE_ID no configurados. "
        "Verificar .env o Modal secrets."
    )


HEADERS = {
    "Authorization": f"Bearer {AIRTABLE_API_KEY}",
    "Content-Type": "application/json"
}

BASE_URL = f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}"

# Rate limiting: 5 req/seg en free tier, dejamos margen
MIN_INTERVAL_SECONDS = 0.25


# ─── UTILIDADES INTERNAS ──────────────────────────────────────────────────

_last_request_time = 0

def _rate_limit():
    """Espera lo necesario para no exceder rate limit."""
    global _last_request_time
    elapsed = time.time() - _last_request_time
    if elapsed < MIN_INTERVAL_SECONDS:
        time.sleep(MIN_INTERVAL_SECONDS - elapsed)
    _last_request_time = time.time()


def _normalize_phone(phone: str) -> str:
    """
    Normaliza telefono a formato +18095551234.
    Acepta variaciones como '+1 809-555-1234' y las normaliza.
    """
    cleaned = ''.join(c for c in phone if c.isdigit() or c == '+')
    if not cleaned.startswith('+'):
        cleaned = '+' + cleaned
    return cleaned


def _request_with_retry(method: str, url: str, max_retries: int = 3, **kwargs):
    """Request con retry exponencial en errores 429 y 5xx."""
    _rate_limit()

    for attempt in range(max_retries):
        response = requests.request(method, url, headers=HEADERS, **kwargs)

        if response.status_code in (200, 201):
            return response

        if response.status_code == 429:
            # Rate limited - esperar y retry
            wait = 2 ** attempt
            print(f"[Airtable] Rate limited, esperando {wait}s")
            time.sleep(wait)
            continue

        if 500 <= response.status_code < 600:
            # Server error - retry
            wait = 2 ** attempt
            print(f"[Airtable] Server error {response.status_code}, retry en {wait}s")
            time.sleep(wait)
            continue

        # Error no recuperable
        return response

    return response


# ─── API PUBLICA ──────────────────────────────────────────────────────────

def get_conversation_history(phone: str) -> List[Dict[str, str]]:
    """
    Recupera el historial de conversacion de un numero.
    Retorna lista vacia si no hay historial previo.
    """
    phone = _normalize_phone(phone)
    filter_formula = f"{{whatsapp_number}}='{phone}'"

    url = f"{BASE_URL}/Conversaciones"
    params = {
        "filterByFormula": filter_formula,
        "maxRecords": 1
    }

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


def upsert_lead(phone: str, lead_data: Dict[str, Any]) -> Optional[str]:
    """
    Crea o actualiza un lead en Airtable.
    Retorna el record_id de Airtable.

    lead_data esperado:
    {
        "score": 75,
        "classification": "caliente",
        "lead_data": {...},  # property_type, zone, etc.
        "qualification": {...},  # score_breakdown, objections, etc.
        "advisor_summary": "...",
        "action": "notify_advisor",
        "current_message": "...",
        "agency_id": "loft_home_rd"
    }
    """
    phone = _normalize_phone(phone)
    now_iso = datetime.utcnow().isoformat() + "Z"

    # Mapear de la respuesta del grafo a campos de Airtable
    lead_info = lead_data.get("lead_data", {})
    qual = lead_data.get("qualification", {})

    classification_map = {
        "caliente": "🔴 Caliente",
        "tibio": "🟡 Tibio",
        "frio": "🔵 Frío"
    }

    fields = {
        "whatsapp_number": phone,
        "agency_id": lead_data.get("agency_id", "unknown"),
        "score": int(lead_data.get("score", 0)),
        "classification": classification_map.get(
            lead_data.get("classification", "frio"),
            "🔵 Frío"
        ),
        "last_message": lead_data.get("current_message", "")[:1000],
        "last_interaction": now_iso,
        "asesor_summary": lead_data.get("advisor_summary", ""),
        "asesor_notified": lead_data.get("action") == "notify_advisor",
    }

    # Campos opcionales del lead_data
    if "property_type" in lead_info:
        fields["property_type"] = lead_info["property_type"]
    if "zone" in lead_info:
        fields["zone"] = lead_info["zone"]
    if "budget_usd" in lead_info:
        fields["budget_usd"] = int(lead_info["budget_usd"])
    if "purchase_timeframe" in lead_info:
        fields["purchase_timeframe"] = lead_info["purchase_timeframe"]

    # Score breakdown si existe
    if "score_breakdown" in qual:
        fields["score_breakdown_json"] = json.dumps(qual["score_breakdown"])

    # Objections y buying signals
    if "objections" in qual:
        fields["objections"] = json.dumps(qual["objections"], ensure_ascii=False)
    if "buying_signals" in qual:
        fields["buying_signals"] = json.dumps(qual["buying_signals"], ensure_ascii=False)

    # Buscar si el lead ya existe
    search_params = {
        "filterByFormula": f"{{whatsapp_number}}='{phone}'",
        "maxRecords": 1
    }
    search_response = _request_with_retry(
        "GET", f"{BASE_URL}/Leads", params=search_params
    )

    if search_response.status_code != 200:
        print(f"[Airtable] Error al buscar lead: {search_response.status_code}")
        return None

    existing = search_response.json().get("records", [])

    if existing:
        # Update
        record_id = existing[0]["id"]
        prev_count = existing[0]["fields"].get("conversation_count", 0)
        fields["conversation_count"] = prev_count + 1

        update_response = _request_with_retry(
            "PATCH",
            f"{BASE_URL}/Leads/{record_id}",
            json={"fields": fields}
        )

        if update_response.status_code == 200:
            return record_id
        else:
            print(f"[Airtable] Error update: {update_response.status_code}")
            return None
    else:
        # Create
        fields["first_contact"] = now_iso
        fields["conversation_count"] = 1
        fields["status"] = "Nuevo"
        fields["outcome"] = "pendiente"

        create_response = _request_with_retry(
            "POST",
            f"{BASE_URL}/Leads",
            json={"records": [{"fields": fields}]}
        )

        if create_response.status_code == 200:
            return create_response.json()["records"][0]["id"]
        else:
            print(f"[Airtable] Error create: {create_response.status_code}")
            return None


def save_conversation(
    phone: str,
    history: List[Dict[str, str]],
    tokens_used: int = 0,
    cost_usd: float = 0.0
) -> bool:
    """
    Guarda el historial completo de conversacion.
    """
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

    # Buscar si existe
    search_params = {
        "filterByFormula": f"{{whatsapp_number}}='{phone}'",
        "maxRecords": 1
    }
    search_response = _request_with_retry(
        "GET", f"{BASE_URL}/Conversaciones", params=search_params
    )

    if search_response.status_code != 200:
        return False

    existing = search_response.json().get("records", [])

    if existing:
        record_id = existing[0]["id"]
        update_response = _request_with_retry(
            "PATCH",
            f"{BASE_URL}/Conversaciones/{record_id}",
            json={"fields": fields}
        )
        return update_response.status_code == 200
    else:
        create_response = _request_with_retry(
            "POST",
            f"{BASE_URL}/Conversaciones",
            json={"records": [{"fields": fields}]}
        )
        return create_response.status_code == 200


def get_agency_from_airtable(agency_id: str) -> Optional[Dict]:
    """
    Recupera config de agencia desde la tabla Agencias.
    NOTA: La fuente de verdad son los archivos JSON. Esta funcion es
    util solo para visualizacion o auditoria.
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
```

## Decisiones de diseño explicadas

**Rate limiting con variable global**
Usar `_last_request_time` como variable de módulo evita pasarla por todos los métodos. Es thread-safe para el uso desde Modal porque cada request crea su propio proceso.

**Retry exponencial solo en 429 y 5xx**
- 429 = rate limit → esperar
- 5xx = error del servidor → retry
- 4xx (excepto 429) = error nuestro → NO retry, fallar rápido

**Phone normalization en cada función pública**
Es defensivo. Si n8n manda `8095551234` sin código de país, el sistema lo normaliza a `+8095551234` (que es inválido pero al menos formato consistente). El validador en security.py rechaza estos antes de llegar acá, pero por las dudas.

**Truncar `last_message` a 1000 chars**
Airtable acepta hasta 100,000 chars en multilineText, pero mensajes muy largos hacen el dashboard ilegible. 1000 es razonable.

**`get_agency_from_airtable` es opcional**
La fuente real de config son los `.json` en `config/agencies/`. Esta función solo existe para que un script de auditoría pueda verificar que ambos están sincronizados.

## Cómo lo usa el resto del sistema

Desde n8n (NO desde Modal):

```javascript
// Después de recibir la respuesta de Modal, n8n hace:
// 1. Actualizar el lead en Airtable
// 2. Guardar el historial
// 3. Si action=notify_advisor, mandar WhatsApp al asesor
```

Desde Python (solo para scripts de migración o tests):

```python
from core.integrations.airtable_client import upsert_lead, get_conversation_history

history = get_conversation_history("+18095551234")
print(f"Lead tiene {len(history)} mensajes previos")
```

**El sistema en producción no usa estas funciones desde Modal** — Modal devuelve el resultado a n8n, y n8n hace las operaciones de Airtable usando sus nodos nativos. Estas funciones Python son para:
- Scripts de migración
- Tests
- Análisis offline
- Sistema de aprendizaje futuro

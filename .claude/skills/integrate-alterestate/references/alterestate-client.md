# AlterEstate Client — `core/integrations/alterestate.py`

Cliente Python para crear leads en AlterEstate desde el sistema Anabasis.

## Archivo completo

```python
"""
core/integrations/alterestate.py

Cliente para crear leads en AlterEstate CRM.

Diseñado con:
- Timeouts agresivos (no bloquear si AlterEstate cae)
- Retry exponencial en errores transitorios
- Logging sin datos sensibles
- Fail-safe: si AlterEstate falla, el sistema principal sigue funcionando
"""

import os
import json
import time
import hashlib
import httpx
from typing import Dict, Optional, Any


ALTERESTATE_API_URL = os.getenv(
    "ALTERESTATE_API_URL",
    "https://api.alterestate.com/v1"  # default, se confirma con el cliente
)
ALTERESTATE_API_KEY = os.getenv("ALTERESTATE_API_KEY")
ALTERESTATE_COMPANY_ID = os.getenv("ALTERESTATE_COMPANY_ID")

# Solo crear leads en AlterEstate si son tibios o calientes
MIN_SCORE_FOR_CRM = 40


# ─── FUNCIONES PÚBLICAS ───────────────────────────────────────────────────

def create_lead_in_alterestate(graph_output: dict) -> Optional[str]:
    """
    Crea un lead en AlterEstate basado en el output del grafo LangGraph.

    Args:
        graph_output: respuesta de run_graph() del sistema.
            Estructura esperada:
            {
                "score": int,
                "classification": "caliente" | "tibio" | "frio",
                "lead_data": {...},
                "qualification": {...},
                "advisor_summary": str,
                "current_message": str,
                "lead_phone": str
            }

    Returns:
        ID del lead creado en AlterEstate, o None si:
        - El lead es frío (no se crea)
        - Falló la creación (se loguea pero no se propaga)
    """
    # Verificar credenciales configuradas
    if not ALTERESTATE_API_KEY:
        _log("[AlterEstate] No configurado, skip")
        return None

    # Solo crear si tibio o caliente
    score = graph_output.get("score", 0)
    if score < MIN_SCORE_FOR_CRM:
        _log(f"[AlterEstate] Score {score} bajo umbral, skip")
        return None

    # Mapear al formato de AlterEstate
    payload = _map_to_alterestate_format(graph_output)

    # Intentar crear con retry
    return _create_with_retry(payload, phone=graph_output.get("lead_phone", ""))


def find_lead_by_phone(phone: str) -> Optional[dict]:
    """
    Busca si un lead ya existe en AlterEstate por número de teléfono.
    Útil para idempotencia — evitar duplicados.

    Returns:
        Dict con datos del lead si existe, None si no.
    """
    if not ALTERESTATE_API_KEY:
        return None

    headers = {"Authorization": f"Bearer {ALTERESTATE_API_KEY}"}
    url = f"{ALTERESTATE_API_URL}/leads"
    params = {"phone": phone}

    try:
        with httpx.Client(timeout=10.0) as client:
            response = client.get(url, headers=headers, params=params)

        if response.status_code == 200:
            results = response.json().get("results", [])
            return results[0] if results else None

    except (httpx.TimeoutException, httpx.RequestError) as e:
        _log(f"[AlterEstate] Error en find_lead_by_phone: {type(e).__name__}")

    return None


# ─── FUNCIONES INTERNAS ───────────────────────────────────────────────────

def _map_to_alterestate_format(graph_output: dict) -> dict:
    """
    Convierte la respuesta del grafo al formato esperado por AlterEstate.

    NOTA: Los nombres exactos de campos de AlterEstate dependen del schema
    que confirme el cliente. Ajustar acá cuando se reciba la documentación
    oficial.
    """
    lead_data = graph_output.get("lead_data", {})
    qualification = graph_output.get("qualification", {})

    # Campos básicos (esperados en cualquier CRM)
    payload = {
        "name": lead_data.get("name") or "Lead WhatsApp",
        "phone": graph_output.get("lead_phone", ""),
        "source": "WhatsApp IA - Anabasis",
        "notes": graph_output.get("advisor_summary", ""),
    }

    # Email si existe
    if lead_data.get("email"):
        payload["email"] = lead_data["email"]

    # Datos del catálogo de interés
    if lead_data.get("property_type"):
        payload["interested_in"] = lead_data["property_type"]

    if lead_data.get("zone"):
        payload["preferred_zone"] = lead_data["zone"]

    if lead_data.get("budget_usd"):
        budget = lead_data["budget_usd"]
        payload["budget_min"] = max(0, budget - 20000)
        payload["budget_max"] = budget + 20000
        payload["budget"] = budget

    if lead_data.get("purchase_timeframe"):
        payload["urgency"] = lead_data["purchase_timeframe"]

    # Campos custom (si AlterEstate los soporta — confirmar con cliente)
    payload["custom_fields"] = {
        "ai_score": qualification.get("score", 0),
        "ai_classification": qualification.get("classification", "frio"),
        "ai_qualified": True,
        "ai_urgency_level": qualification.get("urgency_level", "media"),
        "buying_signals": ", ".join(qualification.get("buying_signals", [])[:3]),
    }

    # Company ID si AlterEstate lo requiere
    if ALTERESTATE_COMPANY_ID:
        payload["company_id"] = int(ALTERESTATE_COMPANY_ID)

    return payload


def _create_with_retry(payload: dict, phone: str, max_attempts: int = 3) -> Optional[str]:
    """
    Crea el lead con retry exponencial en errores 5xx y timeouts.
    No retry en 4xx (errores nuestros, no se arreglan con esperar).
    """
    headers = {
        "Authorization": f"Bearer {ALTERESTATE_API_KEY}",
        "Content-Type": "application/json"
    }
    url = f"{ALTERESTATE_API_URL}/leads"

    phone_hash = _hash_phone(phone)

    for attempt in range(1, max_attempts + 1):
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(url, json=payload, headers=headers)

            # Éxito
            if response.status_code in (200, 201):
                lead_id = response.json().get("id") or response.json().get("uid")
                _log(f"[AlterEstate] Lead creado phone_hash={phone_hash} id={lead_id}")
                return str(lead_id) if lead_id else None

            # 4xx — error nuestro, no retry
            if 400 <= response.status_code < 500:
                _log(f"[AlterEstate] Error {response.status_code} phone_hash={phone_hash} - no retry")
                _log_response_safe(response)
                return None

            # 5xx — error de AlterEstate, retry con backoff
            if response.status_code >= 500:
                wait = 2 ** (attempt - 1)  # 1s, 2s, 4s
                _log(f"[AlterEstate] 5xx attempt {attempt}/{max_attempts}, retry en {wait}s")
                time.sleep(wait)
                continue

        except httpx.TimeoutException:
            wait = 2 ** (attempt - 1)
            _log(f"[AlterEstate] Timeout attempt {attempt}/{max_attempts}, retry en {wait}s")
            time.sleep(wait)
            continue

        except httpx.RequestError as e:
            _log(f"[AlterEstate] RequestError: {type(e).__name__}")
            return None

    # Todos los intentos fallaron
    _log(f"[AlterEstate] FALLO TOTAL phone_hash={phone_hash} despues de {max_attempts} intentos")
    return None


def _hash_phone(phone: str) -> str:
    """Hash corto del teléfono para logs (privacidad)."""
    return hashlib.sha256(phone.encode()).hexdigest()[:8]


def _log(msg: str) -> None:
    """Wrapper de print para que Modal lo capture en sus logs."""
    from datetime import datetime
    timestamp = datetime.utcnow().isoformat()
    print(f"[{timestamp}] {msg}")


def _log_response_safe(response: httpx.Response) -> None:
    """
    Logea info del response SIN exponer datos sensibles.
    Solo status y primeros 200 chars del body de error.
    """
    body_preview = response.text[:200] if response.text else "(empty)"
    _log(f"[AlterEstate] Response body preview: {body_preview}")
```

---

## Por qué cada decisión

**`MIN_SCORE_FOR_CRM = 40`** — Los leads fríos no van al CRM. Si Loft Home RD prefiere que TODOS vayan, cambiar a 0. Pero el default conservador es no inundar AlterEstate.

**`timeout=10.0` en cada request** — Si AlterEstate tarda más de 10 segundos, abortar. El sistema principal NO debe bloquearse por el CRM.

**Retry solo en 5xx y timeouts** — Errores 4xx (400, 401, 422) son problemas del payload o credenciales. Reintentar no los arregla. Solo retry en errores que sí pueden ser transitorios.

**Hash del teléfono en logs** — Los logs de Modal pueden ser vistos por su staff de soporte. NO queremos exponer números reales de leads. El hash permite trazar el mismo lead a través de logs sin revelar el número.

**`_log_response_safe` con preview de 200 chars** — Suficiente para debuggear errores de validación, pero no expone PII si AlterEstate accidentalmente devuelve datos en el error.

**`find_lead_by_phone` para idempotencia** — Si el mismo número escribe múltiples veces, queremos UN solo lead en AlterEstate que se actualiza, no N leads duplicados. Usar antes de crear si AlterEstate no maneja deduplicación automática.

---

## Variables de entorno necesarias

```env
# Endpoint base de la API
ALTERESTATE_API_URL=https://api.alterestate.com/v1

# Credenciales
ALTERESTATE_API_KEY=xxx-xxx-xxx-xxx-xxx

# Identificador de la empresa cliente (opcional, depende del schema)
ALTERESTATE_COMPANY_ID=12345
```

---

## Cómo se invoca desde el sistema

Esta función NO se llama desde el Agente 3 directamente. Se llama después de que `run_graph` retorne, en uno de dos lugares:

**Opción A — Desde n8n (recomendada)**

n8n recibe la respuesta de Modal, evalúa si `score >= 40`, y hace POST a AlterEstate. Más detalles en `references/integration-flow.md`.

**Opción B — Desde el endpoint Modal**

Modificar `api/modal_endpoint.py` para llamar a `create_lead_in_alterestate(result)` después de `run_graph`:

```python
result = endpoint.run.remote(payload)

# Crear en AlterEstate si aplica (no bloquear si falla)
try:
    crm_id = create_lead_in_alterestate(result)
    if crm_id:
        result["alterestate_lead_id"] = crm_id
except Exception as e:
    log_internal_error(e, {"phone": payload.get("lead_phone")})

return JSONResponse(content=result)
```

Esto añade ~500ms al request total. Aceptable para el MVP.

---

## Test rápido en local

Una vez configuradas las variables de entorno:

```python
from core.integrations.alterestate import create_lead_in_alterestate

# Simular output del grafo
fake_graph_output = {
    "score": 75,
    "classification": "caliente",
    "lead_phone": "+18095559999",
    "lead_data": {
        "property_type": "apartamento",
        "zone": "Piantini",
        "budget_usd": 150000,
        "purchase_timeframe": "Inmediato"
    },
    "qualification": {
        "score": 75,
        "classification": "caliente",
        "urgency_level": "alta",
        "buying_signals": ["pre-aprobado", "urgencia trabajo"]
    },
    "advisor_summary": "Lead caliente - apartamento Piantini $150K, urgente por trabajo"
}

lead_id = create_lead_in_alterestate(fake_graph_output)
print(f"Lead creado: {lead_id}")
```

Verificar en el dashboard de AlterEstate que el lead aparece con todos los datos correctos. Borrarlo manualmente cuando termines el test.

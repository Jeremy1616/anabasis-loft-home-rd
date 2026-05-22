# Security Patterns — Implementación Completa

Implementación de referencia para `core/utils/security.py`. Copiar adaptando a la estructura del proyecto.

## Archivo completo

```python
"""
core/utils/security.py

Capa de seguridad del sistema Anabasis.
TODO endpoint público debe pasar por sanitize_payload() antes de procesar.
"""

import hmac
import hashlib
import os
import re
import json
import traceback
from datetime import datetime
from typing import Any


# ─── CONSTANTES DE LÍMITES ───────────────────────────────────────────────
# Si necesitás ajustar, cambiá acá, no en if statements regados.

MAX_MESSAGE_LENGTH = 4000          # chars por mensaje del lead
MAX_HISTORY_TURNS = 20             # turnos máximos en historial
MAX_HISTORY_CHARS = 40000          # chars totales del historial completo
ALLOWED_AGENCY_IDS = {             # whitelist explícita
    "loft_home_rd",
    "test_agency",
}

# Regex pre-compilados (más rápido que recompilar cada llamada)
PHONE_REGEX = re.compile(r'^\+\d{7,15}$')
AGENCY_ID_REGEX = re.compile(r'^[a-z0-9_]+$')


# ─── AUTENTICACIÓN ───────────────────────────────────────────────────────

def verify_request_token(token: str) -> bool:
    """
    Verifica que el request viene de n8n usando shared secret.
    
    IMPORTANTE: usa hmac.compare_digest, NUNCA == directo.
    `==` es vulnerable a timing attacks porque retorna apenas detecta
    diferencia. `compare_digest` siempre compara todo el string.
    """
    expected = os.getenv("N8N_SHARED_SECRET", "")
    if not expected or not token:
        return False
    return hmac.compare_digest(token, expected)


def verify_meta_signature(body_raw: bytes, signature_header: str) -> bool:
    """
    Verifica que el webhook viene realmente de Meta.
    
    Meta firma cada webhook con HMAC-SHA256 usando el App Secret.
    Sin esta verificación, cualquiera puede enviar POSTs falsos
    simulando ser WhatsApp.
    
    El header viene como: "sha256=<hex_hash>"
    """
    app_secret = os.getenv("META_APP_SECRET", "")
    if not app_secret or not signature_header:
        return False
    
    if not signature_header.startswith("sha256="):
        return False
    
    received_sig = signature_header.split("=", 1)[1]
    expected_sig = hmac.new(
        app_secret.encode(),
        body_raw,
        hashlib.sha256
    ).hexdigest()
    
    return hmac.compare_digest(received_sig, expected_sig)


# ─── SANITIZACIÓN ─────────────────────────────────────────────────────────

def sanitize_agency_id(agency_id: str) -> str:
    """
    Whitelist + regex para prevenir path traversal.
    
    Lanza ValueError si el agency_id no está en la whitelist o
    contiene caracteres peligrosos.
    """
    if not isinstance(agency_id, str):
        raise ValueError("agency_id debe ser string")
    
    cleaned = agency_id.lower().strip()
    
    # Regex: solo letras minúsculas, dígitos y guión bajo
    if not AGENCY_ID_REGEX.match(cleaned):
        raise ValueError(f"agency_id con caracteres inválidos: {agency_id!r}")
    
    # Whitelist explícita
    if cleaned not in ALLOWED_AGENCY_IDS:
        raise ValueError(f"agency_id no reconocido: {agency_id!r}")
    
    return cleaned


def sanitize_phone(phone: str) -> str:
    """
    Valida formato E.164: + seguido de 7-15 dígitos.
    
    Acepta: +18095551234, +18297755427
    Rechaza: 18095551234 (sin +), +180 (corto), +1-809-555-1234 (guiones)
    """
    if not isinstance(phone, str):
        raise ValueError("lead_phone debe ser string")
    
    cleaned = phone.strip()
    if not PHONE_REGEX.match(cleaned):
        raise ValueError(f"lead_phone con formato inválido: {phone!r}")
    
    return cleaned


def sanitize_message(message: str) -> str:
    """
    Valida y limpia el mensaje del lead.
    
    No hace falta sanitizar HTML/SQL porque el mensaje va al LLM,
    no a una base de datos directa. El riesgo principal es el tamaño.
    """
    if not isinstance(message, str):
        raise ValueError("current_message debe ser string")
    
    cleaned = message.strip()
    if not cleaned:
        raise ValueError("current_message vacío")
    
    if len(cleaned) > MAX_MESSAGE_LENGTH:
        raise ValueError(
            f"current_message excede {MAX_MESSAGE_LENGTH} chars "
            f"(recibido: {len(cleaned)})"
        )
    
    return cleaned


def sanitize_history(history: Any) -> list:
    """
    Valida historial y lo trunca si es necesario.
    
    Si excede MAX_HISTORY_TURNS, se trunca silenciosamente a los
    últimos turnos (más relevantes). Si excede MAX_HISTORY_CHARS,
    lanza error porque indica abuso.
    """
    # Aceptar tanto lista como string JSON
    if isinstance(history, str):
        try:
            history = json.loads(history)
        except json.JSONDecodeError:
            history = []
    
    if not isinstance(history, list):
        raise ValueError("history debe ser lista o JSON string")
    
    # Truncar turnos excesivos (no es ataque, puede ser conversación larga)
    if len(history) > MAX_HISTORY_TURNS * 2:
        history = history[-(MAX_HISTORY_TURNS * 2):]
    
    # Contar caracteres totales
    total_chars = sum(
        len(str(m.get("content", "")))
        for m in history
        if isinstance(m, dict)
    )
    
    if total_chars > MAX_HISTORY_CHARS:
        raise ValueError(
            f"historial excede {MAX_HISTORY_CHARS} chars totales "
            f"(recibido: {total_chars})"
        )
    
    return history


def sanitize_payload(payload: dict) -> dict:
    """
    Punto de entrada único — valida TODO el payload del request.
    
    Si algo falla, lanza ValueError con detalle interno.
    El endpoint debe capturar y convertir a HTTPException 422.
    """
    if not isinstance(payload, dict):
        raise ValueError("payload debe ser dict")
    
    return {
        "current_message": sanitize_message(payload.get("current_message", "")),
        "lead_phone": sanitize_phone(payload.get("lead_phone", "")),
        "history": sanitize_history(payload.get("history", [])),
        "agency_id": sanitize_agency_id(payload.get("agency_id", "loft_home_rd")),
        "lead_id": payload.get("lead_id"),  # opcional, sin validación dura
    }


# ─── MANEJO SEGURO DE ERRORES ─────────────────────────────────────────────

def log_internal_error(exception: Exception, context: dict = None) -> None:
    """
    Log detallado para uso interno SOLAMENTE.
    Modal captura stdout automáticamente.
    """
    ctx = context or {}
    timestamp = datetime.utcnow().isoformat()
    tb = traceback.format_exc()
    
    # Hash del mensaje en lugar del mensaje completo (privacidad)
    msg = ctx.get("message", "")
    msg_hash = hashlib.sha256(msg.encode()).hexdigest()[:12] if msg else "n/a"
    
    phone = ctx.get("phone", "n/a")
    
    print(
        f"[ERROR] {timestamp} | phone={phone} | msg_hash={msg_hash} | "
        f"type={type(exception).__name__}\n{tb}"
    )


def safe_error_response(exception: Exception, lead_phone: str = None) -> dict:
    """
    Genera response seguro al cliente — sin información interna.
    
    El detalle se logea internamente, al cliente solo se le dice
    que hubo un error genérico.
    """
    log_internal_error(exception, {"phone": lead_phone})
    
    return {
        "success": False,
        "error": "Error interno del sistema",
        "reply": "Disculpe, hubo un inconveniente técnico. Por favor intente nuevamente.",
        "action": "save_history",
        "score": 0,
        "classification": "frio"
    }
```

## Tests inline para validar

Una vez creado el archivo, este snippet en el REPL verifica que funciona:

```python
from core.utils.security import (
    sanitize_agency_id, sanitize_phone, sanitize_message, sanitize_payload
)

# Estos deben funcionar
assert sanitize_agency_id("loft_home_rd") == "loft_home_rd"
assert sanitize_phone("+18095551234") == "+18095551234"

# Estos deben lanzar ValueError
import pytest
with pytest.raises(ValueError):
    sanitize_agency_id("../../../etc/passwd")
with pytest.raises(ValueError):
    sanitize_agency_id("loft_home_rd; rm -rf /")
with pytest.raises(ValueError):
    sanitize_phone("not_a_phone")
with pytest.raises(ValueError):
    sanitize_message("x" * 5000)
```

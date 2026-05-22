"""
core/utils/security.py

Capa de seguridad del sistema Anabasis.
Todo endpoint público debe pasar por sanitize_payload() antes de procesar
cualquier dato que venga del exterior.

Cinco amenazas que cierra este módulo:
  1. Endpoint sin autenticación    → verify_request_token()
  2. Path traversal en agency_id   → sanitize_agency_id()
  3. Mensajes/historial gigantes    → sanitize_message(), sanitize_history()
  4. Errores que filtran internos   → safe_error_response()
  5. Webhooks Meta no verificados   → verify_meta_signature()
"""

import hmac
import hashlib
import os
import re
import json
import traceback
from datetime import datetime
from typing import Any


# ─── CONSTANTES DE LÍMITES ────────────────────────────────────────────────────
# Ajustar acá, no en if-statements regados por el código.

MAX_MESSAGE_LENGTH = 4000          # chars máximos por mensaje del lead
MAX_HISTORY_TURNS  = 20            # turnos máximos en historial
MAX_HISTORY_CHARS  = 40_000        # chars totales del historial completo

# Whitelist explícita — si agregas una agencia real, añadirla acá también
ALLOWED_AGENCY_IDS: set[str] = {
    "loft_home_rd",
    "test_agency",
}

# Regex pre-compilados: más rápido que recompilar en cada llamada
PHONE_REGEX     = re.compile(r'^\+\d{7,15}$')
AGENCY_ID_REGEX = re.compile(r'^[a-z0-9_]+$')   # solo minúsculas, dígitos, guión bajo


# ─── AUTENTICACIÓN ────────────────────────────────────────────────────────────

def verify_request_token(token: str) -> bool:
    """
    Verifica que el request viene de n8n usando el shared secret.

    CRÍTICO: usa hmac.compare_digest, NUNCA == directo.
    El operador == retorna False en cuanto encuentra la primera diferencia,
    lo que permite medir tiempos y deducir el secret carácter a carácter
    (timing attack). compare_digest siempre compara la cadena completa.
    """
    expected = os.getenv("N8N_SHARED_SECRET", "")
    if not expected or not token:
        return False
    return hmac.compare_digest(token, expected)


def verify_meta_signature(body_raw: bytes, signature_header: str) -> bool:
    """
    Verifica que el webhook viene realmente de Meta (WhatsApp).

    Meta firma cada POST con HMAC-SHA256 usando el App Secret.
    Sin esta verificación, cualquiera puede enviar POSTs falsos
    simulando ser WhatsApp y disparar el sistema gratuitamente.

    El header llega como: "sha256=<hex_hash>"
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
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(received_sig, expected_sig)


# ─── SANITIZACIÓN ─────────────────────────────────────────────────────────────

def sanitize_agency_id(agency_id: str) -> str:
    """
    Previene path traversal en el agency_id.

    Tres capas:
      1. Tipo string
      2. Solo caracteres permitidos: [a-z0-9_]
      3. Whitelist explícita — debe estar en ALLOWED_AGENCY_IDS

    Lanza ValueError si cualquier capa falla.
    """
    if not isinstance(agency_id, str):
        raise ValueError("agency_id debe ser string")

    cleaned = agency_id.lower().strip()

    # Capa 2: caracteres permitidos (bloquea ../, ;, espacios, etc.)
    if not AGENCY_ID_REGEX.match(cleaned):
        raise ValueError(f"agency_id con caracteres inválidos: {agency_id!r}")

    # Capa 3: whitelist — el agency_id debe ser uno conocido
    if cleaned not in ALLOWED_AGENCY_IDS:
        raise ValueError(f"agency_id no reconocido: {agency_id!r}")

    return cleaned


def sanitize_phone(phone: str) -> str:
    """
    Valida formato E.164: + seguido de 7 a 15 dígitos.

    Acepta:  +18095551234, +18297755427
    Rechaza: 18095551234 (sin +), +180 (muy corto), +1-809-555 (guiones)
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

    No necesita sanitizar HTML/SQL porque el mensaje va al LLM,
    no a una BD directa. El riesgo principal es el tamaño: mensajes
    gigantes consumen tokens y pueden causar timeouts.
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
    Valida el historial de conversación y lo trunca si es necesario.

    - Si excede MAX_HISTORY_TURNS → se trunca a los últimos turnos (no es ataque,
      puede ser conversación larga). Silencioso, no lanza error.
    - Si excede MAX_HISTORY_CHARS → sí lanza error (indica abuso deliberado).
    """
    # Acepta lista nativa o JSON string (n8n puede mandar ambas formas)
    if isinstance(history, str):
        try:
            history = json.loads(history)
        except json.JSONDecodeError:
            history = []

    if not isinstance(history, list):
        raise ValueError("history debe ser lista o JSON string")

    # Verificar chars en la lista ORIGINAL antes de truncar.
    # Si ya excede el límite antes de truncar, es abuso (no conversación larga).
    total_chars_original = sum(
        len(str(m.get("content", "")))
        for m in history
        if isinstance(m, dict)
    )

    if total_chars_original > MAX_HISTORY_CHARS:
        raise ValueError(
            f"historial excede {MAX_HISTORY_CHARS} chars totales "
            f"(recibido: {total_chars_original})"
        )

    # Truncar turnos excesivos silenciosamente (conversación larga pero legítima)
    if len(history) > MAX_HISTORY_TURNS * 2:
        history = history[-(MAX_HISTORY_TURNS * 2):]

    return history


def sanitize_payload(payload: dict) -> dict:
    """
    Punto de entrada único para validar TODO el payload del request.

    Valida y limpia cada campo. Si algo falla lanza ValueError con
    detalle interno. El endpoint captura y convierte a HTTPException 422.
    """
    if not isinstance(payload, dict):
        raise ValueError("payload debe ser dict")

    return {
        "current_message": sanitize_message(payload.get("current_message", "")),
        "lead_phone":       sanitize_phone(payload.get("lead_phone", "")),
        "history":          sanitize_history(payload.get("history", [])),
        "agency_id":        sanitize_agency_id(payload.get("agency_id", "loft_home_rd")),
        "lead_id":          payload.get("lead_id"),  # opcional, sin validación dura
    }


# ─── MANEJO SEGURO DE ERRORES ─────────────────────────────────────────────────

def log_internal_error(exception: Exception, context: dict = None) -> None:
    """
    Log detallado para uso INTERNO solamente.

    Modal captura stdout automáticamente → aparece en sus logs.
    NUNCA enviar este detalle al cliente externo.

    Por privacidad, logea hash del mensaje en lugar del mensaje completo.
    """
    ctx = context or {}
    timestamp = datetime.utcnow().isoformat()
    tb = traceback.format_exc()

    # Hash corto del mensaje para trazabilidad sin exponer el contenido
    msg = ctx.get("message", "")
    msg_hash = hashlib.sha256(msg.encode()).hexdigest()[:12] if msg else "n/a"

    phone = ctx.get("phone", "n/a")

    print(
        f"[ERROR] {timestamp} | phone={phone} | msg_hash={msg_hash} | "
        f"type={type(exception).__name__}\n{tb}"
    )


def safe_error_response(exception: Exception, lead_phone: str = None) -> dict:
    """
    Genera un response seguro para el cliente — sin información interna.

    El detalle completo se logea internamente.
    Al cliente solo llega un mensaje genérico que no revela el stack.
    """
    log_internal_error(exception, {"phone": lead_phone})

    return {
        "success":        False,
        "error":          "Error interno del sistema",
        "reply":          "Disculpe, hubo un inconveniente técnico. Por favor intente nuevamente.",
        "action":         "save_history",
        "score":          0,
        "classification": "frio",
    }

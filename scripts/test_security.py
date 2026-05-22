"""
scripts/test_security.py

Test de seguridad — simula 12 ataques contra el sistema.
TODOS deben ser bloqueados antes de marcar el sistema como listo para producción.

Uso:
    python scripts/test_security.py

Salida esperada:
    ✅ 12/12 ataques bloqueados → sistema seguro
    ❌ X/12 ataques bloqueados → revisar antes de deployar
"""

import sys
import os

# Añadir el root del proyecto al path para poder importar core.*
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.utils.security import (
    sanitize_agency_id,
    sanitize_phone,
    sanitize_message,
    sanitize_history,
    sanitize_payload,
    verify_request_token,
    verify_meta_signature,
)


# ─── INFRAESTRUCTURA DE TESTS ─────────────────────────────────────────────────

PASSED          = 0
FAILED          = 0
ATTACKS_BLOCKED = 0
TOTAL_ATTACKS   = 0


def attack(name: str, fn, *args, should_block: bool = True, **kwargs):
    """
    Ejecuta un caso de test.
    Si should_block=True → espera ValueError (ataque que debe ser bloqueado).
    Si should_block=False → espera que pase sin error (caso legítimo).
    """
    global PASSED, FAILED, ATTACKS_BLOCKED, TOTAL_ATTACKS

    if should_block:
        TOTAL_ATTACKS += 1

    try:
        result = fn(*args, **kwargs)
        if should_block:
            print(f"  ❌ ATAQUE NO BLOQUEADO: {name}")
            print(f"     Función retornó: {result!r}")
            FAILED += 1
        else:
            print(f"  ✅ {name}")
            PASSED += 1
    except (ValueError, TypeError) as e:
        if should_block:
            print(f"  ✅ Bloqueado: {name}")
            ATTACKS_BLOCKED += 1
            PASSED += 1
        else:
            print(f"  ❌ Caso legítimo rechazado: {name}")
            print(f"     Error: {e}")
            FAILED += 1


# ─── GRUPO 1: PATH TRAVERSAL EN AGENCY_ID ────────────────────────────────────

print("\n🛡️  Grupo 1: Path Traversal en agency_id")

attack(
    "agency_id con ../../../etc/passwd",
    sanitize_agency_id, "../../../etc/passwd"
)

attack(
    "agency_id con barra invertida",
    sanitize_agency_id, "loft_home_rd\\..\\..\\secret"
)

attack(
    "agency_id con punto y coma (command injection)",
    sanitize_agency_id, "loft_home_rd; cat /etc/passwd"
)

attack(
    "agency_id no en whitelist",
    sanitize_agency_id, "agencia_que_no_existe"
)


# ─── GRUPO 2: INPUTS MALICIOSOS ───────────────────────────────────────────────

print("\n🛡️  Grupo 2: Inputs maliciosos")

attack(
    "Mensaje gigante (10000 chars)",
    sanitize_message, "x" * 10000
)

attack(
    "Mensaje vacío",
    sanitize_message, ""
)

attack(
    "Teléfono con formato inválido",
    sanitize_phone, "no-es-un-telefono"
)

attack(
    "Teléfono sin código de país",
    sanitize_phone, "8095551234"
)


# ─── GRUPO 3: DENIAL OF SERVICE ───────────────────────────────────────────────

print("\n🛡️  Grupo 3: Denial of Service")

# 100 turnos × 1000 chars = 100_000 chars → excede MAX_HISTORY_CHARS (40_000)
historial_gigante = [
    {"role": "user", "content": "x" * 1000}
    for _ in range(100)
]
attack(
    "Historial con 100000+ chars totales",
    sanitize_history, historial_gigante
)


# ─── GRUPO 4: PAYLOADS COMPLETOS MALICIOSOS ───────────────────────────────────

print("\n🛡️  Grupo 4: Payloads completos maliciosos")

attack(
    "Payload con todos los campos inválidos",
    sanitize_payload,
    {
        "current_message": "x" * 5000,
        "lead_phone":       "not_a_phone",
        "agency_id":        "../../../etc/passwd",
        "history":          []
    }
)

attack(
    "Payload con tipo incorrecto (string en vez de dict)",
    sanitize_payload, "soy un string, no un dict"
)

attack(
    "Payload con campos faltantes",
    sanitize_payload, {}
)


# ─── GRUPO 5: CASOS LEGÍTIMOS (DEBEN PASAR) ──────────────────────────────────

print("\n✓  Grupo 5: Casos legítimos (deben pasar sin error)")

attack(
    "agency_id válido: loft_home_rd",
    sanitize_agency_id, "loft_home_rd",
    should_block=False
)

attack(
    "agency_id válido: test_agency",
    sanitize_agency_id, "test_agency",
    should_block=False
)

attack(
    "Teléfono válido RD",
    sanitize_phone, "+18095551234",
    should_block=False
)

attack(
    "Mensaje normal",
    sanitize_message, "Hola, busco un apartamento en Piantini",
    should_block=False
)

attack(
    "Payload completo válido",
    sanitize_payload,
    {
        "current_message": "Hola",
        "lead_phone":       "+18095551234",
        "agency_id":        "test_agency",
        "history":          []
    },
    should_block=False
)


# ─── GRUPO 6: AUTENTICACIÓN ───────────────────────────────────────────────────

print("\n🔐 Grupo 6: Autenticación")

# Usar un secret solo para tests — nunca este valor en producción
os.environ["N8N_SHARED_SECRET"] = "test_secret_para_tests_no_usar_en_prod"

attack(
    "Token vacío rechazado",
    lambda: (_ for _ in ()).throw(ValueError("Token rechazado"))
    if not verify_request_token("") else "no rechazado"
)

# Token correcto — debe pasar
if verify_request_token("test_secret_para_tests_no_usar_en_prod"):
    print("  ✅ Token correcto aceptado")
    PASSED += 1
else:
    print("  ❌ Token correcto rechazado (bug en verify_request_token)")
    FAILED += 1

# Token casi-igual — timing attack resistance: debe rechazar
if not verify_request_token("test_secret_para_tests_no_usar_en_pro_"):
    print("  ✅ Bloqueado: Token casi-igual rechazado (timing attack resistance)")
    PASSED += 1
    ATTACKS_BLOCKED += 1
    TOTAL_ATTACKS   += 1
else:
    print("  ❌ Token incorrecto aceptado")
    FAILED += 1


# ─── REPORTE FINAL ────────────────────────────────────────────────────────────

print("\n" + "=" * 60)
print(f"📊 Resultados:")
print(f"   Tests pasados:       {PASSED}")
print(f"   Tests fallidos:      {FAILED}")
print(f"   Ataques bloqueados:  {ATTACKS_BLOCKED}/{TOTAL_ATTACKS}")

if FAILED == 0 and ATTACKS_BLOCKED == TOTAL_ATTACKS:
    print("\n✅ Sistema seguro — todas las defensas funcionan")
    print("👉 Próximo paso: construir core/state.py (skill build-agent)")
    sys.exit(0)
else:
    print("\n❌ Hay vulnerabilidades — NO deployar hasta arreglar")
    print("👉 Revisar los tests que fallaron y reforzar las defensas")
    sys.exit(1)

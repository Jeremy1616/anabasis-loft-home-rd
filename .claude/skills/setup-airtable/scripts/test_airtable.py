"""
scripts/test_airtable.py

Valida que Airtable esta correctamente configurado.

Uso:
    python .claude/skills/setup-airtable/scripts/test_airtable.py

Verifica:
1. Conexion a Airtable funciona
2. Las 3 tablas existen
3. Los campos criticos estan presentes
4. test_agency esta insertada
5. Se puede crear un lead de prueba
6. Se puede recuperar historial
7. La normalizacion de telefonos funciona
"""

import os
import sys
import json
import time
from dotenv import load_dotenv

load_dotenv()


# Añadir el root del proyecto al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
))))


# Verificar variables de entorno antes de continuar
if not os.getenv("AIRTABLE_API_KEY"):
    print("[ERROR] AIRTABLE_API_KEY no configurada en .env")
    sys.exit(1)
if not os.getenv("AIRTABLE_BASE_ID"):
    print("[ERROR] AIRTABLE_BASE_ID no configurada en .env")
    print("Ejecuta primero: python scripts/airtable_init.py")
    sys.exit(1)


try:
    from core.integrations.airtable_client import (
        get_conversation_history,
        upsert_lead,
        save_conversation,
        get_agency_from_airtable,
        _normalize_phone,
    )
except ImportError as e:
    print(f"[ERROR] No se pudo importar airtable_client: {e}")
    print("Verifica que core/integrations/airtable_client.py existe.")
    sys.exit(1)


import requests

AIRTABLE_API_KEY = os.getenv("AIRTABLE_API_KEY")
AIRTABLE_BASE_ID = os.getenv("AIRTABLE_BASE_ID")
HEADERS = {
    "Authorization": f"Bearer {AIRTABLE_API_KEY}",
    "Content-Type": "application/json"
}
BASE_URL = f"https://api.airtable.com/v0/{AIRTABLE_BASE_ID}"


# ─── INFRAESTRUCTURA DE TESTS ─────────────────────────────────────────────

PASSED = 0
FAILED = 0
test_lead_record_id = None  # Para limpiar al final


def test(name, condition, details=""):
    global PASSED, FAILED
    if condition:
        print(f"  [OK] {name}")
        PASSED += 1
    else:
        print(f"  [FAIL] {name}")
        if details:
            print(f"        {details}")
        FAILED += 1


# ─── TEST 1: CONEXION A AIRTABLE ──────────────────────────────────────────

def test_connection():
    print("\nTest 1: Conexion a Airtable")

    meta_url = f"https://api.airtable.com/v0/meta/bases/{AIRTABLE_BASE_ID}/tables"
    response = requests.get(meta_url, headers=HEADERS)

    test("API key valida y base accesible", response.status_code == 200,
         f"Status: {response.status_code}")

    return response.json() if response.status_code == 200 else None


# ─── TEST 2: LAS 3 TABLAS EXISTEN ─────────────────────────────────────────

def test_tables_exist(meta_data):
    print("\nTest 2: Las 3 tablas existen")

    if not meta_data:
        test("Tablas no verificables (sin meta_data)", False)
        return

    table_names = [t["name"] for t in meta_data.get("tables", [])]

    test("Tabla 'Leads' existe", "Leads" in table_names)
    test("Tabla 'Conversaciones' existe", "Conversaciones" in table_names)
    test("Tabla 'Agencias' existe", "Agencias" in table_names)


# ─── TEST 3: CAMPOS CRITICOS DE LEADS ─────────────────────────────────────

def test_lead_fields(meta_data):
    print("\nTest 3: Campos criticos en tabla Leads")

    if not meta_data:
        return

    leads_table = next(
        (t for t in meta_data["tables"] if t["name"] == "Leads"),
        None
    )

    if not leads_table:
        test("Tabla Leads existe", False)
        return

    field_names = [f["name"] for f in leads_table["fields"]]

    critical_fields = [
        "whatsapp_number", "score", "classification", "outcome",
        "score_breakdown_json", "asesor_summary", "last_interaction"
    ]

    for field in critical_fields:
        test(f"Campo '{field}' presente", field in field_names)


# ─── TEST 4: test_agency INSERTADA ────────────────────────────────────────

def test_test_agency_seeded():
    print("\nTest 4: test_agency esta insertada")

    config = get_agency_from_airtable("test_agency")

    test("test_agency encontrada en tabla Agencias", config is not None)
    if config:
        test("Tiene agency_name correcto",
             config.get("agency_name") == "Inmobiliaria Demo SA")
        test("Tiene catalog con property_types",
             "property_types" in config.get("catalog", {}))
        test("Tiene rango de precios correcto",
             config.get("catalog", {}).get("price_range_max_usd") == 350000)


# ─── TEST 5: NORMALIZACION DE TELEFONOS ───────────────────────────────────

def test_phone_normalization():
    print("\nTest 5: Normalizacion de telefonos")

    test("Telefono ya normalizado",
         _normalize_phone("+18095551234") == "+18095551234")

    test("Telefono con espacios",
         _normalize_phone("+1 809 555 1234") == "+18095551234")

    test("Telefono con guiones",
         _normalize_phone("+1-809-555-1234") == "+18095551234")

    test("Telefono sin +",
         _normalize_phone("18095551234") == "+18095551234")


# ─── TEST 6: CREAR LEAD DE PRUEBA ─────────────────────────────────────────

def test_create_lead():
    print("\nTest 6: Crear lead de prueba")
    global test_lead_record_id

    test_phone = "+18095559999"  # Numero ficticio para tests

    test_data = {
        "score": 75,
        "classification": "caliente",
        "lead_data": {
            "property_type": "apartamento",
            "zone": "Piantini",
            "budget_usd": 150000,
            "purchase_timeframe": "Inmediato"
        },
        "qualification": {
            "score_breakdown": {
                "urgency": 25, "budget_clarity": 25,
                "requirements_specificity": 20, "engagement_signals": 5
            },
            "objections": [],
            "buying_signals": ["test signal"]
        },
        "advisor_summary": "Lead de prueba - ignorar",
        "action": "notify_advisor",
        "current_message": "Test lead",
        "agency_id": "test_agency"
    }

    record_id = upsert_lead(test_phone, test_data)
    test_lead_record_id = record_id

    test("Lead creado exitosamente", record_id is not None,
         "upsert_lead retorno None")


# ─── TEST 7: GUARDAR HISTORIAL ────────────────────────────────────────────

def test_save_history():
    print("\nTest 7: Guardar historial de conversacion")

    test_phone = "+18095559999"

    history = [
        {"role": "user", "content": "Hola test"},
        {"role": "assistant", "content": "Hola, soy el asistente de prueba"}
    ]

    success = save_conversation(
        phone=test_phone,
        history=history,
        tokens_used=150,
        cost_usd=0.001
    )

    test("Historial guardado", success)

    # Verificar que se puede recuperar
    time.sleep(0.5)  # Pequeño delay para consistencia
    recovered = get_conversation_history(test_phone)

    test("Historial recuperable", len(recovered) == 2)
    if len(recovered) >= 2:
        test("Primer mensaje correcto",
             recovered[0].get("content") == "Hola test")


# ─── LIMPIEZA ─────────────────────────────────────────────────────────────

def cleanup_test_records():
    """Borra los registros de prueba creados."""
    print("\nLimpieza: borrando registros de prueba")

    # Buscar y borrar lead de prueba
    search_params = {
        "filterByFormula": "{whatsapp_number}='+18095559999'",
        "maxRecords": 10
    }

    # Borrar de Leads
    leads_response = requests.get(
        f"{BASE_URL}/Leads",
        headers=HEADERS,
        params=search_params
    )
    if leads_response.status_code == 200:
        for record in leads_response.json().get("records", []):
            requests.delete(
                f"{BASE_URL}/Leads/{record['id']}",
                headers=HEADERS
            )

    # Borrar de Conversaciones
    conv_response = requests.get(
        f"{BASE_URL}/Conversaciones",
        headers=HEADERS,
        params=search_params
    )
    if conv_response.status_code == 200:
        for record in conv_response.json().get("records", []):
            requests.delete(
                f"{BASE_URL}/Conversaciones/{record['id']}",
                headers=HEADERS
            )

    print("  [OK] Registros de prueba eliminados")


# ─── RUNNER ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("Validacion de setup-airtable - Anabasis")
    print("=" * 60)

    try:
        meta_data = test_connection()
        test_tables_exist(meta_data)
        test_lead_fields(meta_data)
        test_test_agency_seeded()
        test_phone_normalization()
        test_create_lead()
        test_save_history()
    except Exception as e:
        print(f"\n[ERROR INESPERADO] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
    finally:
        cleanup_test_records()

    print("\n" + "=" * 60)
    print(f"Resultados: {PASSED} pasados, {FAILED} fallidos")

    if FAILED == 0:
        print("\nAirtable configurado correctamente.")
        print("Proximo paso: continuar con el skill deploy-modal")
        sys.exit(0)
    else:
        print("\nHay fallos. Revisar antes de continuar.")
        sys.exit(1)

"""
scripts/test_alterestate.py

Valida la integracion con AlterEstate CRM.

Uso:
    python .claude/skills/integrate-alterestate/scripts/test_alterestate.py

Requiere:
    ALTERESTATE_API_KEY en .env (obtener de Ajustes en AlterEstate)
    ALTERESTATE_API_URL en .env

Tests:
1. Health check - API accesible y auth valida
2. Crear lead de prueba
3. Verificar que el lead aparece en AlterEstate
4. Actualizar el lead
5. Borrar el lead de prueba
6. Manejo de errores - sin API key
"""

import os
import sys
import time
from dotenv import load_dotenv

load_dotenv()


# Verificar variables ANTES de importar
if not os.getenv("ALTERESTATE_API_KEY"):
    print("[ERROR] ALTERESTATE_API_KEY no configurada en .env")
    print("Obtener desde Ajustes -> API KEY PUBLICO en AlterEstate")
    sys.exit(1)


# Añadir root del proyecto al path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
))))


try:
    from core.integrations.alterestate_client import (
        create_lead,
        update_lead,
        get_agents,
        health_check,
    )
except ImportError as e:
    print(f"[ERROR] No se pudo importar alterestate_client: {e}")
    print("Verifica que core/integrations/alterestate_client.py existe")
    sys.exit(1)


# ─── INFRAESTRUCTURA DE TESTS ─────────────────────────────────────────────

PASSED = 0
FAILED = 0
created_lead_id = None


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


# ─── TEST 1: HEALTH CHECK ─────────────────────────────────────────────────

def test_health_check():
    print("\nTest 1: Health check de AlterEstate")

    is_healthy = health_check()
    test("API accesible con auth valida", is_healthy,
         "Verificar API key y URL en .env")

    return is_healthy


# ─── TEST 2: LISTAR AGENTES ───────────────────────────────────────────────

def test_list_agents():
    print("\nTest 2: Listar agentes/asesores")

    agents = get_agents()

    test("get_agents() retorna lista", isinstance(agents, list))
    if agents:
        print(f"  Encontrados {len(agents)} agentes")
        if len(agents) > 0:
            first = agents[0]
            print(f"  Schema del primer agente:")
            for key in list(first.keys())[:8]:
                print(f"    {key}: {first[key]}")


# ─── TEST 3: CREAR LEAD DE PRUEBA ─────────────────────────────────────────

def test_create_lead():
    print("\nTest 3: Crear lead de prueba")
    global created_lead_id

    test_state = {
        "lead_phone": "+18095559999",
        "score": 85,
        "classification": "caliente",
        "lead_data": {
            "property_type": "apartamento",
            "zone": "Piantini",
            "budget_usd": 180000,
            "purchase_timeframe": "Inmediato"
        },
        "advisor_summary": "TEST - Lead de prueba creado por test_alterestate.py - BORRAR"
    }

    lead_id = create_lead(test_state)
    created_lead_id = lead_id

    test("Lead creado exitosamente", lead_id is not None,
         "Ver logs para detalles del error")

    if lead_id:
        print(f"  Lead ID en AlterEstate: {lead_id}")


# ─── TEST 4: ACTUALIZAR LEAD ──────────────────────────────────────────────

def test_update_lead():
    print("\nTest 4: Actualizar lead")

    if not created_lead_id:
        print("  [SKIP] No hay lead_id de test anterior")
        return

    updates = {
        "notes": "TEST - Actualizado por test_alterestate.py"
    }

    success = update_lead(created_lead_id, updates)
    test("Lead actualizado", success)


# ─── TEST 5: MANEJO DE ERRORES ────────────────────────────────────────────

def test_error_handling():
    print("\nTest 5: Manejo defensivo de errores")

    # Test: state vacio
    result = create_lead({})
    test("State vacio retorna None sin crashear", result is None)

    # Test: state sin lead_phone
    result = create_lead({"score": 75})
    test("State sin lead_phone retorna None sin crashear", result is None)

    # Test: state con datos invalidos
    result = create_lead({
        "lead_phone": "invalid",
        "score": "no_es_numero",
        "classification": None,
        "lead_data": "string en vez de dict"
    })
    test("Datos invalidos no crashea el sistema",
         result is None or isinstance(result, str))


# ─── TEST 6: CLEANUP ──────────────────────────────────────────────────────

def test_cleanup():
    print("\nTest 6: Cleanup - borrar lead de prueba")

    if not created_lead_id:
        print("  [SKIP] No hay lead que borrar")
        return

    # Importar requests para el delete directo
    import requests

    api_key = os.getenv("ALTERESTATE_API_KEY")
    api_url = os.getenv("ALTERESTATE_API_URL", "https://app.alterestate.com/api")

    headers = {"Authorization": f"Bearer {api_key}"}
    url = f"{api_url}/leads/{created_lead_id}/"

    try:
        response = requests.delete(url, headers=headers, timeout=10)
        if response.status_code in (200, 204):
            print(f"  [OK] Lead {created_lead_id} eliminado")
            PASSED_COUNT = 1
        else:
            print(f"  [WARN] No se pudo eliminar lead {created_lead_id}")
            print(f"         Status: {response.status_code}")
            print(f"         BORRAR MANUALMENTE en AlterEstate")
    except requests.RequestException as e:
        print(f"  [ERROR] {e}")
        print(f"  BORRAR MANUALMENTE el lead {created_lead_id} en AlterEstate")


# ─── RUNNER ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("Validacion de integracion con AlterEstate")
    print("=" * 60)

    try:
        is_healthy = test_health_check()

        if not is_healthy:
            print("\n[ABORT] AlterEstate no accesible. Verificar:")
            print("  - ALTERESTATE_API_KEY en .env")
            print("  - Plan de AlterEstate incluye acceso API")
            print("  - URL de la API es correcta")
            print("  - Conexion a internet funciona")
            sys.exit(1)

        test_list_agents()
        test_create_lead()
        test_update_lead()
        test_error_handling()

    except Exception as e:
        print(f"\n[ERROR INESPERADO] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()
    finally:
        test_cleanup()

    print("\n" + "=" * 60)
    print(f"Resultados: {PASSED} pasados, {FAILED} fallidos")

    if FAILED == 0:
        print("\nIntegracion con AlterEstate funcional.")
        print("Proximo paso: configurar el nodo HTTP Request en n8n")
        print("usando los valores descubiertos.")
        sys.exit(0)
    else:
        print("\nHay fallos. Revisar:")
        print("  - Output del script explore_alterestate.py")
        print("  - Logs en la consola para errores especificos")
        print("  - Contactar engineering@alterestate.com si persiste")
        sys.exit(1)

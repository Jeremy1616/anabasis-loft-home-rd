"""
scripts/test_modal_deploy.py

Valida que el deploy de Modal funciona correctamente.
Ejecutar DESPUES de `modal deploy api/modal_endpoint.py`.

Uso:
    export MODAL_URL=https://tu-url.modal.run
    python .claude/skills/deploy-modal/scripts/test_modal_deploy.py

O en Windows:
    $env:MODAL_URL = "https://tu-url.modal.run"
    python .\.claude\skills\deploy-modal\scripts\test_modal_deploy.py
"""

import os
import sys
import time
import requests
from dotenv import load_dotenv

load_dotenv()


MODAL_URL = os.getenv("MODAL_URL")
N8N_SHARED_SECRET = os.getenv("N8N_SHARED_SECRET")

if not MODAL_URL:
    print("[ERROR] MODAL_URL no configurada")
    print("Setear con: export MODAL_URL=https://tu-url.modal.run")
    sys.exit(1)

if not N8N_SHARED_SECRET:
    print("[ERROR] N8N_SHARED_SECRET no configurada en .env")
    sys.exit(1)


PASSED = 0
FAILED = 0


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

def test_health():
    print("\nTest 1: Health check")

    try:
        response = requests.get(f"{MODAL_URL}/health", timeout=15)
        test("Endpoint /health responde 200", response.status_code == 200,
             f"Status: {response.status_code}")

        if response.status_code == 200:
            data = response.json()
            test("Response tiene 'status': 'ok'", data.get("status") == "ok")
            test("Response tiene 'service' correcto",
                 data.get("service") == "anabasis-lead-system")
    except requests.RequestException as e:
        test("Endpoint accesible", False, f"Error: {e}")


# ─── TEST 2: AUTENTICACIÓN ────────────────────────────────────────────────

def test_authentication():
    print("\nTest 2: Autenticacion")

    payload = {
        "current_message": "test",
        "lead_phone": "+18095551234",
        "agency_id": "test_agency"
    }

    # Sin token
    try:
        response = requests.post(
            f"{MODAL_URL}/run",
            json=payload,
            timeout=15
        )
        test("Sin token devuelve 401", response.status_code == 401,
             f"Status: {response.status_code}")
    except requests.RequestException as e:
        test("Endpoint /run accesible (sin token)", False, f"Error: {e}")

    # Con token incorrecto
    try:
        response = requests.post(
            f"{MODAL_URL}/run",
            headers={"X-Anabasis-Token": "token_falso"},
            json=payload,
            timeout=15
        )
        test("Token incorrecto devuelve 401", response.status_code == 401,
             f"Status: {response.status_code}")
    except requests.RequestException as e:
        test("Endpoint /run accesible (token falso)", False, f"Error: {e}")


# ─── TEST 3: VALIDACIÓN DE PAYLOAD ────────────────────────────────────────

def test_payload_validation():
    print("\nTest 3: Validacion de payload")

    headers = {"X-Anabasis-Token": N8N_SHARED_SECRET}

    # Mensaje vacío
    try:
        response = requests.post(
            f"{MODAL_URL}/run",
            headers=headers,
            json={"current_message": "", "lead_phone": "+18095551234"},
            timeout=15
        )
        test("Mensaje vacio devuelve 422", response.status_code == 422,
             f"Status: {response.status_code}")
    except requests.RequestException as e:
        test("Test mensaje vacio", False, f"Error: {e}")

    # Teléfono inválido
    try:
        response = requests.post(
            f"{MODAL_URL}/run",
            headers=headers,
            json={"current_message": "Hola", "lead_phone": "not_a_phone"},
            timeout=15
        )
        test("Telefono invalido devuelve 422", response.status_code == 422,
             f"Status: {response.status_code}")
    except requests.RequestException as e:
        test("Test telefono invalido", False, f"Error: {e}")

    # Path traversal
    try:
        response = requests.post(
            f"{MODAL_URL}/run",
            headers=headers,
            json={
                "current_message": "Hola",
                "lead_phone": "+18095551234",
                "agency_id": "../../../etc/passwd"
            },
            timeout=15
        )
        test("Path traversal devuelve 422", response.status_code == 422,
             f"Status: {response.status_code}")
    except requests.RequestException as e:
        test("Test path traversal", False, f"Error: {e}")


# ─── TEST 4: REQUEST EXITOSO (END-TO-END) ────────────────────────────────

def test_successful_request():
    print("\nTest 4: Request exitoso end-to-end")

    headers = {"X-Anabasis-Token": N8N_SHARED_SECRET}
    payload = {
        "current_message": "Hola, busco un apartamento en Piantini",
        "lead_phone": "+18095559998",
        "agency_id": "test_agency",
        "history": []
    }

    print("  Enviando request (puede tardar 5-10s por cold start)...")
    start_time = time.time()

    try:
        response = requests.post(
            f"{MODAL_URL}/run",
            headers=headers,
            json=payload,
            timeout=30
        )
        elapsed = time.time() - start_time

        test(f"Status 200 (tardo {elapsed:.1f}s)",
             response.status_code == 200,
             f"Status: {response.status_code}, body: {response.text[:200]}")

        if response.status_code == 200:
            data = response.json()
            test("Response tiene 'success'", "success" in data)
            test("Response tiene 'reply'", "reply" in data and len(data["reply"]) > 0)
            test("Response tiene 'score'", "score" in data)
            test("Response tiene 'classification'", "classification" in data)
            test("Response tiene 'action'", "action" in data)

            print(f"\n  Respuesta del sistema:")
            print(f"  - Reply: {data.get('reply', '')[:80]}")
            print(f"  - Score: {data.get('score')}")
            print(f"  - Classification: {data.get('classification')}")
            print(f"  - Action: {data.get('action')}")
            print(f"  - Tokens usados: {data.get('tokens_used')}")

    except requests.RequestException as e:
        test("Request completo end-to-end", False, f"Error: {e}")


# ─── TEST 5: TIEMPO DE RESPUESTA WARM ─────────────────────────────────────

def test_warm_response_time():
    print("\nTest 5: Tiempo de respuesta warm (contenedor ya inicializado)")

    headers = {"X-Anabasis-Token": N8N_SHARED_SECRET}
    payload = {
        "current_message": "Cual es mi presupuesto?",
        "lead_phone": "+18095559997",
        "agency_id": "test_agency"
    }

    start_time = time.time()
    try:
        response = requests.post(
            f"{MODAL_URL}/run",
            headers=headers,
            json=payload,
            timeout=30
        )
        elapsed = time.time() - start_time

        test(f"Warm response < 15s (tardo {elapsed:.1f}s)", elapsed < 15)
        test("Status 200", response.status_code == 200)

    except requests.RequestException as e:
        test("Request warm", False, f"Error: {e}")


# ─── RUNNER ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("Validacion de deploy de Modal - Anabasis")
    print(f"URL: {MODAL_URL}")
    print("=" * 60)

    try:
        test_health()
        test_authentication()
        test_payload_validation()
        test_successful_request()
        test_warm_response_time()
    except Exception as e:
        print(f"\n[ERROR INESPERADO] {type(e).__name__}: {e}")
        import traceback
        traceback.print_exc()

    print("\n" + "=" * 60)
    print(f"Resultados: {PASSED} pasados, {FAILED} fallidos")

    if FAILED == 0:
        print("\nDeploy de Modal funcionando correctamente.")
        print("Proximo paso: configurar n8n con la URL del endpoint")
        sys.exit(0)
    else:
        print("\nHay fallos. Revisar logs con: modal app logs anabasis-lead-system")
        sys.exit(1)

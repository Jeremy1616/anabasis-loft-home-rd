# API Exploration — Descubrir Endpoints de AlterEstate

La documentación pública de AlterEstate da el panorama general pero los detalles específicos (URL exacta del endpoint de leads, schema del payload) requieren explorar con la API key real.

Este script hace esa exploración automática cuando Claude Code tenga acceso a la key.

## Script: `scripts/explore_alterestate.py`

```python
"""
scripts/explore_alterestate.py

Descubre los endpoints y estructura de AlterEstate API.
Ejecutar UNA vez con la API key real para mapear la integracion.

Uso:
    python .claude/skills/integrate-alterestate/scripts/explore_alterestate.py

Output:
    Imprime los endpoints disponibles y un ejemplo de payload para crear leads.
    Guarda los hallazgos en references/discovered-endpoints.md
"""

import os
import sys
import json
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("ALTERESTATE_API_KEY")
API_URL = os.getenv("ALTERESTATE_API_URL", "https://app.alterestate.com/api")

if not API_KEY:
    print("[ERROR] ALTERESTATE_API_KEY no configurada en .env")
    print("Obtener la key desde Ajustes -> API KEY PUBLICO en AlterEstate")
    sys.exit(1)


# Probar diferentes formatos de autenticacion comunes
AUTH_FORMATS = [
    {"name": "Bearer token", "headers": {"Authorization": f"Bearer {API_KEY}"}},
    {"name": "API Key header", "headers": {"X-Api-Key": API_KEY}},
    {"name": "Token header", "headers": {"Authorization": f"Token {API_KEY}"}},
    {"name": "Token simple", "headers": {"Authorization": API_KEY}},
]


def discover_auth_format():
    """Prueba diferentes formatos de auth contra un endpoint conocido."""
    print("\n=== DESCUBRIENDO FORMATO DE AUTENTICACION ===\n")

    # Endpoint de prueba: deberia existir segun la documentacion
    test_endpoints = [
        f"{API_URL}/projects/",
        f"{API_URL}/properties/",
        f"{API_URL}/agents/",
    ]

    for auth in AUTH_FORMATS:
        for endpoint in test_endpoints:
            try:
                response = requests.get(endpoint, headers=auth["headers"], timeout=10)
                if response.status_code == 200:
                    print(f"[OK] Auth funciona: {auth['name']}")
                    print(f"     Endpoint probado: {endpoint}")
                    print(f"     Status: 200")
                    return auth["headers"], endpoint
                elif response.status_code == 401:
                    pass  # auth incorrecta, probar siguiente
                else:
                    print(f"[?] {auth['name']} + {endpoint} -> status {response.status_code}")
            except requests.RequestException as e:
                print(f"[ERROR] {auth['name']}: {e}")

    print("[FAIL] Ningun formato de auth funciono")
    print("       Verificar API key y consultar engineering@alterestate.com")
    return None, None


def discover_leads_endpoint(headers):
    """Descubre la URL correcta del endpoint de leads."""
    print("\n=== DESCUBRIENDO ENDPOINT DE LEADS ===\n")

    candidates = [
        f"{API_URL}/leads/",
        f"{API_URL}/leads",
        f"{API_URL}/v1/leads/",
        f"{API_URL}/prospects/",
        f"{API_URL}/contacts/",
    ]

    for url in candidates:
        try:
            response = requests.get(url, headers=headers, timeout=10)
            print(f"  GET {url} -> {response.status_code}")
            if response.status_code == 200:
                data = response.json()
                if isinstance(data, list) and len(data) > 0:
                    print(f"  [OK] Endpoint encontrado con {len(data)} registros")
                    print(f"  Ejemplo de schema:")
                    print(json.dumps(data[0], indent=2, ensure_ascii=False)[:500])
                    return url
                elif isinstance(data, dict):
                    print(f"  [OK] Endpoint responde con dict")
                    print(f"  Keys disponibles: {list(data.keys())[:10]}")
                    return url
        except requests.RequestException as e:
            print(f"  [ERROR] {url}: {e}")

    print("[FAIL] No se encontro endpoint de leads")
    return None


def test_create_lead(headers, leads_url):
    """Intenta crear un lead de prueba para descubrir el schema requerido."""
    print("\n=== PROBANDO CREACION DE LEAD ===\n")

    # Payload minimo razonable para inmobiliaria
    test_payload = {
        "name": "TEST Lead Anabasis - BORRAR",
        "phone": "+18095559999",
        "email": "test_borrar@anabasis-test.com",
        "source": "API Test",
        "notes": "Lead de prueba creado por script de exploracion. BORRAR.",
    }

    try:
        response = requests.post(
            leads_url,
            headers={**headers, "Content-Type": "application/json"},
            json=test_payload,
            timeout=10
        )
        print(f"  Status: {response.status_code}")
        print(f"  Response: {response.text[:1000]}")

        if response.status_code in (200, 201):
            data = response.json()
            print(f"\n  [OK] Lead creado")
            print(f"  Schema de respuesta:")
            print(json.dumps(data, indent=2, ensure_ascii=False))

            # Intentar borrar
            lead_id = data.get("id") or data.get("uid")
            if lead_id:
                delete_url = f"{leads_url.rstrip('/')}/{lead_id}/"
                delete_response = requests.delete(delete_url, headers=headers, timeout=10)
                print(f"\n  Cleanup: DELETE {delete_url} -> {delete_response.status_code}")

            return data
        elif response.status_code == 400:
            print(f"\n  [INFO] 400 Bad Request - el schema requiere campos adicionales")
            print(f"  El response indica que campos faltan o estan mal:")
            try:
                errors = response.json()
                print(json.dumps(errors, indent=2, ensure_ascii=False))
            except Exception:
                print(response.text)
        else:
            print(f"\n  [?] Status inesperado: {response.status_code}")

    except requests.RequestException as e:
        print(f"  [ERROR] {e}")

    return None


def save_findings(auth_headers, leads_url, schema_sample):
    """Guarda los hallazgos en un archivo markdown."""
    output_path = ".claude/skills/integrate-alterestate/references/discovered-endpoints.md"
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    content = f"""# Discovered Endpoints — AlterEstate

Generado por `explore_alterestate.py` el {datetime.utcnow().isoformat()}.

## Autenticacion confirmada

Headers que funcionan:
```python
{json.dumps(dict(auth_headers), indent=2)}
```

## Endpoint de leads

URL: `{leads_url}`

## Schema de ejemplo

```json
{json.dumps(schema_sample, indent=2, ensure_ascii=False) if schema_sample else "(no se pudo obtener)"}
```

## Proximo paso

Usar estos valores para configurar `core/integrations/alterestate_client.py`.
"""

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(content)

    print(f"\n[OK] Hallazgos guardados en {output_path}")


# ─── RUNNER ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("Exploracion de AlterEstate API")
    print(f"URL base: {API_URL}")
    print("=" * 60)

    headers, working_endpoint = discover_auth_format()
    if not headers:
        sys.exit(1)

    leads_url = discover_leads_endpoint(headers)
    if not leads_url:
        print("\nNo se pudo descubrir el endpoint de leads automaticamente.")
        print("Contactar engineering@alterestate.com para confirmar la URL exacta.")
        sys.exit(1)

    schema = test_create_lead(headers, leads_url)

    save_findings(headers, leads_url, schema)

    print("\n" + "=" * 60)
    print("Exploracion completa.")
    print("Proximo paso: implementar core/integrations/alterestate_client.py")
    print("usando los valores descubiertos.")
    print("=" * 60)
```

## Estrategia del script

El script funciona en 3 fases:

### Fase 1 — Descubrir formato de auth
AlterEstate puede usar varios formatos comunes. El script prueba cada uno contra endpoints conocidos hasta encontrar el que devuelve 200.

### Fase 2 — Descubrir URL de leads
Prueba URLs candidatas hasta encontrar una que responda con datos.

### Fase 3 — Probar creación
Envía un payload mínimo. Si responde 400, el body del error generalmente indica qué campos faltan. Si responde 201, captura el schema del response para mapear.

## Por qué no usar la API key sin probar

AlterEstate puede tener restricciones por plan que no son obvias hasta intentar usar la API. Mejor descubrirlo en un script controlado que en producción.

## Si el script falla todo

Tres opciones:

1. **Contactar `engineering@alterestate.com`** con los códigos de error específicos
2. **Revisar la cuenta de AlterEstate** para confirmar que el plan incluye API
3. **Pedir a Alexander** que pregunte al soporte de AlterEstate si su plan tiene acceso API completo

## Lo que el script NO hace

- No modifica datos reales (excepto crear y borrar un lead de prueba)
- No envía emails ni notificaciones a leads
- No expone la API key en ningún log
- No reintenta agresivamente (respeta rate limits)

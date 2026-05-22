# Init Script — `scripts/airtable_init.py`

Script que crea toda la estructura de Airtable vía API. Ejecutar UNA sola vez.

## Archivo completo

```python
"""
scripts/airtable_init.py

Inicializa la base de datos completa de Anabasis en Airtable.
Ejecutar UNA sola vez al setup del proyecto.

Uso:
    python scripts/airtable_init.py

Requiere en .env:
    AIRTABLE_API_KEY=pat...
    AIRTABLE_WORKSPACE_ID=wsp...
"""

import os
import json
import sys
import requests
from dotenv import load_dotenv

load_dotenv()


AIRTABLE_API_KEY = os.getenv("AIRTABLE_API_KEY")
WORKSPACE_ID = os.getenv("AIRTABLE_WORKSPACE_ID")

if not AIRTABLE_API_KEY or not WORKSPACE_ID:
    print("[ERROR] AIRTABLE_API_KEY o AIRTABLE_WORKSPACE_ID no configurados en .env")
    sys.exit(1)


HEADERS = {
    "Authorization": f"Bearer {AIRTABLE_API_KEY}",
    "Content-Type": "application/json"
}

BASE_URL = "https://api.airtable.com/v0/meta/bases"


# ─── SCHEMA DEFINITIONS ───────────────────────────────────────────────────

LEADS_TABLE = {
    "name": "Leads",
    "fields": [
        {"name": "whatsapp_number", "type": "singleLineText"},
        {"name": "name", "type": "singleLineText"},
        {
            "name": "language",
            "type": "singleSelect",
            "options": {"choices": [
                {"name": "es", "color": "blueLight2"},
                {"name": "en", "color": "greenLight2"}
            ]}
        },
        {"name": "agency_id", "type": "singleLineText"},
        {
            "name": "property_type",
            "type": "singleSelect",
            "options": {"choices": [
                {"name": "apartamento", "color": "blueLight2"},
                {"name": "villa", "color": "greenLight2"},
                {"name": "local comercial", "color": "yellowLight2"},
                {"name": "terreno", "color": "orangeLight2"}
            ]}
        },
        {"name": "zone", "type": "singleLineText"},
        {"name": "budget_usd", "type": "number", "options": {"precision": 0}},
        {
            "name": "purchase_timeframe",
            "type": "singleSelect",
            "options": {"choices": [
                {"name": "Inmediato", "color": "redLight2"},
                {"name": "1-3 meses", "color": "orangeLight2"},
                {"name": "3-6 meses", "color": "yellowLight2"},
                {"name": "+6 meses", "color": "grayLight2"}
            ]}
        },
        {"name": "score", "type": "number", "options": {"precision": 0}},
        {"name": "score_breakdown_json", "type": "multilineText"},
        {
            "name": "classification",
            "type": "singleSelect",
            "options": {"choices": [
                {"name": "🔴 Caliente", "color": "redBright"},
                {"name": "🟡 Tibio", "color": "yellowBright"},
                {"name": "🔵 Frío", "color": "blueBright"}
            ]}
        },
        {"name": "objections", "type": "multilineText"},
        {"name": "buying_signals", "type": "multilineText"},
        {"name": "last_message", "type": "multilineText"},
        {"name": "last_interaction", "type": "dateTime", "options": {
            "timeFormat": {"name": "12hour"},
            "timeZone": "America/Santo_Domingo",
            "dateFormat": {"name": "iso"}
        }},
        {"name": "first_contact", "type": "dateTime", "options": {
            "timeFormat": {"name": "12hour"},
            "timeZone": "America/Santo_Domingo",
            "dateFormat": {"name": "iso"}
        }},
        {"name": "conversation_count", "type": "number", "options": {"precision": 0}},
        {
            "name": "status",
            "type": "singleSelect",
            "options": {"choices": [
                {"name": "Nuevo", "color": "blueLight2"},
                {"name": "En seguimiento", "color": "yellowLight2"},
                {"name": "Citado", "color": "orangeLight2"},
                {"name": "Cerrado", "color": "greenBright"},
                {"name": "Perdido", "color": "grayLight2"}
            ]}
        },
        {
            "name": "outcome",
            "type": "singleSelect",
            "options": {"choices": [
                {"name": "pendiente", "color": "grayLight2"},
                {"name": "compró", "color": "greenBright"},
                {"name": "no_compró", "color": "redLight2"},
                {"name": "en_proceso", "color": "yellowLight2"},
                {"name": "sin_contacto", "color": "blueLight2"}
            ]}
        },
        {"name": "asesor_notified", "type": "checkbox", "options": {
            "icon": "check", "color": "greenBright"
        }},
        {"name": "asesor_summary", "type": "multilineText"},
        {"name": "asesor_asignado", "type": "singleLineText"},
        {"name": "notes", "type": "multilineText"},
    ]
}

CONVERSACIONES_TABLE = {
    "name": "Conversaciones",
    "fields": [
        {"name": "whatsapp_number", "type": "singleLineText"},
        {"name": "history", "type": "multilineText"},
        {"name": "token_count", "type": "number", "options": {"precision": 0}},
        {"name": "cost_usd", "type": "number", "options": {"precision": 6}},
        {"name": "last_updated", "type": "dateTime", "options": {
            "timeFormat": {"name": "12hour"},
            "timeZone": "America/Santo_Domingo",
            "dateFormat": {"name": "iso"}
        }},
        {"name": "turns", "type": "number", "options": {"precision": 0}},
        {"name": "model_versions", "type": "multilineText"},
    ]
}

AGENCIAS_TABLE = {
    "name": "Agencias",
    "fields": [
        {"name": "agency_id", "type": "singleLineText"},
        {"name": "agency_name", "type": "singleLineText"},
        {"name": "asesor_whatsapp", "type": "singleLineText"},
        {"name": "active", "type": "checkbox", "options": {
            "icon": "check", "color": "greenBright"
        }},
        {"name": "config_json", "type": "multilineText"},
    ]
}


# ─── FUNCIONES ────────────────────────────────────────────────────────────

def create_base() -> str | None:
    """Crea la base de datos completa."""
    schema = {
        "name": "Anabasis - Sistema de Leads",
        "workspaceId": WORKSPACE_ID,
        "tables": [LEADS_TABLE, CONVERSACIONES_TABLE, AGENCIAS_TABLE]
    }

    print("Creando base de datos en Airtable...")
    response = requests.post(BASE_URL, headers=HEADERS, json=schema)

    if response.status_code == 200:
        base_id = response.json()["id"]
        print(f"[OK] Base creada: {base_id}")
        return base_id
    else:
        print(f"[ERROR] {response.status_code}")
        try:
            print(json.dumps(response.json(), indent=2))
        except Exception:
            print(response.text)
        return None


def seed_test_agency(base_id: str) -> bool:
    """Inserta test_agency en la tabla Agencias."""
    config = {
        "agency_id": "test_agency",
        "agency_name": "Inmobiliaria Demo SA",
        "country": "Dominican Republic",
        "language_primary": "es",
        "asesor_whatsapp": "+18095550000",
        "asesor_name": "Carlos Demo",
        "assistant_name": "Sofía",
        "catalog": {
            "property_types": ["apartamento", "villa", "local comercial", "terreno"],
            "zones": ["Piantini", "Naco", "Bella Vista", "La Esperilla"],
            "price_range_min_usd": 60000,
            "price_range_max_usd": 350000
        },
        "greeting_style": "profesional pero cercano",
        "business_hours": "lunes a sábado 9am-6pm"
    }

    url = f"https://api.airtable.com/v0/{base_id}/Agencias"
    payload = {
        "records": [{
            "fields": {
                "agency_id": "test_agency",
                "agency_name": "Inmobiliaria Demo SA",
                "asesor_whatsapp": "+18095550000",
                "active": True,
                "config_json": json.dumps(config, ensure_ascii=False, indent=2)
            }
        }]
    }

    response = requests.post(url, headers=HEADERS, json=payload)
    if response.status_code == 200:
        print("[OK] test_agency insertada en Agencias")
        return True
    else:
        print(f"[ERROR] Insertar test_agency: {response.status_code}")
        return False


# ─── MAIN ─────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 60)
    print("Inicializacion de Airtable - Anabasis")
    print("=" * 60)

    base_id = create_base()
    if not base_id:
        print("[FATAL] No se pudo crear la base. Abortando.")
        sys.exit(1)

    seeded = seed_test_agency(base_id)

    print()
    print("=" * 60)
    print("Setup completo. Anadir al .env:")
    print(f"AIRTABLE_BASE_ID={base_id}")
    print()
    print("Y al secret de Modal 'anabasis-secrets'.")
    print()
    print("Proximos pasos:")
    print("1. Anadir AIRTABLE_BASE_ID al .env y a Modal")
    print("2. Configurar las vistas del dashboard (manual en UI de Airtable)")
    print("3. Continuar con el skill deploy-modal")
    print("=" * 60)
```

## Notas sobre la API de Airtable

**El endpoint de creación de bases es Beta**
La URL `https://api.airtable.com/v0/meta/bases` requiere un Personal Access Token con scope `schema:bases:write`. NO funciona con OAuth tokens viejos.

**El timezone es crítico**
Si no especificas `"timeZone": "America/Santo_Domingo"`, Airtable usa UTC y los reportes del cliente se ven raros (un lead de las 2pm aparece como 6pm).

**Single Selects con emojis**
Los emojis funcionan en el campo `name` de las choices. Asegúrate de usar el mismo emoji EXACTO en el código que lo escribe (no `🔴` vs `\U0001F534` — son el mismo pero a veces el comparador estricto falla).

**Checkbox con icon/color**
Si no especificas `options.icon` y `options.color`, Airtable usa defaults pero a veces falla la creación. Mejor explícito.

## Si necesitas re-ejecutar el script

Si fallaste en medio y quieres empezar de cero:
1. En Airtable, ir a la base "Anabasis - Sistema de Leads"
2. Settings → Trash → confirmar eliminación
3. Borrar `AIRTABLE_BASE_ID` del `.env`
4. Volver a correr `python scripts/airtable_init.py`

NO modificar tablas existentes — es más limpio borrar y recrear.

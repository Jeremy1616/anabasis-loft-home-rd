# Config Loader Pattern — Protección contra Path Traversal

Implementación de referencia para `core/utils/config_loader.py`.

## El problema que resuelve

El código original tenía:
```python
config_path = f"config/agencies/{agency_id}.json"
```

Si `agency_id = "../../../etc/passwd"`, Python lee `/etc/passwd`. Esto es **path traversal** y es una vulnerabilidad CRÍTICA porque viene del input externo (n8n recibe el `agency_id` desde el payload).

## Defensa en 3 capas

1. **Whitelist primero** — el `agency_id` debe estar en `ALLOWED_AGENCY_IDS`
2. **Regex de caracteres permitidos** — solo `[a-z0-9_]`
3. **Verificación post-construcción** — el path final debe estar dentro de `config/agencies/`

Si cualquiera falla, lanza ValueError.

## Archivo completo

```python
"""
core/utils/config_loader.py

Carga configuración de agencias con protección contra path traversal.
ÚNICO punto del código que toca el filesystem para leer configs.
"""

import os
import json
from typing import Dict, Any
from core.utils.security import sanitize_agency_id


# Directorio base donde viven los configs (resuelto una vez al importar)
CONFIG_BASE_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "config", "agencies")
)


def load_agency_config(agency_id: str) -> Dict[str, Any]:
    """
    Carga el JSON de configuración de una agencia.
    
    Tres protecciones contra path traversal:
    1. sanitize_agency_id valida contra whitelist + regex
    2. os.path.abspath resuelve cualquier ".." en el path
    3. startswith verifica que el path final está dentro de CONFIG_BASE_DIR
    
    Lanza:
        ValueError si agency_id es inválido o no autorizado
        FileNotFoundError si el archivo no existe (caso legítimo)
        json.JSONDecodeError si el archivo está malformado
    """
    # Capa 1: whitelist + regex
    safe_id = sanitize_agency_id(agency_id)
    
    # Capa 2: construir path absoluto (resuelve cualquier ../)
    config_path = os.path.abspath(
        os.path.join(CONFIG_BASE_DIR, f"{safe_id}.json")
    )
    
    # Capa 3: verificar que el path final está dentro del directorio permitido
    # El "+ os.sep" previene que "config/agencies_evil" pase la check si
    # CONFIG_BASE_DIR es "config/agencies"
    if not config_path.startswith(CONFIG_BASE_DIR + os.sep):
        raise ValueError(
            f"Path traversal detectado para agency_id={agency_id!r}"
        )
    
    # Recién acá leer el archivo (todas las defensas pasaron)
    if not os.path.exists(config_path):
        raise FileNotFoundError(
            f"No existe config para agency_id={safe_id}"
        )
    
    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)
    
    # Validación mínima del schema (campos obligatorios)
    _validate_config_schema(config, safe_id)
    
    return config


def _validate_config_schema(config: dict, agency_id: str) -> None:
    """
    Verifica que el config tenga los campos mínimos requeridos.
    Esto previene crashes en runtime por configs mal armados.
    """
    required_top_level = ["agency_id", "agency_name", "asesor_whatsapp", "catalog"]
    for field in required_top_level:
        if field not in config:
            raise ValueError(
                f"Config de {agency_id} no tiene campo requerido: {field!r}"
            )
    
    required_catalog = ["property_types", "zones", "price_range_min_usd", "price_range_max_usd"]
    for field in required_catalog:
        if field not in config.get("catalog", {}):
            raise ValueError(
                f"Config de {agency_id} no tiene catalog.{field}"
            )
    
    # Coherencia: agency_id del archivo debe coincidir con el del filename
    if config["agency_id"] != agency_id:
        raise ValueError(
            f"Config inconsistente: filename={agency_id} "
            f"pero contenido tiene agency_id={config['agency_id']!r}"
        )
```

## Por qué cada capa importa

**Sin la capa 1**, alguien pasa `agency_id = "secret_internal_config"` y si por accidente existe el archivo, lo lee aunque no debería ser público.

**Sin la capa 2**, `agency_id = "loft_home_rd/../../../etc/passwd"` pasaría la whitelist (no, no pasaría porque la whitelist es exacta, pero ilustra el principio).

**Sin la capa 3**, si CONFIG_BASE_DIR es resuelto incorrectamente o cambia, el path final podría apuntar fuera.

Las tres capas son redundantes a propósito — si una falla, las otras protegen. Esto se llama "defensa en profundidad".

## Test de ataque

```python
# Estos deben fallar con ValueError o FileNotFoundError
ataques = [
    "../../../etc/passwd",
    "loft_home_rd/../../etc/passwd",
    "loft_home_rd; cat /etc/passwd",
    "LOFT_HOME_RD",          # mayúsculas no permitidas
    "loft-home-rd",          # guión no permitido
    "loft home rd",          # espacio no permitido
    "",                      # vacío
    "../" * 100,             # path traversal extremo
    "agency_que_no_existe",  # no está en whitelist
]

for atk in ataques:
    try:
        load_agency_config(atk)
        print(f"❌ FALLA: {atk!r} debería haber sido rechazado")
    except (ValueError, FileNotFoundError) as e:
        print(f"✅ Bloqueado: {atk!r} → {type(e).__name__}")
```

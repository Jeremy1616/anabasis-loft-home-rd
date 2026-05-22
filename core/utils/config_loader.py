"""
core/utils/config_loader.py

Carga la configuración JSON de una agencia desde el filesystem.
Este es el ÚNICO punto del código que toca config/agencies/*.json.

Protección contra path traversal en 3 capas:
  Capa 1 (whitelist + regex)   — sanitize_agency_id() en security.py
  Capa 2 (abspath resolution)  — os.path.abspath resuelve cualquier ../
  Capa 3 (prefix check)        — el path final debe vivir dentro de CONFIG_BASE_DIR
"""

import os
import json
from typing import Dict, Any

from core.utils.security import sanitize_agency_id


# Directorio base de configs — resuelto una sola vez al importar el módulo.
# __file__ = core/utils/config_loader.py  → subimos 2 niveles para llegar a la raíz
CONFIG_BASE_DIR: str = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "config", "agencies")
)


def load_agency_config(agency_id: str) -> Dict[str, Any]:
    """
    Carga y valida el JSON de configuración de una agencia.

    Tres protecciones contra path traversal:
      1. sanitize_agency_id valida contra whitelist + regex
      2. os.path.abspath resuelve cualquier ".." en el path construido
      3. startswith verifica que el path final está dentro de CONFIG_BASE_DIR

    Lanza:
        ValueError       — agency_id inválido o path fuera de directorio permitido
        FileNotFoundError — archivo no existe (caso legítimo: agencia nueva)
        json.JSONDecodeError — archivo malformado
    """
    # Capa 1: whitelist + solo caracteres [a-z0-9_]
    safe_id = sanitize_agency_id(agency_id)

    # Capa 2: construir path y resolver cualquier secuencia ../
    config_path = os.path.abspath(
        os.path.join(CONFIG_BASE_DIR, f"{safe_id}.json")
    )

    # Capa 3: el path final debe estar dentro del directorio permitido.
    # El + os.sep previene que "config/agencies_evil" pase el check
    # si CONFIG_BASE_DIR es "config/agencies" (sin trailing sep son prefijos iguales).
    if not config_path.startswith(CONFIG_BASE_DIR + os.sep):
        raise ValueError(
            f"Path traversal detectado para agency_id={agency_id!r}"
        )

    # Todas las defensas pasaron — recién ahora se toca el filesystem
    if not os.path.exists(config_path):
        raise FileNotFoundError(
            f"No existe config para agency_id={safe_id!r} "
            f"(buscado en: {config_path})"
        )

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    # Validación mínima del schema antes de devolver
    _validate_config_schema(config, safe_id)

    return config


def _validate_config_schema(config: dict, agency_id: str) -> None:
    """
    Verifica que el config tenga los campos mínimos requeridos.

    Previene crashes silenciosos en runtime cuando un config está
    incompleto. Es mejor fallar rápido con mensaje claro al cargar
    que fallar tarde adentro de un agente LangGraph.
    """
    campos_raiz = ["agency_id", "agency_name", "asesor_whatsapp", "catalog"]
    for campo in campos_raiz:
        if campo not in config:
            raise ValueError(
                f"Config de '{agency_id}' no tiene campo requerido: {campo!r}"
            )

    campos_catalog = [
        "property_types",
        "zones",
        "price_range_min_usd",
        "price_range_max_usd",
    ]
    for campo in campos_catalog:
        if campo not in config.get("catalog", {}):
            raise ValueError(
                f"Config de '{agency_id}' no tiene catalog.{campo}"
            )

    # El agency_id dentro del JSON debe coincidir con el nombre del archivo.
    # Si no coinciden, indica un copy-paste incorrecto del archivo base.
    if config["agency_id"] != agency_id:
        raise ValueError(
            f"Config inconsistente: filename='{agency_id}' pero "
            f"contenido tiene agency_id={config['agency_id']!r}"
        )

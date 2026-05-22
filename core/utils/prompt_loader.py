"""
core/utils/prompt_loader.py

Carga prompts desde /prompts/*.txt y sustituye los placeholders {VARIABLE}.
Mantener los prompts en archivos de texto permite editarlos sin tocar Python.
"""

import os
from typing import Dict, Any


# Directorio de prompts — resuelto una sola vez al importar el módulo
PROMPTS_DIR: str = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..", "prompts")
)

# Whitelist de prompts permitidos — previene path traversal vía prompt_name
ALLOWED_PROMPTS = {
    "agent1_es", "agent1_en",
    "agent2_es",
    "agent3_es",
}


def load_prompt(prompt_name: str, variables: Dict[str, Any]) -> str:
    """
    Carga un prompt desde disco y sustituye sus variables.

    Args:
        prompt_name: nombre del archivo sin extensión (ej: "agent1_es")
        variables: dict {NOMBRE_VARIABLE: valor} a sustituir en el template

    Returns:
        El prompt con los placeholders {NOMBRE} reemplazados

    Lanza:
        ValueError       — si prompt_name no está en la whitelist
        FileNotFoundError — si el archivo del prompt no existe
    """
    if prompt_name not in ALLOWED_PROMPTS:
        raise ValueError(f"Prompt no permitido: {prompt_name!r}")

    prompt_path = os.path.join(PROMPTS_DIR, f"{prompt_name}.txt")

    if not os.path.exists(prompt_path):
        raise FileNotFoundError(f"No existe el prompt: {prompt_name}")

    with open(prompt_path, "r", encoding="utf-8") as f:
        template = f.read()

    # Sustituir cada placeholder {NOMBRE} por su valor
    for key, value in variables.items():
        placeholder = "{" + key + "}"
        template = template.replace(placeholder, str(value))

    return template

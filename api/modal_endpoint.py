"""
api/modal_endpoint.py

Endpoint FastAPI deployado en Modal.com.
Es el ÚNICO punto de entrada externo del sistema — todo el tráfico
de n8n llega acá antes de llegar a los agentes LangGraph.

Flujo de seguridad en /run (en orden, no cambiar):
  1. Verificar token X-Anabasis-Token  →  401 si falla
  2. Parsear JSON                       →  400 si malformado
  3. Sanitizar payload completo         →  422 si inválido
  4. Ejecutar el grafo LangGraph        →  500 si el grafo falla

El orden importa: cada capa protege las capas siguientes de procesamiento
innecesario. Si el atacante no tiene token, ni siquiera parseamos el JSON.
"""

import os
import modal
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse

from core.utils.security import (
    verify_request_token,
    sanitize_payload,
    safe_error_response,
)


# ─── CONFIGURACIÓN MODAL ──────────────────────────────────────────────────────

# Imagen base con las dependencias del sistema
imagen = modal.Image.debian_slim(python_version="3.11").pip_install(
    "fastapi",
    "langgraph",
    "langchain-openai",
    "aiohttp",
    "python-dotenv",
)

# Secrets configurados en Modal dashboard (nunca hardcodeados en código)
secrets = [modal.Secret.from_name("anabasis-secrets")]

# App Modal — nombre usado en el dashboard y en los logs
app = modal.App("anabasis-lead-system")


# ─── ENDPOINT PRINCIPAL ───────────────────────────────────────────────────────

@app.function(image=imagen, secrets=secrets, timeout=60)
@modal.asgi_app()  # modal 1.x: monta una app ASGI completa (FastAPI lo es)
def web_app():
    """
    Factory que retorna la aplicación FastAPI.
    Modal llama a esta función para montar el servidor.
    """
    from fastapi import FastAPI

    # Importación lazy: el runner se importa dentro de la función para que
    # Modal no compile el grafo durante el build de la imagen (donde no hay secrets).
    # Al importarse acá, APP_GRAPH se compila una vez por contenedor (cold start).
    from core.runner import run_graph

    fastapi_app = FastAPI(
        title="Anabasis Lead System",
        # No exponer el schema de la API en producción
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @fastapi_app.post("/run")
    async def process_lead(request: Request):
        """
        Procesa un mensaje de lead entrante desde n8n.

        Solo n8n debe llamar a este endpoint — protegido con shared secret.
        Cualquier otra fuente recibe 401.
        """

        # ── Capa 1: autenticación ──────────────────────────────────────────
        # Importante: NO distinguir "token faltante" de "token incorrecto"
        # en el mensaje de error — eso ayudaría al atacante a refinar.
        token = request.headers.get("X-Anabasis-Token", "")
        if not verify_request_token(token):
            raise HTTPException(status_code=401, detail="No autorizado")

        # ── Capa 2: parseo JSON ────────────────────────────────────────────
        try:
            raw_payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="JSON inválido")

        # ── Capa 3: sanitización ───────────────────────────────────────────
        # Acá sí se da detalle del error: el cliente legítimo (n8n) necesita
        # saber qué campo envió mal para poder corregirlo.
        # Pero SOLO el mensaje de error, nunca el traceback completo.
        try:
            payload = sanitize_payload(raw_payload)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))

        # ── Capa 4: ejecución del grafo ────────────────────────────────────
        # Recién acá se invoca LangGraph y se gastan tokens de OpenAI.
        # El payload ya viene autenticado y sanitizado. Cualquier excepción
        # se convierte en respuesta genérica segura (sin exponer str(e)).
        try:
            result = run_graph(
                current_message=payload["current_message"],
                lead_phone=payload["lead_phone"],
                history=payload.get("history", []),
                lead_id=payload.get("lead_id"),
                agency_id=payload["agency_id"],
            )
            return JSONResponse(content=result)
        except Exception as e:
            response = safe_error_response(e, payload.get("lead_phone"))
            return JSONResponse(content=response, status_code=500)

    @fastapi_app.get("/health")
    async def health():
        """
        Health check público — no requiere autenticación.

        Devuelve solo status y nombre del servicio.
        NUNCA incluir versiones, env vars, stats ni lista de endpoints.
        Útil para uptime monitoring y verificación post-deploy.
        """
        return {"status": "ok", "service": "anabasis-lead-system"}

    return fastapi_app

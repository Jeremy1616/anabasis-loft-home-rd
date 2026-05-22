# Modal Endpoint Structure — `api/modal_endpoint.py`

Estructura completa del endpoint Modal con la capa de seguridad ya integrada del skill setup-security.

## Archivo completo

```python
"""
api/modal_endpoint.py

Endpoint Modal del sistema Anabasis.
Punto de entrada externo - n8n lo llama después de recibir webhook de Meta.

Deploy:
    modal deploy api/modal_endpoint.py

URL resultante (ejemplo):
    https://tu-usuario--anabasis-lead-system-web-app.modal.run

Endpoints expuestos:
    POST /run     - procesar mensaje de lead (requiere autenticación)
    GET  /health  - health check (público)
"""

import modal


# ─── CONFIGURACIÓN DEL CONTENEDOR ────────────────────────────────────────

# Imagen base con todas las dependencias
image = modal.Image.debian_slim(python_version="3.11").pip_install_from_requirements(
    "requirements.txt"
)

# App de Modal
app = modal.App("anabasis-lead-system")

# Secrets (configurados previamente en modal.com/secrets)
secrets = [modal.Secret.from_name("anabasis-secrets")]


# ─── CLASE PRINCIPAL ─────────────────────────────────────────────────────

@app.cls(
    image=image,
    secrets=secrets,
    cpu=0.5,
    memory=512,
    min_containers=0,       # escala a 0 en free tier
    max_containers=3,       # tope de costos accidentales
    timeout=60,             # 60s max por request
)
class LeadSystemEndpoint:
    """
    Clase principal que mantiene el grafo en memoria.
    Modal crea una instancia por contenedor y la reutiliza.
    """

    @modal.enter()
    def initialize(self):
        """
        Se ejecuta UNA vez cuando el contenedor inicia.
        Aquí compilamos el grafo para que esté listo en los siguientes requests.
        """
        # Importar acá (no a nivel de módulo) para que sea parte del contenedor
        from core.runner import run_graph
        self.run_graph_fn = run_graph
        print("[INIT] LangGraph inicializado")

    @modal.method()
    def run(self, payload: dict) -> dict:
        """
        Procesa un mensaje. Llamado desde el endpoint HTTP.

        Esta función recibe payload YA SANITIZADO por el endpoint web.
        No hace validación adicional aquí.
        """
        return self.run_graph_fn(
            current_message=payload["current_message"],
            lead_phone=payload["lead_phone"],
            history=payload.get("history", []),
            lead_id=payload.get("lead_id"),
            agency_id=payload.get("agency_id", "loft_home_rd")
        )


# ─── ENDPOINT HTTP ───────────────────────────────────────────────────────

@app.function(
    image=image,
    secrets=secrets,
    timeout=60,
)
@modal.fastapi_app()
def web_app():
    """FastAPI wrapper para exponer como HTTP endpoint."""
    from fastapi import FastAPI, Request, HTTPException
    from fastapi.responses import JSONResponse

    # Imports de la capa de seguridad
    from core.utils.security import (
        verify_request_token,
        sanitize_payload,
        safe_error_response,
    )

    fastapi_app = FastAPI(title="Anabasis Lead System", version="1.0.0")

    @fastapi_app.post("/run")
    async def process_lead(request: Request):
        """
        Procesa un mensaje de lead.
        Requiere header X-Anabasis-Token con el N8N_SHARED_SECRET.
        """

        # Capa 1: autenticación
        token = request.headers.get("X-Anabasis-Token", "")
        if not verify_request_token(token):
            raise HTTPException(status_code=401, detail="No autorizado")

        # Capa 2: parseo JSON
        try:
            raw_payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="JSON inválido")

        # Capa 3: sanitización
        try:
            payload = sanitize_payload(raw_payload)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))

        # Capa 4: ejecución del grafo
        try:
            endpoint = LeadSystemEndpoint()
            result = endpoint.run.remote(payload)
            return JSONResponse(content=result)
        except Exception as e:
            response = safe_error_response(e, payload.get("lead_phone"))
            return JSONResponse(content=response, status_code=500)

    @fastapi_app.get("/health")
    async def health():
        """Health check público. No requiere autenticación."""
        return {
            "status": "ok",
            "service": "anabasis-lead-system",
            "version": "1.0.0"
        }

    return fastapi_app
```

---

## Por qué esta estructura

**Separación entre `@app.cls()` y `@app.function()` con `@modal.fastapi_app()`:**

- `@app.cls()` mantiene estado (el grafo compilado) entre requests del mismo contenedor
- `@modal.fastapi_app()` expone el endpoint HTTP que llama a la clase

Esta separación permite que el grafo se compile UNA vez cuando el contenedor arranca, y los siguientes requests son rápidos.

**El `@modal.enter()` carga el grafo:**

Sin este decorador, el grafo se compilaría en cada request (200-500ms perdidos). Con él, solo se compila al cold start.

**Por qué `endpoint = LeadSystemEndpoint()` y luego `endpoint.run.remote(payload)`:**

Modal usa `.remote()` para distinguir entre llamada local y llamada distribuida. En el endpoint web estamos pidiendo a Modal que ejecute el método en un contenedor (potencialmente diferente del que recibió la HTTP request).

---

## El flujo completo de un request

```
1. n8n hace POST /run con X-Anabasis-Token y payload JSON

2. Modal recibe el request en `process_lead()`:
   - Verifica token (rechaza si inválido → 401)
   - Parsea JSON (rechaza si malformado → 400)
   - Sanitiza payload (rechaza si inválido → 422)

3. Modal invoca LeadSystemEndpoint.run.remote(payload):
   - Si no hay contenedor activo: cold start (~3-8 segundos)
   - Si hay contenedor activo: reusa (~10-50ms overhead)

4. Dentro del contenedor:
   - @modal.enter() ya ejecutó initialize() (grafo compilado)
   - run() llama a self.run_graph_fn(...) (alias de core.runner.run_graph)
   - El grafo ejecuta: agent1 → agent2 → agent3 → END
   - Resultado retorna a process_lead()

5. Modal devuelve JSONResponse al cliente
```

Tiempos típicos:
- Cold start: 3-8 segundos
- Warm request: 4-8 segundos (la mayoría es tiempo de OpenAI)
- Sin OpenAI (error temprano): <500ms

---

## Variables de la imagen Docker

`modal.Image.debian_slim(python_version="3.11")` usa una imagen mínima de Debian con Python 3.11.

Si en el futuro necesitas paquetes del sistema (raro):

```python
image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("git", "curl")
    .pip_install_from_requirements("requirements.txt")
)
```

Para el MVP no es necesario — todas las dependencias son Python puro.

---

## Cuándo redeployar vs cuándo NO

**Redeployar requerido:**
- Cambios en cualquier archivo .py
- Cambios en `requirements.txt`
- Cambios en `prompts/*.txt`
- Cambios en `config/agencies/*.json`

**NO requiere redeploy:**
- Cambios en secrets (Modal los actualiza dinámicamente)
- Cambios en n8n
- Cambios en Airtable

Si no estás seguro: redeploya. Tarda 20-40 segundos y no causa downtime.

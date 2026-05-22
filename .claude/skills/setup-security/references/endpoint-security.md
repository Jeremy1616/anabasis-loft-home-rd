# Endpoint Security — Modal Endpoint Protegido

Cómo proteger el endpoint `/run` de Modal. Este es el ÚNICO punto de entrada externo del sistema, así que toda la defensa concentra acá.

## El endpoint protegido completo

```python
"""
api/modal_endpoint.py — versión con seguridad completa.
"""

import json
import modal
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse

from core.utils.security import (
    verify_request_token,
    sanitize_payload,
    safe_error_response,
)


# ... (configuración Modal igual que antes) ...


@app.function(image=image, secrets=secrets, timeout=60)
@modal.fastapi_app()
def web_app():
    from fastapi import FastAPI
    
    fastapi_app = FastAPI(title="Anabasis Lead System")
    
    @fastapi_app.post("/run")
    async def process_lead(request: Request):
        """
        Procesa un mensaje de lead. Llamado solo por n8n.
        
        Flujo de seguridad:
        1. Verificar token de autenticación (401 si falla)
        2. Parsear body JSON (400 si malformado)
        3. Sanitizar todo el payload (422 si inválido)
        4. Recién ahí ejecutar el grafo
        """
        
        # ── Capa 1: autenticación ──────────────────────────────────────
        token = request.headers.get("X-Anabasis-Token", "")
        if not verify_request_token(token):
            # Importante: NO decir "token inválido" vs "token faltante"
            # Eso ayudaría a un atacante a refinar su ataque
            raise HTTPException(status_code=401, detail="No autorizado")
        
        # ── Capa 2: parseo JSON ────────────────────────────────────────
        try:
            raw_payload = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="JSON inválido")
        
        # ── Capa 3: sanitización ───────────────────────────────────────
        try:
            payload = sanitize_payload(raw_payload)
        except ValueError as e:
            # Acá sí se puede dar info — el cliente legítimo necesita
            # saber qué campo mandó mal. Pero solo el mensaje, no el traceback.
            raise HTTPException(status_code=422, detail=str(e))
        
        # ── Capa 4: ejecución ──────────────────────────────────────────
        # Recién acá llamamos al grafo. Si falla, capturamos genérico.
        try:
            endpoint = LeadSystemEndpoint()
            result = endpoint.run.remote(payload)
            return JSONResponse(content=result)
        except Exception as e:
            response = safe_error_response(e, payload.get("lead_phone"))
            return JSONResponse(content=response, status_code=500)
    
    @fastapi_app.get("/health")
    async def health():
        """Health check público (no requiere auth)."""
        return {"status": "ok", "service": "anabasis-lead-system"}
    
    return fastapi_app
```

## Por qué este orden importa

1. **Token primero, antes de parsear JSON** — si el atacante no tiene token, ni siquiera gastamos CPU parseando su payload. Defensa contra DoS barato.

2. **Parseo antes de sanitización** — obvio, no podés sanitizar lo que no parseaste.

3. **Sanitización antes de ejecución** — el grafo es caro (consume tokens OpenAI). Solo lo invocamos con payload ya validado.

4. **Try-except solo alrededor de la ejecución** — los errores de las capas 1-3 deben propagar como HTTPException con códigos específicos. El except genérico es solo para errores inesperados del grafo.

## Códigos HTTP — cuáles devolver

- **401** → token inválido o faltante
- **400** → JSON malformado (no es JSON parseable)
- **422** → JSON válido pero contenido inválido (teléfono mal formateado, etc.)
- **500** → error inesperado durante ejecución del grafo
- **200** → todo OK

NO usar 403 — eso implica "estás autenticado pero sin permisos", que no es nuestro caso.

## Configuración del lado de n8n

En el nodo HTTP Request de n8n que llama a Modal, añadir el header:

```
Headers:
  Content-Type: application/json
  X-Anabasis-Token: {{ $env.N8N_SHARED_SECRET }}
```

El secret debe estar configurado como variable de entorno en Railway:
- Nombre: `N8N_SHARED_SECRET`
- Valor: el mismo string hex de 32 bytes que pusiste en Modal

## Test de ataque al endpoint

```bash
URL="https://tu-url.modal.run"

# 1. Sin token — debe dar 401
curl -X POST $URL/run \
  -H "Content-Type: application/json" \
  -d '{"current_message": "test", "lead_phone": "+18095551234"}'
# Esperado: {"detail": "No autorizado"} con status 401

# 2. Token incorrecto — debe dar 401
curl -X POST $URL/run \
  -H "X-Anabasis-Token: wrong" \
  -H "Content-Type: application/json" \
  -d '{"current_message": "test", "lead_phone": "+18095551234"}'
# Esperado: 401

# 3. Token correcto pero payload malicioso — debe dar 422
curl -X POST $URL/run \
  -H "X-Anabasis-Token: $REAL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"current_message": "test", "lead_phone": "+18095551234", "agency_id": "../../../etc/passwd"}'
# Esperado: 422 con "agency_id con caracteres inválidos"

# 4. Mensaje gigante — debe dar 422
curl -X POST $URL/run \
  -H "X-Anabasis-Token: $REAL_TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"current_message\": \"$(python -c 'print("x"*5000)')\", \"lead_phone\": \"+18095551234\"}"
# Esperado: 422 "current_message excede 4000 chars"

# 5. Payload válido — debe dar 200
curl -X POST $URL/run \
  -H "X-Anabasis-Token: $REAL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"current_message": "Hola", "lead_phone": "+18095551234", "agency_id": "test_agency"}'
# Esperado: 200 con respuesta del grafo
```

## Health check público — ¿es seguro?

Sí. El `/health` no toca ningún recurso ni revela información sensible. Solo confirma que el servicio está vivo. Útil para:
- Monitoreo externo (uptime checks)
- Verificación post-deploy
- Ping anti-cold-start si en el futuro lo necesitás

Lo que NO debe devolver `/health`:
- Versiones de librerías
- Variables de entorno
- Stats de uso
- Lista de endpoints disponibles

Solo: `{"status": "ok", "service": "anabasis-lead-system"}`. Punto.

---
name: deploy-modal
description: Configura, deploya y mantiene el sistema Anabasis en Modal.com — la plataforma serverless donde corre el grafo LangGraph. Cubre el setup inicial de Modal CLI desde Cuba (sin restricciones OFAC), la configuración de secrets, el endpoint FastAPI con seguridad, el manejo de cold starts en free tier, los costos esperados y el rollback. Usar SIEMPRE que el usuario quiera deployar, redeployar, configurar Modal, depurar el endpoint, ver logs, manejar secrets, optimizar cold starts o cuando mencione "Modal", "deploy", "endpoint serverless", "cold start", "Modal secrets" o "modal deploy". También usar antes de cualquier cambio en `api/modal_endpoint.py` o configuración de contenedores.
---

# Deploy Modal — Anabasis

Configurar Modal.com para correr el grafo LangGraph como API serverless. Modal es el host del backend — n8n lo llama, él ejecuta el grafo, devuelve resultado.

## Por qué Modal y no otra plataforma

- **Sin restricciones OFAC** — funciona desde Cuba (AWS, GCP, Azure no funcionan)
- **Free tier generoso** — $30 USD de crédito/mes, suficiente para ~100K requests
- **Cold start <2 segundos** — vs 5-10s en Vercel Functions o AWS Lambda
- **Sin tarjeta de crédito requerida** para el free tier
- **Deploy en 30 segundos** con un comando

## Prerequisitos

Antes de empezar:
- Python 3.11 instalado en local
- Skills `setup-security` y `build-agent` completos
- `core/runner.py` funcionando en local
- `OPENAI_API_KEY` y `AIRTABLE_API_KEY` listos en `.env`

## Orden de implementación

1. Instalar Modal CLI y autenticar
2. Crear el secret `anabasis-secrets` en el dashboard de Modal
3. Construir `api/modal_endpoint.py` con seguridad completa
4. Construir `requirements.txt`
5. Deployar
6. Verificar health check
7. Configurar n8n con la URL del endpoint
8. Documentar URL y secrets en un sitio seguro

## Paso 1 — Instalación y autenticación

```bash
pip install modal

# Autenticar (abre navegador automáticamente)
modal token new
```

El token queda guardado en `~/.modal.toml`. No requiere tarjeta de crédito.

Detalles del proceso en `references/modal-setup.md`.

## Paso 2 — Crear el secret en Modal

Ir a **modal.com/secrets** → "New secret" → Custom.

Nombre: `anabasis-secrets`

Variables a añadir (todas las del `.env`):
```
OPENAI_API_KEY=sk-...
AIRTABLE_API_KEY=pat...
AIRTABLE_BASE_ID=app...
N8N_SHARED_SECRET=<el hex de 32 bytes>
META_APP_SECRET=...
ASESOR_WHATSAPP=+1829XXXXXXX
AGENT2_MODEL=gpt-4o-mini
```

NOTA: `AGENT2_MODEL=gpt-4o-mini` durante desarrollo. Cambiar a `gpt-4o` solo cuando vayas a validar calidad final con el cliente.

## Paso 3 — Construir el endpoint

El endpoint protegido completo está documentado en el skill `setup-security` (`references/endpoint-security.md`). Aquí solo se añade la configuración específica de Modal.

Estructura del archivo en `references/modal-endpoint-structure.md`. Resumen:

- Decorador `@app.cls()` con `cpu=0.5`, `memory=512`, `min_containers=0`
- `@modal.enter()` carga el grafo una vez al iniciar el contenedor
- `@modal.method()` para el método `run()`
- `@modal.fastapi_app()` expone el endpoint HTTP `/run` y `/health`

## Paso 4 — requirements.txt

Lista exacta de dependencias en `references/requirements.md`:

```
langgraph>=0.2.0
langchain-openai>=0.2.0
langchain-core>=0.3.0
modal>=0.63.0
fastapi>=0.110.0
pydantic>=2.0.0
aiohttp>=3.9.0
requests>=2.31.0
python-dotenv>=1.0.0
```

NO incluir `pyairtable` — el sistema usa requests directamente para Airtable.

## Paso 5 — Deploy

```bash
# Desde la raíz del proyecto
modal deploy api/modal_endpoint.py
```

Output esperado:
```
✓ Created objects.
Web endpoint URL: https://tu-usuario--anabasis-lead-system-web-app.modal.run

View Deployment: https://modal.com/apps/tu-usuario/anabasis-lead-system
```

**Guardar la URL** — la necesitas para n8n y para todos los tests subsiguientes.

## Paso 6 — Health check

```bash
# Verificar que el deployment funciona
curl https://TU-URL.modal.run/health
# Esperado: {"status": "ok", "service": "anabasis-lead-system"}

# Verificar autenticación funciona (sin token debe dar 401)
curl -X POST https://TU-URL.modal.run/run \
  -H "Content-Type: application/json" \
  -d '{"current_message":"test","lead_phone":"+18095551234"}'
# Esperado: 401 No autorizado
```

Si /health falla, hay problema con el deployment. Si /run sin token NO da 401, hay problema con la seguridad.

## Paso 7 — Logs y debugging

```bash
# Ver logs en tiempo real
modal app logs anabasis-lead-system

# Ver logs de las últimas 100 líneas
modal app logs anabasis-lead-system --last 100
```

Patrones de logs a buscar:
- `[ERROR]` → revisar inmediatamente
- `Rate limited` → ajustar rate limiting
- Tiempo de respuesta > 15s → posible cold start, considerar warm-up

Más en `references/debugging.md`.

## Paso 8 — Cold start y warm-up

Free tier escala a 0 contenedores cuando no hay tráfico. El primer request después de inactividad tarda 3-8 segundos.

**Para el MVP esto está bien** — 15 leads diarios = sistema mayormente "frío" pero el cliente no nota la diferencia entre 1 segundo y 5 segundos en WhatsApp.

**Si quieres eliminar cold starts** (cuando ya factures):
- Editar `min_containers=1` en el endpoint
- Costo adicional: ~$5 USD/mes
- O hacer ping cada 5 minutos al `/health` desde n8n (gratis pero menos elegante)

## Costos reales esperados

Para 15 leads diarios = ~450 requests/mes:

| Concepto | Cantidad | Costo |
|---|---|---|
| Modal compute | ~450 requests × ~3s | ~$0.20 USD |
| Bandwidth | ~5 MB/mes | ~$0.00 |
| Storage | < 1 GB | $0.00 |
| **Total Modal** | | **~$0.20 USD** |

Free tier cubre esto 100x. Modal no es preocupación de costos para el MVP.

## Rollback

Si algo falla en producción:

```bash
# Modal no tiene rollback automático en free tier
# El patrón es: revertir en git y re-deployar
git log --oneline -5
git revert HEAD
modal deploy api/modal_endpoint.py
```

El re-deploy tarda 20-40 segundos. **No hay downtime** porque Modal mantiene el contenedor viejo hasta que el nuevo está listo.

## Decisiones de configuración documentadas

**`cpu=0.5, memory=512`** — suficiente para LangGraph. Más recursos = más costo sin beneficio para este workload.

**`min_containers=0`** durante MVP — escala a 0 cuando no hay tráfico. Cuando factures puedes subir a 1 para eliminar cold starts.

**`max_containers=3`** — máximo 3 contenedores en paralelo. Con 15 leads diarios nunca llegamos ni cerca. Pone un techo a costos accidentales.

**`timeout=60`** — 60 segundos máximo por request. El grafo tarda ~5-10s normalmente. Si tarda 60s hay un problema serio que vale la pena cortar.

## Reglas al implementar

**Modal secrets se actualizan en el dashboard, no en código.** Si cambias `OPENAI_API_KEY`, vas a modal.com/secrets, editas, y el próximo request usa el nuevo valor. No requiere re-deploy.

**Re-deploy cuando cambies código del grafo.** Cambiar prompts, lógica de agentes, schema del state — todo requiere `modal deploy`. Cambiar secrets no.

**El `APP_GRAPH` global se compila una vez por contenedor.** Si cambias el grafo y haces deploy, el siguiente request triggerea un cold start y compila la nueva versión.

**NO usar `modal run` para producción.** Ese comando es para testing en local con código de Modal. Para producción siempre `modal deploy`.

## Patrones que NUNCA usar

```python
# NUNCA - hardcodear secrets
OPENAI_API_KEY = "sk-proj-xxx"

# NUNCA - print de datos sensibles
print(f"Lead message: {state['current_message']}")

# NUNCA - timeout muy largo
@app.cls(timeout=600)  # 10 minutos — costos descontrolados

# NUNCA - sin manejo de errores en el endpoint
@modal.method()
def run(self, payload):
    return run_graph(**payload)  # si falla, expone stack trace

# SIEMPRE
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
print(f"Lead {hash(state['current_message'])[:8]} procesado")  # hash en vez de contenido
@app.cls(timeout=60)
@modal.method()
def run(self, payload):
    try:
        return run_graph(**payload)
    except Exception as e:
        return safe_error_response(e, payload.get("lead_phone"))
```

## Criterio de "skill completo"

1. `modal deploy` ejecutado exitosamente
2. Health check responde 200
3. POST sin token devuelve 401
4. POST con token correcto y payload válido devuelve 200 con respuesta del grafo
5. URL del endpoint documentada y compartida con n8n
6. Logs visibles sin errores en las últimas 10 invocaciones
7. Cold start medido en < 8 segundos

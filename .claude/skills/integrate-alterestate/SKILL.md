---
name: integrate-alterestate
description: Integra el sistema Anabasis con AlterEstate, el CRM inmobiliario que usa Loft Home RD, para que cada lead calificado se cree automáticamente como prospecto en su CRM. Usar SIEMPRE que el usuario quiera conectar el sistema con AlterEstate, mencione "AlterEstate", "CRM", "prospecto", "lead en el CRM", "sincronización con CRM", o cuando esté listo para que los leads calificados aparezcan en el CRM del cliente automáticamente. También usar para diagnosticar problemas de integración con AlterEstate, descubrir endpoints específicos de su API, o cuando lleguen las credenciales del cliente.
---

# Integrate AlterEstate — Anabasis

Conectar el sistema con el CRM de Loft Home RD. Cuando el sistema clasifica un lead como caliente, se crea automáticamente como prospecto en AlterEstate para que el asesor lo trabaje desde sus herramientas habituales.

## Por qué esta integración importa

Sin ella, Alexander tiene que copiar manualmente los datos del lead desde Airtable a AlterEstate. Con ella, el lead caliente aparece en su pipeline normal de trabajo sin fricción. Es lo que diferencia "sistema separado" de "sistema integrado al flujo del cliente".

## Lo que sabemos vs lo que falta descubrir

### Confirmado sobre AlterEstate
- Tienen API pública documentada en `dev.alterestate.com`
- La documentación oficial detalla endpoints, autenticación, error handling, rate limits y ejemplos
- Endpoints documentados: Properties, Developments, Buildings, Leads, Agents
- La API key se obtiene desde Ajustes en la cuenta de AlterEstate
- Tienen integración nativa con Zapier (alternativa a esta integración)
- Soporte: engineering@alterestate.com

### Pendiente de descubrir (necesita la API key real)
- URL exacta del endpoint para crear leads
- Formato del header de autenticación (Bearer token vs API key custom)
- Estructura exacta del payload JSON requerido
- Códigos de error y rate limits específicos
- Si existen endpoints para asignar el lead a un asesor específico

**Estrategia:** construir el módulo de integración con interfaces limpias usando placeholders. Cuando llegue la API key, Claude Code descubre los detalles ejecutando requests reales y completa la implementación.

## Prerequisitos
- Skills `setup-security`, `build-agent` y `deploy-modal` completos
- API key de AlterEstate (pendiente, pedir a Alexander)
- Confirmación del cliente: ¿quieren que TODOS los leads vayan a AlterEstate, solo los calientes, o solo los calientes + tibios?

## Decisión arquitectónica: dónde corre la integración

### Opción A — n8n llama a AlterEstate después de Modal (RECOMENDADA)
```
Modal procesa lead → devuelve a n8n con classification
   ↓
n8n: if classification == "caliente" → POST a AlterEstate
   ↓
n8n: escribe en Airtable
```

Ventajas:
- Si AlterEstate cae, el sistema principal sigue funcionando
- Cambios en la integración no requieren redeployar Modal
- Más fácil de debuggear desde la UI de n8n
- No suma latencia al request de Modal

### Opción B — Modal llama a AlterEstate directamente
Solo si la integración necesita lógica compleja que n8n no maneja bien. No es el caso del MVP.

**Para este skill construimos la Opción A.** El cliente Python en `core/integrations/alterestate_client.py` queda preparado pero solo se llama desde scripts manuales por ahora.

## Orden de implementación

1. Pedir API key de AlterEstate a Alexander
2. `scripts/explore_alterestate.py` — descubrir endpoints reales
3. `core/integrations/alterestate_client.py` — cliente Python
4. Configurar nodo HTTP Request en n8n
5. Definir lógica de qué leads sincronizar
6. Mapeo de campos: nuestro state → payload de AlterEstate
7. Manejo de errores (qué hacer si AlterEstate falla)
8. Validar con `scripts/test_alterestate.py`

## Paso 1 — Obtener API key

En la cuenta de AlterEstate de Alexander:
1. Ir a Ajustes
2. Buscar "API KEY PUBLICO" en parte superior derecha
3. Copiar el valor
4. Añadir al `.env`:

```env
ALTERESTATE_API_KEY=<el_valor>
ALTERESTATE_API_URL=https://app.alterestate.com/api
```

Y al secret de Modal `anabasis-secrets`.

## Paso 2 — Descubrir endpoints reales

```bash
python .claude/skills/integrate-alterestate/scripts/explore_alterestate.py
```

Detalles en `references/api-exploration.md`.

## Paso 3 — Construir el cliente Python

Implementación en `references/alterestate-client.md`. Funciones principales:
- `create_lead(lead_data)` — crea lead en AlterEstate
- `get_agents()` — lista de asesores disponibles (V2 para asignación)
- `update_lead(lead_id, data)` — actualiza lead existente

## Paso 4 — Nodo HTTP Request en n8n

En el workflow, añadir nodo después del que procesa la respuesta de Modal:

```
[Modal Response] → [IF: classification = caliente] → [HTTP Request: AlterEstate]
                       ↓ false
                       (saltar AlterEstate, ir directo a Airtable)
```

Configuración detallada en `references/n8n-node-config.md`.

## Paso 5 — Decidir qué leads sincronizar

**Recomendación inicial:** solo leads calientes (score >= 70).

Razones:
- Reduce ruido en AlterEstate
- El asesor solo ve leads que valen la pena
- Si después se decide ampliar a tibios, es cambiar `>= 70` por `>= 40`

Confirmar con Alexander antes de activar.

## Paso 6 — Mapeo de campos

Tabla completa en `references/field-mapping.md`.

## Paso 7 — Manejo de errores

Si AlterEstate falla, el sistema principal NO debe romperse:
- 4xx: logear y continuar (no es problema del flujo)
- 5xx: reintentar 3 veces con backoff exponencial
- Tras retries fallidos: marcar lead con `alterestate_pending=true` en Airtable
- Cron job semanal (V2) reintenta los pendientes

## Paso 8 — Validación

```bash
python .claude/skills/integrate-alterestate/scripts/test_alterestate.py
```

Tests:
1. Auth funciona (sin API key falla con 401)
2. Crear lead de prueba funciona
3. El lead aparece en AlterEstate (verificar manualmente la primera vez)
4. Borrar el lead de prueba al final

## Decisiones de diseño

**Por qué n8n y no Modal:** mantiene Modal enfocado en ejecutar el grafo. La integración con CRMs es un detalle de orquestación que pertenece a n8n.

**Por qué solo leads calientes inicialmente:** el asesor confía en el sistema cuando los leads son buenos. Si recibe 15 tibios al día, deja de confiar. Mejor empezar conservador.

**Por qué no Zapier:** suma costo (~$20/mes) y latencia. n8n self-hosted hace lo mismo gratis.

## Riesgos conocidos

**Plan de AlterEstate sin API**
Algunos planes básicos pueden no incluir acceso API. Confirmar con Alexander antes de prometer la integración. Si no lo incluye, el sistema funciona igual sin AlterEstate.

**Asignación de leads**
AlterEstate puede tener lógica propia de asignación a agentes. Cuando creamos un lead vía API, no sabemos si se asigna automáticamente. Confirmar antes de producción.

**Brik (asistente IA de AlterEstate)**
Si Loft Home RD activa Brik, hay potencial conflicto. Confirmar con Alexander que NO usan Brik antes de activar.

## Patrones que NUNCA usar

```python
# NUNCA - hardcodear URL
ALTERESTATE_URL = "https://app.alterestate.com/api/leads"

# NUNCA - sin manejo de errores
response = requests.post(url, json=data)
return response.json()  # crashea si responde 500

# NUNCA - bloquear el sistema si AlterEstate falla
if not create_lead_in_alterestate(data):
    raise Exception("CRM falló")  # propaga error al lead

# SIEMPRE
import os
ALTERESTATE_URL = os.getenv("ALTERESTATE_API_URL")

try:
    response = requests.post(url, json=data, timeout=10)
    response.raise_for_status()
except (requests.RequestException, requests.Timeout) as e:
    log_internal_error(e, {"context": "alterestate_create_lead"})
    # No re-raise — el sistema principal sigue
```

## Criterio de "skill completo"

1. API key obtenida y guardada en secrets
2. Endpoints de AlterEstate descubiertos y documentados
3. `core/integrations/alterestate_client.py` implementado
4. Nodo HTTP Request en n8n configurado
5. Test crea un lead real en AlterEstate
6. Manejo de errores verificado
7. Mapeo de campos validado con caso real
8. Alexander confirma que ve el lead en su AlterEstate normal

Si Alexander no tiene aún la API key, marcar como "estructura completa, esperando credenciales" y continuar.

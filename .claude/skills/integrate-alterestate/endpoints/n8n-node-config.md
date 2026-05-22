# N8N Node Config — Integración con AlterEstate

Cómo configurar n8n para que después de recibir la respuesta de Modal, envíe los leads calientes a AlterEstate.

## Posición del nodo en el workflow

```
[Meta Webhook]
    ↓
[Verify Meta Signature]
    ↓
[Get Conversation History from Airtable]
    ↓
[HTTP Request: Modal /run]
    ↓
[Parse Modal Response]
    ↓
[IF: classification == 'caliente']
    ├─ TRUE: [HTTP Request: AlterEstate Create Lead]
    │         ↓
    │       [Continue]
    └─ FALSE: [Continue]
    ↓
[Update Airtable - Lead Record]
    ↓
[Send Reply to Lead via Meta]
    ↓
[IF: action == 'notify_advisor']
    └─ TRUE: [Send WhatsApp to Asesor]
```

## Nodo 1 — IF para filtrar solo calientes

**Tipo:** IF
**Nombre:** `Is Hot Lead?`

**Condición:**
- Value 1: `{{ $json.classification }}`
- Operation: `equal`
- Value 2: `caliente`

Solo los leads que pasan esta condición van al siguiente nodo (AlterEstate). Los tibios y fríos saltan directamente al guardado en Airtable.

## Nodo 2 — HTTP Request a AlterEstate

**Tipo:** HTTP Request
**Nombre:** `Create Lead in AlterEstate`

### Configuración general
- **Method:** POST
- **URL:** `{{ $env.ALTERESTATE_API_URL }}/leads/` *(actualizar después de explore)*
- **Authentication:** None (la pasamos en headers)
- **Send Headers:** ✅
- **Send Body:** ✅
- **Response Format:** JSON

### Headers
```
Authorization: Bearer {{ $env.ALTERESTATE_API_KEY }}
Content-Type: application/json
```

### Body (raw JSON con expresiones de n8n)
```json
{
  "phone": "{{ $json.lead_phone }}",
  "source": "WhatsApp Anabasis",
  "notes": "{{ $json.advisor_summary }}",
  "interested_property_type": "{{ $json.lead_data.property_type }}",
  "preferred_zone": "{{ $json.lead_data.zone }}",
  "budget": {{ $json.lead_data.budget_usd }},
  "timeframe": "{{ $json.lead_data.purchase_timeframe }}",
  "score": {{ $json.score }},
  "quality": "{{ $json.classification }}"
}
```

### Options críticos
- **Timeout:** 10000 (10 segundos)
- **Continue on Fail:** ✅ ACTIVAR

**Importante:** "Continue on Fail" tiene que estar activado. Si no, cuando AlterEstate falle, todo el workflow se detiene y el lead nunca recibe respuesta de WhatsApp.

### Output esperado
Si funciona, AlterEstate devuelve algo así:
```json
{
  "id": "12345",
  "phone": "+18095551234",
  "created_at": "2026-05-21T15:30:00Z"
}
```

Si falla, n8n captura el error pero el workflow continúa al siguiente nodo gracias a "Continue on Fail".

## Nodo 3 — Set para marcar el resultado

**Tipo:** Set (después de AlterEstate)
**Nombre:** `Track AlterEstate Result`

Añade un campo al payload que indica si la sincronización funcionó:

```javascript
// Si AlterEstate respondió 200/201 con un id
alterestate_id: {{ $json.id ? $json.id : "" }}
alterestate_synced: {{ $json.id ? true : false }}
```

Esto se guarda en Airtable junto con el lead para tracking. Si `alterestate_synced=false`, el cron job semanal (V2) puede reintentar.

## Variables de entorno requeridas en Railway

En el servicio de n8n en Railway, configurar:

```env
ALTERESTATE_API_KEY=<el_valor_de_AlterEstate>
ALTERESTATE_API_URL=https://app.alterestate.com/api
```

**Crítico:** los nombres exactos. n8n los lee con `{{ $env.NOMBRE_EXACTO }}`. Si pones `ALTER_ESTATE_KEY` en Railway y `ALTERESTATE_API_KEY` en n8n, no funciona.

## Cómo probar el nodo sin tocar producción

n8n permite ejecutar nodos individualmente:

1. Abrir el workflow en n8n UI
2. Clic derecho en el nodo "Create Lead in AlterEstate"
3. Seleccionar "Execute Node"
4. Pegar un payload de prueba en "Input Data"
5. Ver el response sin afectar el workflow real

Payload de prueba:
```json
{
  "classification": "caliente",
  "score": 85,
  "lead_phone": "+18095559999",
  "advisor_summary": "TEST - Lead de prueba, BORRAR",
  "lead_data": {
    "property_type": "apartamento",
    "zone": "Piantini",
    "budget_usd": 150000,
    "purchase_timeframe": "Inmediato"
  }
}
```

Después de ejecutar, ir manualmente a AlterEstate y borrar el lead de prueba.

## Errores comunes y soluciones

**Error: `401 Unauthorized`**
- Verificar que `ALTERESTATE_API_KEY` está bien escrita en Railway
- Verificar que la key no expiró en AlterEstate
- Probar la key con `curl` antes de configurar n8n

**Error: `422 Unprocessable Entity`**
- El payload no cumple el schema de AlterEstate
- Correr `scripts/explore_alterestate.py` para confirmar los nombres de campos
- Revisar que `budget` es número, no string

**Error: `Field 'phone' is required`**
- n8n no está resolviendo la expresión `{{ $json.lead_phone }}`
- Verificar que el nodo anterior pasa correctamente el campo
- Usar el modo "Edit Expression" de n8n para debuggear

**Workflow se detiene al fallar AlterEstate**
- "Continue on Fail" NO está activado
- Activarlo en las opciones del nodo HTTP Request
- Probar de nuevo, el workflow debe continuar al siguiente nodo

## Por qué este patrón es resiliente

Si AlterEstate cae completamente:
1. El nodo HTTP Request retorna error
2. "Continue on Fail" mantiene el workflow corriendo
3. El nodo "Track Result" marca `alterestate_synced=false`
4. Airtable guarda el lead con ese flag
5. El lead recibe su respuesta de WhatsApp normalmente
6. Alexander ve el lead en Airtable y lo procesa manualmente
7. Cuando AlterEstate vuelva, el cron job reintenta los pendientes

El cliente nunca sabe que algo falló del lado del CRM. Esa es la robustez que necesitamos.

# Endpoint Discovery — Cómo Descubrir el Endpoint de AlterEstate

La documentación pública de AlterEstate solo cubre lectura. El endpoint de creación de leads no está públicamente. Hay 3 formas de obtenerlo, en orden de preferencia.

---

## Forma 1 — Email a [email protected] (recomendada)

Plantilla en el SKILL.md. Respuesta típica en 1-3 días hábiles.

Lo que probablemente respondan:
- URL: algo como `https://api.alterestate.com/v1/leads` o `https://app.alterestate.com/api/leads`
- Method: POST
- Auth: `Authorization: Bearer <api_key>` o `?api_key=<key>` en query string
- Body: JSON con campos como `name`, `phone`, `email`, `source`, `notes`, posibles campos custom

Pedir explícitamente:
- Lista completa de campos disponibles
- Cuáles son obligatorios
- Si soportan campos custom y cómo definirlos
- Rate limits (típicamente 60 req/min para CRMs medianos)

---

## Forma 2 — Inspeccionar el dashboard de AlterEstate

Si la respuesta del email tarda y necesitas avanzar:

1. Alexander inicia sesión en alterestate.com
2. Abre las DevTools del browser (F12)
3. Va a la pestaña Network
4. Crea un lead manualmente en el dashboard de AlterEstate
5. En Network, busca el request POST que se hizo
6. Inspeccionar:
   - URL exacta
   - Headers (Authorization, Cookie)
   - Request body con todos los campos
   - Response

Esto te dará el endpoint interno que usa AlterEstate. Tiene una limitación: ese endpoint puede requerir cookies/sesión en vez de API key, lo que NO es ideal para integraciones programáticas. Solo úsalo como referencia para entender la estructura, no como endpoint final.

---

## Forma 3 — Patrón estándar de CRMs (best guess)

Si nada más funciona, asumir el patrón estándar de la industria:

```
URL:     https://api.alterestate.com/v1/leads
Method:  POST
Auth:    Authorization: Bearer <ALTERESTATE_API_KEY>
Headers: Content-Type: application/json
Body:    JSON estándar de leads
```

Body típico:
```json
{
  "name": "Juan Pérez",
  "phone": "+18095551234",
  "email": "juan@example.com",
  "source": "WhatsApp",
  "interested_in": "apartment",
  "city": "Santo Domingo",
  "budget_min": 100000,
  "budget_max": 200000,
  "notes": "Lead interesado en Piantini, presupuesto $150K, urgente",
  "assigned_to": null,
  "custom_fields": {
    "score": 78,
    "temperature": "hot",
    "ai_qualified": true
  }
}
```

Probar este patrón. Si responde 200/201 → encontraste el endpoint. Si responde 404 → no es esa URL.

---

## Validación con curl

Una vez que tengas un candidato, probar antes de codificar:

```bash
# Test 1: Verificar que el endpoint existe
curl -X OPTIONS "https://api.alterestate.com/v1/leads" \
  -H "Authorization: Bearer TU_API_KEY" \
  -v

# Si responde 200 con header "Allow: POST" → el endpoint existe
# Si responde 404 → URL incorrecta

# Test 2: Crear un lead de prueba mínimo
curl -X POST "https://api.alterestate.com/v1/leads" \
  -H "Authorization: Bearer TU_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "TEST - Borrar",
    "phone": "+18095559999",
    "source": "API Test"
  }'

# Si responde 201 → funciona, anotar la estructura del response
# Si responde 422 → campos faltantes, leer el error
# Si responde 401 → API key incorrecta
# Si responde 403 → API key correcta pero sin permisos
```

---

## Qué hacer con el response

Cuando el POST funciona, AlterEstate típicamente devuelve:

```json
{
  "id": 12345,
  "uid": "lead_abc123xyz",
  "name": "Juan Pérez",
  "phone": "+18095551234",
  "created_at": "2026-05-20T10:30:00Z",
  "url": "https://app.alterestate.com/leads/12345"
}
```

**Guardar el `id` o `uid` en tu sistema** — Lo necesitas para futuras actualizaciones del mismo lead. Va en Airtable como campo `alterestate_lead_id`.

---

## Errores comunes y soluciones

**401 Unauthorized**
- API key inválida o expirada
- Pedir a Alexander que regenere la key en su dashboard

**403 Forbidden**
- API key válida pero sin permisos de escritura
- Probable que el plan de AlterEstate del cliente no incluye API write access
- Confirmar con AlterEstate si el plan actual lo soporta

**422 Unprocessable Entity**
- Campos requeridos faltantes
- Leer `response.json()` para ver qué campo falta

**429 Too Many Requests**
- Rate limit alcanzado
- Implementar retry con backoff exponencial
- Considerar batching si vienen muchos leads juntos

**500 Server Error**
- Problema temporal de AlterEstate
- Retry 3 veces con backoff: 1s, 2s, 4s
- Si persiste, contactar soporte

---

## Plan B — Si AlterEstate no responde

Si después de 1 semana AlterEstate no responde el email:

1. **Mantén el sistema funcionando sin AlterEstate** — los leads se quedan en Airtable
2. **Notifica al asesor por WhatsApp** con el `advisor_summary` del Agente 3
3. **El asesor copia manualmente** el lead a AlterEstate cuando lo va a contactar
4. **Documenta esto como limitación temporal del MVP**
5. **Sigue insistiendo** con AlterEstate cada 2-3 días

NO bloquees el lanzamiento del MVP por esperar a AlterEstate. La integración es importante pero NO es crítica para que el sistema funcione.

---

## Patrón si AlterEstate ofrece webhook entrante en vez de API REST

Algunos CRMs prefieren recibir webhooks (ellos te dan una URL para que tú les envíes) en vez de API REST tradicional. Si es el caso:

1. AlterEstate te da una URL tipo `https://app.alterestate.com/webhook/loft_home_rd/abc123`
2. Tu sistema hace POST a esa URL con el payload
3. La autenticación va en el path (el `abc123`) en vez de en headers

El cliente Python en `references/alterestate-client.md` soporta ambos casos — solo cambian las variables de entorno.

---

## Documentar lo que encontraste

Una vez que el endpoint funcione, **actualizar este archivo** con:

```markdown
## Endpoint confirmado de AlterEstate (actualizado YYYY-MM-DD)

URL: https://endpoint-real.alterestate.com/...
Method: POST
Auth: Bearer token / Query param / Header personalizado
Rate limit: X requests/minuto
Campos confirmados: [lista]
Campos custom soportados: sí/no
```

Esto evita que el siguiente desarrollador tenga que pasar por el mismo proceso de discovery.

---
name: setup-airtable
description: Configura Airtable como base de datos del sistema Anabasis — crea las 3 tablas (Leads, Conversaciones, Agencias), define los campos exactos con sus tipos, vistas para el dashboard del cliente, y los scripts Python para inicializar todo vía API. Usar SIEMPRE que el usuario quiera crear, modificar o entender la base de datos, los campos de Airtable, el schema, el dashboard del cliente, las vistas, o cuando mencione "Airtable", "base de datos", "tabla Leads", "outcome del lead", "dashboard", "score_breakdown" o "tracking de leads". También usar antes de implementar cualquier integración entre el sistema y Airtable.
---

# Setup Airtable — Anabasis

Construir la base de datos completa en Airtable y los scripts para inicializarla. Esta es la "memoria persistente" del sistema y el dashboard que verá Alexander Lantigua de Loft Home RD.

## Por qué Airtable y no otra cosa

- **Dashboard visual nativo** — el cliente ve y filtra leads sin instalar nada
- **Free tier suficiente** — 1,000 records cubren ~6 meses con 15 leads/día
- **API REST simple** — n8n y Python se conectan fácil
- **Sin restricciones OFAC** — funciona desde Cuba
- **Sin servidor que mantener** — versus Postgres self-hosted

## Prerequisitos

Antes de empezar:
- Skill `setup-security` completo (el config_loader ya valida agency_ids)
- Cuenta en Airtable (gratis) — crear en airtable.com
- Personal Access Token con permisos `schema:bases:write` y `data:records:write`

## Orden de implementación

1. Crear Personal Access Token en Airtable (paso manual, 5 minutos)
2. Identificar o crear el Workspace ID
3. `scripts/airtable_init.py` — script de inicialización
4. Ejecutar el script — crea las 3 tablas vía API
5. Configurar vistas del dashboard (paso manual en UI de Airtable)
6. `core/integrations/airtable_client.py` — cliente Python para usar desde el sistema
7. Insertar registro de `loft_home_rd` en la tabla Agencias (cuando lleguen los datos)
8. Validar con `scripts/test_airtable.py`

## Paso 1 — Personal Access Token

En airtable.com/create/tokens crear token con:
- Nombre: `anabasis-system`
- Scopes: `data.records:read`, `data.records:write`, `schema.bases:read`, `schema.bases:write`
- Access: `All current and future bases in [tu workspace]`

Guardar el token (empieza con `pat...`) en `.env`:
```env
AIRTABLE_API_KEY=pat...
AIRTABLE_WORKSPACE_ID=wsp...
```

## Paso 2 — Schema de las 3 tablas

Estructura detallada en `references/tables-schema.md`. Resumen:

**Tabla Leads** (la principal)
- 22 campos incluyendo `whatsapp_number`, `score`, `classification`, `outcome` (para aprendizaje futuro)
- Vista Kanban por `classification` para el cliente
- Vista filtrada "Calientes hoy"

**Tabla Conversaciones**
- 7 campos para guardar historial completo como JSON
- Vinculada a Leads por `whatsapp_number`

**Tabla Agencias** (multi-tenant futuro)
- 5 campos con la config completa de cada agencia
- En el MVP solo tendrá 1-2 registros (test_agency + loft_home_rd)

## Paso 3 — Script de inicialización

Construir `scripts/airtable_init.py`. Implementación completa en `references/init-script.md`.

El script hace 4 cosas:
1. Crea la base "Anabasis - Sistema de Leads"
2. Crea las 3 tablas con todos los campos y opciones
3. Inserta el registro de `test_agency` en la tabla Agencias
4. Imprime el `AIRTABLE_BASE_ID` para añadir al `.env`

## Paso 4 — Ejecutar el script

```bash
python scripts/airtable_init.py
```

Output esperado:
```
Creando base de datos en Airtable...
Base creada: appXXXXXXXXXXXX
Tabla Leads creada con 22 campos
Tabla Conversaciones creada con 7 campos
Tabla Agencias creada con 5 campos
test_agency insertada en Agencias

Anadir al .env:
AIRTABLE_BASE_ID=appXXXXXXXXXXXX
```

Si falla, mirar el código de error de Airtable:
- 401 → token inválido o sin permisos
- 403 → token correcto pero sin acceso a ese workspace
- 422 → schema inválido (revisar campos)

## Paso 5 — Vistas del dashboard (manual)

Esto es lo que ve Alexander. Configuración detallada en `references/dashboard-views.md`. Tres vistas críticas:

1. **Pipeline (Kanban)** — agrupada por `classification`, colores por estado
2. **Calientes Hoy** — filtro: classification=Caliente AND last_interaction=today
3. **Mis Leads** — para asignación futura, filtro: asesor_asignado=current_user

## Paso 6 — Cliente Python

Construir `core/integrations/airtable_client.py`. Tres funciones públicas:
- `get_conversation_history(phone)` → list de mensajes previos
- `upsert_lead(phone, data)` → crea o actualiza lead, retorna record_id
- `save_conversation(phone, history)` → guarda historial completo

Implementación en `references/airtable-client.md`.

## Paso 7 — Insertar loft_home_rd

CUANDO lleguen los datos reales del cliente:
- Asesor principal (Alexander Lantigua): `+1829XXXXXXX`
- Zonas: confirmar con cliente
- Rango precios: `$60,000 - $350,000` USD

Hasta entonces, NO insertar. El sistema funciona con `test_agency`.

## Paso 8 — Validación

```bash
python .claude/skills/setup-airtable/scripts/test_airtable.py
```

Verifica que:
1. Conexión a Airtable funciona
2. Las 3 tablas existen con los campos correctos
3. Se puede crear un lead de prueba
4. Se puede recuperar el historial
5. El registro de test_agency está completo

## Decisiones de diseño documentadas

**Campo `outcome` desde el día 1**
Aunque no lo uses ahora, lo necesitas para el sistema de aprendizaje del Mes 4+. Sin este campo, los datos históricos se pierden y el análisis es imposible retroactivamente.

**Campo `score_breakdown_json`**
Guarda el desglose del score (urgencia, presupuesto, etc.) como JSON string. Permite análisis futuros por componente sin re-procesar leads.

**`whatsapp_number` como ID lógico, no autonumber**
Usar `+18095551234` como identificador único en lugar del `lead_id` autonumber de Airtable. Razón: el teléfono es lo que conecta WhatsApp con Airtable, no un ID interno.

**Historial completo en tabla separada**
La tabla Conversaciones está separada de Leads porque el JSON del historial puede crecer mucho. Mantenerlos juntos haría las consultas de Leads más lentas.

**Single Select para `classification` con emojis**
Los emojis 🔴🟡🔵 hacen el dashboard mucho más legible visualmente. Es lo primero que Alexander ve al abrir Airtable.

## Reglas al implementar

**Rate limiting de Airtable:** Free tier permite 5 requests/segundo por base. En n8n añadir un nodo "Wait" de 250ms entre operaciones consecutivas.

**Normalizar teléfonos antes de buscar:** Siempre comparar contra el formato `+18095551234`. Si llega `8095551234` o `+1 809 555 1234`, normalizar primero.

**Timezone:** Configurar todos los campos de fecha como `America/Santo_Domingo`. Si los timestamps quedan en UTC, los reportes del cliente se ven raros.

**No commitear el AIRTABLE_API_KEY:** Va en `.env` y Modal secrets, nunca en código.

## Patrones que NUNCA usar

```python
# NUNCA - hardcodear el base_id
BASE_ID = "appXXXXXXXX"

# NUNCA - construir URL sin escape
url = f"https://api.airtable.com/v0/{base}/{table}?filterByFormula={user_input}"

# NUNCA - guardar el API key como string en config
config = {"airtable_key": "pat..."}

# SIEMPRE
import os
BASE_ID = os.getenv("AIRTABLE_BASE_ID")

# SIEMPRE - escape el filter
from urllib.parse import quote
filter_formula = f"{{whatsapp_number}}='{phone}'"
url = f"https://api.airtable.com/v0/{base}/Leads?filterByFormula={quote(filter_formula)}"
```

## Criterio de "skill completo"

1. Las 3 tablas existen con todos los campos correctos
2. test_agency está insertada y se puede leer
3. Las 3 vistas del dashboard configuradas
4. `core/integrations/airtable_client.py` con las 3 funciones públicas
5. `test_airtable.py` pasa todos los checks
6. `AIRTABLE_BASE_ID` añadido al `.env` y a Modal secrets

Si algo falla, NO pasar al siguiente skill — el sistema sin persistencia no es funcional.

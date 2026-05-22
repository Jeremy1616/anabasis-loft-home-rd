# Schema de Tablas — Airtable

Las 3 tablas con todos los campos exactos. Este es el contrato — si el código espera un campo y la tabla no lo tiene, todo falla.

---

## Tabla 1: Leads

Esta es la tabla principal. Es lo que Alexander Lantigua ve cuando abre Airtable.

| Campo | Tipo Airtable | Opciones | Usado por |
|---|---|---|---|
| `whatsapp_number` | singleLineText | — | Sistema (ID lógico) |
| `name` | singleLineText | — | Asesor (manual) |
| `language` | singleSelect | `es`, `en` | Agente 1 |
| `agency_id` | singleLineText | — | Sistema (multi-tenant) |
| `property_type` | singleSelect | apartamento, villa, local comercial, terreno | Agente 1 |
| `zone` | singleLineText | — | Agente 1 |
| `budget_usd` | number (precision 0) | — | Agente 1 |
| `purchase_timeframe` | singleSelect | Inmediato, 1-3 meses, 3-6 meses, +6 meses | Agente 1 |
| `score` | number (precision 0) | 0-100 | Agente 2 |
| `score_breakdown_json` | multilineText | JSON | Agente 2 (futuro análisis) |
| `classification` | singleSelect | 🔴 Caliente, 🟡 Tibio, 🔵 Frío | Agente 2 |
| `objections` | multilineText | JSON | Agente 2 |
| `buying_signals` | multilineText | JSON | Agente 2 |
| `last_message` | multilineText | — | Sistema |
| `last_interaction` | dateTime | timezone America/Santo_Domingo | Sistema |
| `first_contact` | dateTime | timezone America/Santo_Domingo | Sistema |
| `conversation_count` | number (precision 0) | — | Sistema |
| `status` | singleSelect | Nuevo, En seguimiento, Citado, Cerrado, Perdido | Asesor |
| `outcome` | singleSelect | pendiente, compró, no_compró, en_proceso, sin_contacto | Asesor (para aprendizaje) |
| `asesor_notified` | checkbox | — | Sistema |
| `asesor_summary` | multilineText | — | Agente 3 |
| `asesor_asignado` | singleLineText | — | V2 (asignación) |
| `notes` | multilineText | — | Asesor |

### Opciones de `classification` con colores

```python
{
    "choices": [
        {"name": "🔴 Caliente", "color": "redBright"},
        {"name": "🟡 Tibio", "color": "yellowBright"},
        {"name": "🔵 Frío", "color": "blueBright"}
    ]
}
```

### Opciones de `status`

```python
{
    "choices": [
        {"name": "Nuevo", "color": "blueLight2"},
        {"name": "En seguimiento", "color": "yellowLight2"},
        {"name": "Citado", "color": "orangeLight2"},
        {"name": "Cerrado", "color": "greenBright"},
        {"name": "Perdido", "color": "grayLight2"}
    ]
}
```

### Opciones de `outcome` (para sistema de aprendizaje futuro)

```python
{
    "choices": [
        {"name": "pendiente", "color": "grayLight2"},
        {"name": "compró", "color": "greenBright"},
        {"name": "no_compró", "color": "redLight2"},
        {"name": "en_proceso", "color": "yellowLight2"},
        {"name": "sin_contacto", "color": "blueLight2"}
    ]
}
```

---

## Tabla 2: Conversaciones

Historial completo de cada lead. Separada de Leads para que las consultas a Leads sean rápidas.

| Campo | Tipo Airtable | Notas |
|---|---|---|
| `whatsapp_number` | singleLineText | Para JOIN con Leads |
| `history` | multilineText | JSON string con array de mensajes |
| `token_count` | number (precision 0) | Acumulado de tokens usados |
| `cost_usd` | number (precision 6) | Costo estimado en USD |
| `last_updated` | dateTime | timezone America/Santo_Domingo |
| `turns` | number (precision 0) | Número de pares user/assistant |
| `model_versions` | multilineText | Qué modelos se usaron (para auditoría) |

### Estructura del campo `history`

JSON string con este formato:

```json
[
  {
    "role": "user",
    "content": "Hola, busco un apartamento",
    "timestamp": "2026-05-20T10:30:00Z"
  },
  {
    "role": "assistant",
    "content": "¡Bienvenido a Loft Home RD! ...",
    "timestamp": "2026-05-20T10:30:05Z"
  }
]
```

---

## Tabla 3: Agencias

Configuración de cada agencia cliente. En el MVP tendrá 1-2 registros.

| Campo | Tipo Airtable | Notas |
|---|---|---|
| `agency_id` | singleLineText | Ej: `loft_home_rd`, `test_agency` |
| `agency_name` | singleLineText | Nombre visible |
| `asesor_whatsapp` | singleLineText | Formato +18095551234 |
| `active` | checkbox | Si está operando |
| `config_json` | multilineText | JSON completo con toda la config |

### Por qué guardar config en Airtable Y en archivos JSON

Los archivos `.json` en `config/agencies/` son la **fuente de verdad** que usa el sistema. La tabla Agencias es un **mirror para visibilidad** — Alexander puede ver y entender qué agencias hay configuradas, pero NO debe editarlas desde Airtable. Los cambios reales se hacen en los archivos JSON y se re-deploya.

Esta separación previene que el cliente rompa accidentalmente la config al editar en Airtable.

---

## Vistas precargadas en cada tabla

### Tabla Leads — vistas obligatorias

1. **All Leads** (default Grid view)
   - Ordenado por `last_interaction` DESC
   - Todos los campos visibles

2. **Pipeline** (Kanban view)
   - Agrupado por `classification`
   - Tarjetas muestran: `name` o `whatsapp_number`, `score`, `zone`, `budget_usd`

3. **Calientes Hoy** (Grid view filtrada)
   - Filtro: `{classification} = '🔴 Caliente'` AND `IS_SAME({last_interaction}, TODAY(), 'day')`
   - Ordenado por `score` DESC

4. **Mis Leads** (Grid view filtrada — para V2)
   - Filtro: `{asesor_asignado} = USERNAME()`
   - Por ahora vacía, lista para cuando se asignen leads a asesores

### Tabla Conversaciones — vistas

1. **All Conversations** — ordenado por `last_updated` DESC

### Tabla Agencias — vistas

1. **Active Agencies** — filtro `{active} = TRUE()`

---

## Tamaño esperado

Con 15 leads diarios y 1,000 records de límite del free tier:

- **Tabla Leads:** ~450 records/mes → free tier dura ~2 meses
- **Tabla Conversaciones:** ~450 records/mes (1 por lead) → 2 meses

**Cuando llegue a 800 leads:** mover leads cerrados (`status=Cerrado` o `Perdido`) a una base de archivo, o pagar el plan Pro de Airtable ($24/mes).

Sistema de auto-archivado en V2 — script semanal que mueve leads con `outcome != pendiente` y `last_interaction > 90 días` a base de archivo.

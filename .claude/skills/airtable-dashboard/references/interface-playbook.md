# Playbook — Construir base (MCP) + Vistas e Interfaces (manual)

Dos partes: (A) lo que construyo yo por MCP, (B) los pasos manuales que guío al usuario.

---

## A. Construcción por MCP

### A1. Workspace y base
```
list_workspaces() → workspaceId  (ej. wspcb4u4nNrfrnfdE)
```
`create_base` con las 3 tablas. El PRIMER campo de cada tabla es el primario (texto).
Tipos por campo (resumen; nombres EXACTOS según setup-airtable/references/tables-schema.md):

**Leads** (primario: `whatsapp_number` singleLineText). Campos:
- `name` singleLineText
- `language` singleSelect [es, en]
- `agency_id` singleLineText
- `property_type` singleSelect [apartamento, villa, local comercial, terreno]
- `zone` singleLineText
- `budget_usd` **currency** {symbol:"$", precision:0}   ← mejora vs number
- `purchase_timeframe` singleSelect [Inmediato, 1-3 meses, 3-6 meses, +6 meses]
- `score` number {precision:0}
- `score_breakdown_json` multilineText
- `classification` singleSelect [🔴 Caliente (redBright), 🟡 Tibio (yellowBright), 🔵 Frío (blueBright)]
- `objections` multilineText · `buying_signals` multilineText · `last_message` multilineText
- `last_interaction` dateTime {tz: America/Santo_Domingo, 12hour, iso}
- `first_contact` dateTime {tz: America/Santo_Domingo, 12hour, iso}
- `conversation_count` number {precision:0}
- `status` singleSelect [Nuevo, En seguimiento, Citado, Cerrado, Perdido]
- `outcome` singleSelect [pendiente, compró, no_compró, en_proceso, sin_contacto]
- `asesor_notified` checkbox {icon:check, color:greenBright}
- `asesor_summary` multilineText · `asesor_asignado` singleLineText · `notes` multilineText

**Conversaciones** (primario: `whatsapp_number`): `history` multilineText, `token_count` number(0),
`cost_usd` number(6), `last_updated` dateTime(SD), `turns` number(0), `model_versions` multilineText.

**Agencias** (primario: `agency_id`): `agency_name` singleLineText, `asesor_whatsapp` singleLineText,
`active` checkbox, `config_json` multilineText.

### A2. Campos fórmula (DESPUÉS de crear la base; uno por uno con `create_field`)
NO se pueden meter en `create_base`. Necesitan `baseId` + `tableId` (de `list_tables_for_base`).
En Leads:
- `dias_sin_contacto` → `DATETIME_DIFF(NOW(), {last_interaction}, 'days')`
- `caliente_hoy` → `IF(AND({classification}='🔴 Caliente', IS_SAME({last_interaction}, TODAY(), 'day')), '🔥', '')`
- `sin_tomar` → `IF({asesor_asignado}=BLANK(), '✋', '')`

### A3. Sembrar test_agency
`create_records_for_table(Agencias)` con `agency_id`, `agency_name`, `asesor_whatsapp`, `active:true`,
`config_json` = JSON de la config (igual al de scripts/airtable_init.py).

### A4. Guardar el base_id
El `app...` que devuelve `create_base` → `.env` `AIRTABLE_BASE_ID=app...`

### Notas de MCP
- Para escribir registros: los singleSelect van como string del nombre exacto (incluido el emoji).
- Para filtrar/leer por singleSelect: `get_table_schema` primero (choice IDs).
- Rate limit 5 req/seg: crear las fórmulas de a una está bien, no hace falta paralelizar.

---

## B. Vistas (MANUAL en la UI de Airtable)

En cada tabla, botón de vistas (izquierda) → "+ Create" → tipo.

### Tabla Leads
1. **All Leads** (Grid, ya existe como default): Sort → `last_interaction` Descending.
2. **Pipeline** (Kanban): Create → Kanban → "Stack by" = `classification`. Tarjetas: mostrar `name`/`whatsapp_number`, `score`, `zone`, `budget_usd`. (Colores de las tarjetas siguen el select 🔴🟡🔵.)
3. **Calientes Hoy** (Grid): Filter → `classification` is `🔴 Caliente` AND `last_interaction` is within → Today. Sort → `score` Descending.
4. **Sin Tomar** (Grid): Filter → `asesor_asignado` is empty. Sort → `score` Descending.
5. **Mis Leads** (Grid, para V2): Filter → `asesor_asignado` = (texto del asesor; con interfaces se usa "current user").

### Tabla Conversaciones
1. **All** (Grid): Sort → `last_updated` Descending.

### Tabla Agencias
1. **Active** (Grid): Filter → `active` is checked.

---

## C. Interfaces / Dashboards (MANUAL — Interface Designer)

Arriba a la izquierda: **Interfaces** → **+ New interface** (o "+ Add page" dentro de una interface).

### Interface 1 — "Panel Ejecutivo" (para Alexander, escritorio)
1. New interface → elegir layout **Dashboard** (o "Blank" y agregar elementos).
2. Fuente de datos: tabla **Leads**.
3. Agregar elementos (botón "+ Add element"):
   - **Number** × 4 (fila superior):
     - "Leads totales" → Number, summary = Count de registros.
     - "Leads hoy" → Number con filtro `last_interaction = today`.
     - "% Caliente" → Number / Chart con % de `classification = 🔴 Caliente`.
     - "Calientes sin contactar" → Number con filtro `classification=🔴 Caliente` AND `asesor_notified` unchecked (o `asesor_asignado` vacío).
   - **Chart** (line): "Leads por día" → eje X `last_interaction` (por día), 30 días.
   - **Chart** (donut/pie): "Por clasificación" → agrupar por `classification`.
   - **Chart** (bar): "Por zona" → agrupar por `zone`.
   - **Grid/Table**: "Top calientes" → filtro `classification=🔴 Caliente`, orden `score` ↓.
4. **Ocultar** del panel: `score_breakdown_json`, `objections`, `buying_signals`, `history`, `config_json`.
5. Permisos: compartir esta interface con Alexander como **viewer/commenter** (no editor de la base).

### Interface 2 — "Bandeja del Asesor" (operativa, móvil+escritorio)
1. New page → layout **List** (o "Record review").
2. Fuente: tabla **Leads**.
3. Página/lista **"Sin tomar"**: filtro `asesor_asignado` is empty, orden `score` ↓. Mostrar: `classification`, `zone`, `budget_usd`, `purchase_timeframe`, `score`, `caliente_hoy`.
4. Página/lista **"Mis leads"**: filtro `asesor_asignado` = **current user** (Interface Designer permite "filtered by current user" si `asesor_asignado` fuera un colaborador; como es texto en el MVP, usar filtro manual o migrar a `singleCollaborator` en V2).
5. **Detalle del lead** (al abrir un registro): mostrar `asesor_summary`, `last_message`, `score`, `zone`, `budget_usd`, `purchase_timeframe`, `dias_sin_contacto`. Editar: `status`, `notes`.
6. **Acción "Tomar este lead"**: botón que setea `asesor_asignado` = usuario actual y `status` = "En seguimiento". (Button element → "Update record".)
7. Móvil: dejar pocas columnas en la lista; el detalle hace el resto.

### Notas de interfaces
- Las interfaces NO se crean por API: este es el único camino. Documentar el resultado con capturas o pasos.
- Límite 50 interfaces y 50 páginas por interface (sobra).
- Para "current user" real en filtros, conviene que `asesor_asignado` sea `singleCollaborator` (colaborador de Airtable). En el MVP es texto; migrar en V2 cuando los 30 asesores tengan cuenta.
- Compartir: el cliente entra por el **link de la interface**, no a la base cruda (así no rompe el schema).

---

## Checklist de verificación
- [ ] `list_tables_for_base` muestra Leads/Conversaciones/Agencias con todos los campos + las 3 fórmulas.
- [ ] `AIRTABLE_BASE_ID` en `.env`; `airtable_client.upsert_lead` crea un lead de prueba.
- [ ] El lead de prueba aparece en "Pipeline" y (si caliente+hoy) en "Calientes Hoy".
- [ ] Panel Ejecutivo muestra KPIs y gráficos, sin campos internos.
- [ ] Bandeja del Asesor: "Tomar este lead" asigna y cambia estado; usable en móvil.

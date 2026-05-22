---
name: airtable-dashboard
description: Construye y diseña en Airtable —vía el MCP oficial de Airtable— la base, los campos, las vistas y los DASHBOARDS/INTERFACES del sistema Anabasis, optimizados para que el cliente (Loft Home RD) y sus asesores trabajen los leads. A diferencia de setup-airtable (que define el schema/contrato de datos y el cliente Python que usa el sistema), este skill se enfoca en CONSTRUIR la base real y DISEÑAR la mejor experiencia visual paneles ejecutivos, bandejas de asesores, vistas Kanban, KPIs y campos calculados. Usar SIEMPRE que el usuario quiera crear o mejorar el dashboard, el diseño, las interfaces, las vistas o los paneles de Airtable; cuando mencione dashboard, interface, panel, vista Kanban, diseño de Airtable, que se vea bien, lo que ve el cliente o Alexander, bandeja del asesor; o cuando haya que construir la base vía el MCP de Airtable. También para replicar el diseño a una nueva agencia.
---

# Airtable Dashboard & Design — Anabasis

Construir la base real en Airtable y diseñar la mejor experiencia para el cliente, usando el **MCP de Airtable** (herramientas `mcp__airtable__*`). El schema canónico (nombres exactos de campos que el sistema espera) vive en el skill `setup-airtable` → `references/tables-schema.md`. Este skill NO redefine el schema: lo construye y lo viste.

## El caso de uso manda el diseño

Anabasis califica leads inmobiliarios (🔴 Caliente / 🟡 Tibio / 🔵 Frío) y los persiste en Airtable. Dos públicos, dos objetivos distintos:

- **Alexander Lantigua (co-CEO, decisor)** — vista aérea: ¿cuántos leads entran, cuántos calientes, cuántos sin contactar, cómo va la conversión y el volumen? Decide y supervisa. **Escritorio.**
- **Los ~30 asesores** — operación: "¿cuáles son MIS leads / los leads sin tomar que debo contactar YA?". Toman el lead, lo trabajan, actualizan estado. **Móvil + escritorio.**

Decisiones de diseño confirmadas con el usuario (2026-05-22):
- Hacer **dos interfaces** (Ejecutiva + Bandeja del Asesor).
- Asignación de leads **aún no definida** → diseño flexible: campo `asesor_asignado` + vista "Sin tomar" (pool). Sirve para pool, por zona o round-robin sin rehacer nada.
- Móvil **mixto**: ejecutiva pensada para escritorio; operativa simple para que ande bien en celular.

Regla de oro del diseño: **la regla de los 3 segundos.** El ejecutivo entiende la salud del pipeline en 3 segundos; el asesor ve su próxima acción en 3 segundos. Todo lo que no sirva a eso, se oculta.

## Modelo mental crítico: dos capas

| Capa | Qué incluye | ¿Cómo se construye? |
|---|---|---|
| **Datos** | base, tablas, campos (texto, select, número, currency, fecha, checkbox, rating, **fórmula**, linked records), registros | **Automático por MCP** (`create_base`, `create_table`, `create_field`, `create_records_for_table`) |
| **Visual** | **vistas** (Grid/Kanban con filtros y orden) e **interfaces** (Interface Designer = dashboards) | **MANUAL en la UI de Airtable** — el MCP/API NO las crea. Este skill da el paso a paso clic por clic. |

⚠️ Lo que el MCP **sí** puede (sorpresa útil): crear **campos fórmula** (`create_field` con `type:"formula"`), **currency**, **rating** y **linked records**. Aprovechalo para los campos calculados del dashboard.
⚠️ Lo que el MCP **no** puede: crear vistas, crear interfaces, ni crear fórmulas dentro de `create_base`/`create_table` (las fórmulas van DESPUÉS, una por una, con `create_field`).

Detalle de herramientas, orden de construcción y el paso a paso visual: [references/interface-playbook.md](references/interface-playbook.md).

## Orden de construcción

1. **Verificar acceso**: `mcp__airtable__list_workspaces` → guardar el `workspaceId`. (`ping` para confirmar que el server responde.)
2. **Crear la base** con las 3 tablas y sus campos NO-fórmula: `create_base(workspaceId, name="Anabasis - Sistema de Leads", tables=[Leads, Conversaciones, Agencias])`. El **primer campo** de cada tabla es el primario (usar `whatsapp_number`/`agency_id`, tipo texto).
   - Mejora vs schema base: `budget_usd` como **currency** (`symbol:"$"`, `precision:0`) en vez de number.
3. **Agregar campos fórmula** (uno por uno con `create_field`, requieren la base ya creada):
   - `dias_sin_contacto` = `DATETIME_DIFF(NOW(), {last_interaction}, 'days')`
   - `caliente_hoy` = `IF(AND({classification}='🔴 Caliente', IS_SAME({last_interaction}, TODAY(), 'day')), '🔥', '')`
   - `sin_tomar` = `IF({asesor_asignado}=BLANK(), '✋', '')`
4. **Sembrar `test_agency`** en Agencias: `create_records_for_table(...)` con el `config_json` (mismo que usa el sistema).
5. **Guardar el `AIRTABLE_BASE_ID`** (el `app...` que devuelve `create_base`) en `.env`.
6. **Crear las VISTAS** (manual) — ver playbook.
7. **Crear las INTERFACES** (manual) — ver playbook.
8. **Validar**: insertar un lead de prueba (vía `core/integrations/airtable_client.py` o `create_records_for_table`) y verlo aparecer en las vistas/interfaces.

## El diseño objetivo

### Vistas por tabla (manual)
- **Leads**: `All Leads` (Grid, orden last_interaction ↓) · `Pipeline` (Kanban por `classification`) · `Calientes Hoy` (filtro caliente + hoy, orden score ↓) · `Sin Tomar` (filtro `asesor_asignado` vacío) · `Mis Leads` (filtro `asesor_asignado = current user`).
- **Conversaciones**: `All` (orden last_updated ↓).
- **Agencias**: `Active` (filtro `active = checked`).

### Interface 1 — Panel Ejecutivo (Alexander, escritorio)
Layout Dashboard. Elementos:
- **Números (KPIs)** arriba: Total leads · Leads hoy · % Caliente · Calientes sin contactar.
- **Gráficos**: leads por día (línea, 30d) · por `classification` (dona, con los colores 🔴🟡🔵) · por `zone` (barras) · por banda de `score`.
- **Tabla**: Top calientes (filtro caliente, orden score ↓) — solo lectura para el decisor.
- Ocultar campos internos (`score_breakdown_json`, `objections`/`buying_signals` crudos, `history`).

### Interface 2 — Bandeja del Asesor (operativa, móvil+escritorio)
Layout List + Record detail. Elementos:
- Lista **"Sin tomar"** (pool) y **"Mis leads"** (filtro por usuario).
- Detalle del lead: `zone`, `budget_usd`, `purchase_timeframe`, `score`, `classification`, `asesor_summary`, `last_message`, `dias_sin_contacto`.
- Botón/acción **"Tomar este lead"** (setea `asesor_asignado` = usuario actual) + editar `status` + `notes`.
- Mínimos campos, targets grandes → que funcione bien en celular.

## Principios de diseño (qué hace un dashboard EXCELENTE acá)
- **Color semántico consistente**: 🔴 caliente / 🟡 tibio / 🔵 frío en TODA la app (selects, kanban, gráficos).
- **No mostrarle JSON al cliente**: los campos `*_json` y `history` son para el sistema, se ocultan en las interfaces.
- **Acción, no solo datos**: la bandeja del asesor existe para TOMAR y CONTACTAR, no para mirar. Botones visibles.
- **Lo urgente primero**: "Calientes Hoy" y "Sin tomar" son las vistas que más se abren; que estén arriba.
- **Móvil = menos**: en la interfaz operativa, menos columnas, todo en layout List/Record.
- **Honestidad del estado**: `dias_sin_contacto` y `caliente_hoy` (🔥) hacen visible lo que se está enfriando.

## Replicar a una nueva agencia (Loft Home RD)
El diseño es por-base y reutilizable. Para una agencia nueva:
1. Misma estructura de tablas/campos/fórmulas (este skill).
2. Cambia el catálogo (zonas/tipos) en su `config/agencies/<id>.json` — Airtable no restringe zonas (las escribe Agent1).
3. Sembrar su registro en Agencias.
4. Recrear las vistas/interfaces (manual) o **duplicar la base** desde la UI y solo cambiar datos.
En el MVP: una sola base con `agency_id` por registro (multi-tenant simple). Si crece, una base por agencia.

## Gotchas
- **Free tier: 1.000 records/base** (~2 meses a 15 leads/día). Plan para archivar leads cerrados o pagar Pro.
- **Rate limit: 5 req/seg por base.** El MCP/cliente ya espacian; en n8n poner Wait de 250ms.
- **Vistas e interfaces NO por API** — siempre manual. No prometer automatizarlas.
- **Móvil de Airtable es limitado** — no meter gráficos pesados en la interfaz operativa.
- **Timezone**: campos dateTime en `America/Santo_Domingo` (si no, los reportes salen en UTC).
- **IDs internos**: operar siempre con `app.../tbl.../fld...`, nunca con nombres visibles. Obtenerlos con `list_tables_for_base`.
- **Filtrar por singleSelect**: antes de filtrar por `classification`/`property_type` vía MCP, llamar `get_table_schema` para los choice IDs.

## Criterio de "skill bien usado"
1. La base "Anabasis - Sistema de Leads" existe con las 3 tablas, campos correctos y las 3 fórmulas.
2. `AIRTABLE_BASE_ID` en `.env` y el sistema (`airtable_client.py`) puede leer/escribir.
3. Las 5 vistas de Leads + las de Conversaciones/Agencias están creadas.
4. Las 2 interfaces (Ejecutiva + Bandeja del Asesor) funcionan y NO muestran campos internos.
5. Un lead de prueba aparece correctamente en "Calientes Hoy"/"Pipeline" y en la bandeja.
6. Verificado en móvil que la bandeja del asesor es usable.

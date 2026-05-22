# Tarea — Airtable: cliente/init + MCP conectado + skill de diseño de dashboard

**Fecha:** 2026-05-22
**Estado:** ✅ Código y MCP listos · ✅ skill `airtable-dashboard` creado · ⏳ base real y dashboards: pendiente de construir
**Skills:** `setup-airtable` (datos) + `airtable-dashboard` (diseño/build, NUEVO)

## Lo que se hizo

### Código de persistencia (skill setup-airtable)
- `core/integrations/__init__.py` + `core/integrations/airtable_client.py` — cliente Python del sistema:
  `get_conversation_history`, `upsert_lead` (mapea classification interna → single-select 🔴🟡🔵),
  `save_conversation`, `get_agency_from_airtable`. Rate limiting + retry. Compila OK.
- `scripts/airtable_init.py` — crea base+3 tablas vía API (respaldo; con el MCP no es imprescindible).
- `.env`: agregada `AIRTABLE_WORKSPACE_ID` (las 3 claves Airtable siguen vacías salvo lo que llene el MCP).

### MCP de Airtable conectado
- Servidor remoto HTTP `airtable` (`https://mcp.airtable.com/mcp`) agregado a `.mcp.json` (junto a langsmith).
  Auth por OAuth en navegador (no PAT en config). El usuario autorizó.
- Verificado: `ping`→pong, acceso **owner** a workspace `wspcb4u4nNrfrnfdE` ("My First Workspace").
  Solo existe una base ajena "Productos"; campo limpio para crear la nuestra.

### Skill nuevo: `airtable-dashboard`
`.claude/skills/airtable-dashboard/SKILL.md` + `references/interface-playbook.md`.
Enfocado en CONSTRUIR la base vía MCP y DISEÑAR la mejor experiencia (vs setup-airtable = schema/cliente).

Hallazgos clave investigados:
- **Dos capas**: (1) datos = automático por MCP; (2) visual (vistas + interfaces) = MANUAL en la UI.
- El MCP **SÍ** crea: bases, tablas, campos texto/select/number/**currency**/fecha/checkbox/**rating**/
  **fórmula**/**linked records**, y registros. Las **fórmulas** van DESPUÉS con `create_field` (no caben en `create_base`).
- El MCP **NO** crea: vistas, interfaces (Interface Designer). Límites: 50 interfaces/base, 1.000 records free tier, 5 req/s.

Diseño definido (decisiones del usuario):
- **Dos interfaces**: Panel Ejecutivo (Alexander, escritorio, KPIs+gráficos) y Bandeja del Asesor (operativa, móvil+escritorio, "tomar lead").
- Asignación **flexible** (campo `asesor_asignado` + vista "Sin tomar"/pool) — el cliente no definió el modelo.
- Móvil **mixto**. Regla de los 3 segundos. No mostrar campos `*_json`/`history` al cliente.
- Campos fórmula a agregar: `dias_sin_contacto`, `caliente_hoy` (🔥), `sin_tomar` (✋).

## Base construida (2026-05-22) — IDs reales

- **Base** "Anabasis - Sistema de Leads": `appViidKN17Qdvg2o` (workspace `wspcb4u4nNrfrnfdE`).
  URL: https://airtable.com/appViidKN17Qdvg2o · ya en `.env` (`AIRTABLE_BASE_ID`, `AIRTABLE_WORKSPACE_ID`).
- **Tablas**: Leads `tblbYflQnDt5sCChV` · Conversaciones `tblzTyWKORQFHHasb` · Agencias `tblNChHNqssnZTkIK`.
- **Campos fórmula** creados en Leads: `dias_sin_contacto` (fldEnvQTvk7wE2XEq), `caliente_hoy` 🔥 (fld3i2nAPAAxikcwI), `sin_tomar` ✋ (fldSEwmRcApeMUrUI). Todos válidos.
- `budget_usd` quedó como **currency** ($, precision 0).
- **test_agency** sembrada en Agencias (rec `recSVkN4qRAN6kJY1`).
- **Lead de prueba** creado y validado (rec `recLk0Bry2NvVOyLU`, +18095559999, caliente 88). Borrable.
- Validación MCP: `dias_sin_contacto=0`, `sin_tomar=✋`, `budget_usd=180000`, classification 🔴.

## Pendiente / próximo paso
1. **Vistas** (manual): Leads → Pipeline (Kanban por classification), Calientes Hoy, Sin Tomar, Mis Leads; Conversaciones → All; Agencias → Active. (Playbook sección B.)
2. **Interfaces** (manual): Panel Ejecutivo (Alexander) + Bandeja del Asesor. (Playbook sección C.)
3. **PAT para el sistema Python**: el MCP usa OAuth (solo para que Claude maneje Airtable). Para que
   `airtable_client.py`/n8n lean-escriban, falta crear un Personal Access Token y ponerlo en
   `AIRTABLE_API_KEY` (o usar la conexión Airtable nativa de n8n). No urgente para el MVP local.
4. Migrar `asesor_asignado` a `singleCollaborator` en V2 (para filtros "current user" reales).

## Cómo verificar
```
mcp__airtable__ping  → pong
mcp__airtable__list_bases  → debe aparecer "Anabasis - Sistema de Leads" tras construirla
```

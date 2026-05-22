# MEMORY.md — Índice del Proyecto Anabasis

> Este archivo es solo un **índice**: dice qué mirar en cada caso.
> El detalle de lo que ya se hizo vive en archivos separados (uno por tarea).
> Al iniciar sesión: leer este índice y, si hace falta, abrir solo el archivo de la tarea relevante.

---

## Estado actual

**Fase:** 1 — Construcción del sistema en local
**Última tarea completada:** LangGraph Studio instalado y corriendo en local (`langgraph dev`, sin Docker). Decisiones de arquitectura tomadas: dashboard de Alexander = Airtable Interfaces; asignación a agentes = AlterEstate Round Robin vía Zapier (no API directa).
**Próxima acción:** construir las VISTAS e INTERFACES de Airtable (pasos manuales en la UI — ver skill `airtable-dashboard`). Después: integración AlterEstate cuando el cliente entregue credenciales Zapier/AlterEstate.
**LangGraph Studio:** `langgraph.json` + `pyproject.toml` en raíz. Levantar con `.venv\Scripts\langgraph.exe dev --no-browser`. URL: `https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2024`
**Airtable:** base `appViidKN17Qdvg2o` (3 tablas + fórmulas). Dashboard para Alexander = Interfaces de Airtable (metricas de negocio). Falta capa visual (manual) y PAT en `AIRTABLE_API_KEY`.
**MCP activos:** langsmith y airtable (workspace wspcb4u4nNrfrnfdE). Config en `.mcp.json`.

> Nunca deployar (git push / modal deploy) sin que el usuario lo pida explícitamente.

---

## Dónde mirar según el caso

| Si necesitás entender / trabajar en... | Abrí |
|---|---|
| Capa de seguridad (validación, HMAC, path traversal) | [sessions/2026-05-21-seguridad.md](sessions/2026-05-21-seguridad.md) |
| Motor LangGraph: GraphState, 3 agentes, grafo, runner, prompts | [sessions/2026-05-21-motor-langgraph.md](sessions/2026-05-21-motor-langgraph.md) |
| Observabilidad LangSmith + scripts de análisis | [sessions/2026-05-22-langsmith-analisis.md](sessions/2026-05-22-langsmith-analisis.md) |
| Fix de re-prompt / flujo condicional del grafo / `data_complete` | [sessions/2026-05-22-fix-reprompt-condicional.md](sessions/2026-05-22-fix-reprompt-condicional.md) |
| Extracción por LLM en Agent1 / evals de Agent2 / concurrencia | [sessions/2026-05-22-agent1-llm-extraction-evals.md](sessions/2026-05-22-agent1-llm-extraction-evals.md) |
| Airtable: cliente Python, MCP conectado, diseño de dashboards/interfaces | [sessions/2026-05-22-airtable-setup-y-skill.md](sessions/2026-05-22-airtable-setup-y-skill.md) |
| LangGraph Studio local (instalacion, langgraph.json, fix .env encoding) | [sessions/2026-05-22-studio-dashboard-alterestate.md](sessions/2026-05-22-studio-dashboard-alterestate.md) |
| Dashboard Alexander: decision Airtable Interfaces (no custom) + AlterEstate Round Robin via Zapier | [sessions/2026-05-22-studio-dashboard-alterestate.md](sessions/2026-05-22-studio-dashboard-alterestate.md) |
| Datos del cliente Loft Home RD y costos | [references/cliente-loft-home-rd.md](references/cliente-loft-home-rd.md) |
| Decisiones de arquitectura y modelos IA | [references/decisiones-arquitectura.md](references/decisiones-arquitectura.md) |
| Qué skill cargar para cada tarea | tabla en [CLAUDE.md](CLAUDE.md) |

---

## Skills del proyecto

Construidas: `setup-security`, `build-agent`, `setup-airtable` (schema/cliente), `airtable-dashboard` (build+diseño vía MCP), `deploy-modal`, `integrate-alterestate`, `setup-langsmith` (config inicial), `langsmith-ops` (uso/operación vía MCP).
Pendientes: `test-system` (al final), `setup-whatsapp` (cuando llegue el número).
Externas: `langchain-fundamentals`, `langgraph-fundamentals`.

---

## Roadmap — qué falta (en orden)

**Listo:** estructura base · seguridad · motor LangGraph · endpoint conectado · `.venv` + `.env` · LangSmith en local · fix de re-prompt.

**Siguiente (no bloqueante):**
1. Construir vistas e Interfaces de Airtable (manual en la UI) — dashboard de Alexander con metricas de negocio.
2. Calibrar scoring de Agent2 con gpt-4o real (no mini) antes de produccion.
3. `integrate-alterestate` — cuando el cliente entregue credenciales Zapier + AlterEstate. Flujo: Zapier webhook -> "New Deal" -> Round Robin.
4. Cuando el usuario lo pida: git push + modal deploy.
5. `setup-whatsapp` — cuando el cliente tenga numero dedicado.

Pendientes del cliente: ver [references/cliente-loft-home-rd.md](references/cliente-loft-home-rd.md).

---

## Cómo se mantiene este índice

- Cada tarea grande genera/actualiza un archivo en `sessions/` (detalle de lo hecho) o `references/` (info estable).
- Este MEMORY.md solo se actualiza para: cambiar el "Estado actual", añadir una fila al índice, o ajustar el roadmap.
- Mantenerlo corto. El detalle NO va acá.

## Última actualización automática
Fecha/hora: 2026-05-22 14:20
Último archivo completado: `langgraph.json` + `pyproject.toml` + fix `.env` encoding + session `2026-05-22-studio-dashboard-alterestate.md` + `references/decisiones-arquitectura.md` actualizado
Próximo paso: construir vistas e Interfaces de Airtable (manual en UI) para dashboard de Alexander

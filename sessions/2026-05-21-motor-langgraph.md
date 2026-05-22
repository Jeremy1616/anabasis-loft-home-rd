# Tarea — Motor LangGraph (skill `build-agent`)

**Fecha:** 2026-05-21
**Estado:** ✅ Completo (con fix posterior — ver [2026-05-22-fix-reprompt-condicional.md](2026-05-22-fix-reprompt-condicional.md))

## Lo que se hizo

- `core/state.py` — `GraphState` (TypedDict con todos los campos compartidos entre los 3 agentes).
- Utilidades:
  - `core/utils/history_formatter.py` — formatea historial para prompts (trunca a últimos turnos).
  - `core/utils/extractors.py` — `extract_lead_data` (regex, sin LLM) + `parse_json_output` (parser JSON tolerante a markdown).
  - `core/utils/prompt_loader.py` — carga prompts `.txt` y sustituye placeholders.
- Prompts: `prompts/agent1_es.txt`, `agent1_en.txt`, `agent2_es.txt`, `agent3_es.txt`.
- Agentes en `core/agents/`:
  - `agent1_reception.py` — Recepción. Detecta idioma, extrae datos, saluda/re-pregunta.
  - `agent2_qualification.py` — Calificación. Score 0-100 + clasificación caliente/tibio/frío en JSON. Fallback conservador.
  - `agent3_decision.py` — Decisión. Mensaje al lead + resumen al asesor. Acción **determinística por score**.
- `core/graph.py` — `APP_GRAPH` compilado (global, se reutiliza entre requests).
- `core/runner.py` — `run_graph()` arma el state inicial, ejecuta el grafo y formatea la salida para n8n.
- `api/modal_endpoint.py` — conectado a `run_graph` (ya no es placeholder).
- `requirements.txt` — pinneado a LangChain/LangGraph v1.x + Modal 1.x.
- `.venv` (Python 3.14) con dependencias instaladas; `.env` + `.gitignore`.

## Reglas de oro del motor

- Todos los nodos retornan `{**state, ...}` (sin el spread, LangGraph pierde campos → crash silencioso).
- Output JSON de Agente 2 y 3 SIEMPRE vía `parse_json_output()` con fallback. Nunca `json.loads()` directo.
- El idioma se detecta del **mensaje del lead**, no del config.
- Acción del Agente 3 forzada por score: ≥70 → notify_advisor, 40-69 → nurturing, <40 → save_history.
- Modelos: Agente 1 y 3 = gpt-4o-mini; Agente 2 = gpt-4o (override con `AGENT2_MODEL`, en dev = gpt-4o-mini).

## Validación

29/29 tests pasados en su momento. Test del skill: `.claude/skills/build-agent/scripts/test_build.py`.
**Nota:** los Escenarios 1 y 4 de `test_build.py` codifican el contrato VIEJO (esperaban score en el turno 1) y ya no aplican tras el fix de re-prompt.

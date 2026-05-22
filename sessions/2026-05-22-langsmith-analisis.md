# Tarea — Observabilidad LangSmith + análisis de prompts

**Fecha:** 2026-05-22
**Estado:** ✅ LangSmith configurado · Análisis que motivó el fix de re-prompt (ya resuelto)

## Lo que se hizo

- LangSmith configurado en local (`.env` + `.claude/settings.json`).
- Scripts de análisis: `scripts/analyze_langsmith.py`, `deep_analysis.py`, `analyze_with_mcp.py`, varios `debug_*.py`.
- `langsmith-mcp-server` instalado en `.venv` (v0.1.1), configurado en `.claude/settings.json`.
- Análisis profundo de 3 ejecuciones de tests.

## Hallazgo del análisis (diagnóstico que motivó el siguiente fix)

Score promedio ~20/100 en 3 ejecuciones. Se atribuyó originalmente a que Agent2 estaba "roto".
La causa real resultó ser **estructural** (grafo incondicional + lead_data no acumulado entre turnos),
no un problema de Agent2. Ver el fix en
[2026-05-22-fix-reprompt-condicional.md](2026-05-22-fix-reprompt-condicional.md).

## Entorno verificado

- Python 3.14.2 en `.venv`
- LangGraph 1.2.1 · OpenAI SDK 2.38.0 · Modal 1.4.3 · langsmith 0.8.5 · langsmith-mcp-server 0.1.1

## Cómo verificar LangSmith

```bash
./.venv/Scripts/python.exe scripts/test_langsmith.py
```

## Fix del MCP server (2026-05-22)

El comando del MCP en `.claude/settings.json` estaba roto:
`python -m langsmith_mcp_server` falla con *"No module named langsmith_mcp_server.__main__"*
(el paquete no tiene `__main__.py`). Por eso Claude Code no conectaba el servidor y sus
herramientas no cargaban.

**Corregido el comando** a el console script: `.venv/Scripts/langsmith-mcp-server.exe`, `args: []`.
Verificado por handshake JSON-RPC: el servidor arranca y expone **15 herramientas**
(list_prompts, get_prompt_by_name, push_prompt, get_thread_history, fetch_runs,
list_projects, get_billing_usage, list_experiments, list_datasets, list_examples,
read_dataset, read_example, create_dataset, update_examples, run_experiment).

**Causa raíz real (2º hallazgo):** la config estaba en el archivo equivocado. Claude Code
NO lee servidores MCP desde `.claude/settings.json` (ese archivo es para permisos/hooks/env).
Los servidores MCP de proyecto van en **`.mcp.json` en la raíz**. Tras reiniciar, solo cargaba
el MCP de Canva (conector gestionado de la cuenta, prefijo `claude_ai_`), nunca el de langsmith.

**Solución:** se creó `.mcp.json` en la raíz con el server `langsmith` y se vació `settings.json`.
Los servers de `.mcp.json` **piden aprobación/trust la primera vez** que se abre el proyecto:
hay que aprobarlo. Luego `/mcp` debe mostrar `langsmith` connected.

⚠️ Seguridad: `LANGSMITH_API_KEY` está en texto plano en `settings.json`. Considerar moverla
fuera del archivo versionado (y rotarla si el archivo se subió a algún repo).

---
name: langsmith-ops
description: Operar LangSmith vía sus herramientas MCP para mejorar el sistema Anabasis — leer trazas reales de los agentes, calibrar el scoring de Agent2 con datasets y experimentos, iterar prompts, y vigilar costos/uso. A diferencia de `setup-langsmith` (que solo CONFIGURA cuenta/API key/.env), este skill es para USAR LangSmith en el día a día con las tools MCP (fetch_runs, list/read_datasets, create_dataset, run_experiment, etc.). Usar SIEMPRE que el usuario quiera analizar runs reales, debuggear por qué un lead obtuvo cierto score, medir/calibrar la exactitud de la calificación antes de deployar, armar un dataset dorado de leads, correr evals/experimentos, comparar variantes de prompts contra inputs reales, o revisar conteo de trazas/tokens. También cuando mencione "MCP de langsmith", "fetch_runs", "dataset de evaluación", "experimento", "calibrar scoring", "ver las trazas reales" o "eval".
---

# LangSmith Ops — Anabasis

Operar LangSmith con sus **15 herramientas MCP** para subir la calidad del sistema. Este skill NO configura LangSmith (eso es `setup-langsmith`); asume que ya está configurado y se enfoca en **usarlo**.

## El objetivo del sistema manda

Anabasis califica leads inmobiliarios para que **los calientes (score ≥ 70) notifiquen al asesor y los fríos/tibios no le hagan perder tiempo**. Todo uso de LangSmith debe servir a un KPI concreto, no a "mirar trazas por mirar":

- **Exactitud de clasificación**: ¿el score y el caliente/tibio/frío coinciden con lo que un humano diría? (KPI principal — el negocio depende de esto.)
- **Tasa de notificación correcta**: leads calientes que SÍ disparan `notify_advisor`, sin falsos positivos que quemen al asesor.
- **Flujo de conversación**: que Agent1 recopile los 4 datos sin loops ni cierres prematuros.
- **Costo**: mantenerse en free tier (≤ 5.000 trazas/mes) y dentro del presupuesto de tokens.

Antes de cualquier acción, preguntate: *¿qué decisión sobre el sistema voy a tomar con este dato?*

## Prerequisito: el MCP debe estar conectado

Las tools MCP se cargan al iniciar Claude Code. Si no las ves, el servidor no está conectado:

- Config correcta en `.claude/settings.json`: `command: .venv/Scripts/langsmith-mcp-server.exe`, `args: []`.
  (NO `python -m langsmith_mcp_server` — el paquete no tiene `__main__.py` y falla.)
- Tras corregir la config hay que **reiniciar Claude Code**.
- Verificar con `list_projects` — debe responder sin error.

**Proyectos** (confirmar con `list_projects`):
- Local/desarrollo: **`anabasis-loft-home-rd-dev`** (lo que usan `.env` y el MCP por defecto).
- Producción (futuro): `anabasis-loft-home-rd`.

## Modelo mental crítico: leer (MCP directo) vs escribir (SDK)

Las 15 tools se dividen en dos grupos:

**Tools de LECTURA — se ejecutan directo por MCP y devuelven datos:**
`list_projects`, `fetch_runs`, `get_thread_history`, `list_datasets`, `read_dataset`,
`list_examples`, `read_example`, `list_experiments`, `list_prompts`, `get_prompt_by_name`,
`get_billing_usage`.

**Tools de GUÍA — NO ejecutan nada, devuelven instrucciones de cómo hacerlo:**
`create_dataset`, `update_examples`, `run_experiment`, `push_prompt` (no reciben parámetros).

⇒ Para **crear datasets, correr experimentos o subir prompts** se usa el **SDK `langsmith`**
(ya instalado en `.venv`, v0.8.x) dentro de un script en `scripts/`. La tool de guía te da la
receta; el trabajo real lo hace el script. Ver [references/eval-calibracion.md](references/eval-calibracion.md).

Referencia completa de parámetros de cada tool: [references/mcp-tools.md](references/mcp-tools.md).

---

## Flujo 1 — Debug de trazas (qué pasó realmente)

Cuándo: tras correr tests, o cuando un lead se comportó raro / un score no cuadra.

1. `fetch_runs(project_name="anabasis-loft-home-rd-dev", limit=10, is_root="true", order_by="start_time desc")`
   → lista las últimas ejecuciones del grafo (nivel raíz).
2. Tomá el `trace_id` de la que te interesa y traé el árbol:
   `fetch_runs(project_name=..., trace_id="<id>", limit=50)`
   → ves cada nodo (agent1, agent2, agent3) con su input/output/tokens/latencia/error.
3. Para conversaciones multi-turno: `get_thread_history(thread_id=..., project_name=..., page_number=0)`.

Qué buscar, atado al objetivo:
- Agent1: ¿extrajo los 4 datos? ¿`data_complete` correcto? ¿re-preguntó en vez de cerrar?
- Agent2: ¿el `score_breakdown` justifica el score? ¿`lead_profile` quedó vacío (parsing falló)?
- Agent3: ¿`action` coincide con el score (≥70→notify_advisor)? ¿el mensaje filtra datos internos?
- Filtrar errores: `fetch_runs(..., error="true")`. Filtrar por agente: `run_type` / `filter`.

## Flujo 2 — Calibrar el scoring de Agent2 (el de mayor valor)

Cuándo: antes de cualquier deploy, o al cambiar prompts de Agent2 / pasar gpt-4o-mini → gpt-4o.

Objetivo: medir con números si el scoring acierta, en vez de "parece que está bien".

Resumen (playbook completo en [references/eval-calibracion.md](references/eval-calibracion.md)):
1. Definir un **dataset dorado** de ~15-25 leads ficticios con su clasificación esperada
   (caliente/tibio/frío) — casos límite incluidos (presupuesto fuera de rango, urgencia falsa, etc.).
2. Crearlo con el SDK (`scripts/eval_dataset.py`). `create_dataset` (MCP) da la receta.
3. Correr un **experimento** que pasa cada ejemplo por Agent2 y compara score/clasificación
   contra lo esperado (`scripts/eval_agent2.py`, usa `langsmith.evaluate`).
4. Leer resultados con `list_experiments(reference_dataset_name="...")` y comparar corridas
   (mini vs 4o, prompt viejo vs nuevo).
5. Decisión: solo se considera "listo para producción" si la exactitud de clasificación supera
   el umbral acordado (ej. ≥ 90% en los casos claros, sin falsos calientes).

## Flujo 3 — Iterar prompts contra inputs reales

Los prompts viven en `prompts/*.txt` (fuente de verdad del proyecto). LangSmith ayuda a
**validar variantes antes de tocar el archivo**:

- `list_prompts` / `get_prompt_by_name` para revisar prompts versionados en el hub.
- Para comparar una variante: reusá el experimento del Flujo 2 cambiando solo el system prompt
  de Agent2 — así medís el impacto en el scoring, no solo "se ve mejor".
- `push_prompt` (guía) explica cómo versionar un prompt en LangSmith si se quiere histórico.
- Regla del proyecto: si una variante gana, **copiarla al `.txt`** correspondiente. El `.txt` manda.

## Flujo 4 — Costos y uso

Cuándo: revisar que no se dispara el gasto / seguimos en free tier.

- `get_billing_usage(starting_on="YYYY-MM-DD", ending_before="YYYY-MM-DD")`
  → conteo de trazas de la org por workspace.
- Señales de alarma atadas al sistema: pico de trazas (¿loop en Agent1?), Agent2 con tokens
  muy altos por run (prompt inflado). Free tier = 5.000 trazas/mes; volumen esperado ~450/mes.

---

## Reglas

- **Local primero.** Calibrar y experimentar contra `anabasis-loft-home-rd-dev`, nunca contra
  producción. Cada experimento en local no cuesta leads reales.
- **No deployar por evaluar.** Este skill mide y recomienda; el deploy lo pide el usuario (regla 6 del CLAUDE.md).
- **Datos sensibles.** En dev se usan leads ficticios (`test_agency`). Con datos reales de Loft Home RD,
  no volcar teléfonos/nombres en datasets ni en archivos versionados.
- **El `.txt` es la fuente de verdad de los prompts**, no el hub de LangSmith.
- **Atar todo a una decisión.** Si una consulta a LangSmith no cambia una decisión sobre el sistema, no la hagas.

## Criterio de "skill bien usado"

1. Puedo traer y leer una traza real de los 3 agentes con `fetch_runs` + `get_thread_history`.
2. Existe `scripts/eval_dataset.py` y `scripts/eval_agent2.py`, y un dataset dorado en LangSmith.
3. Hay al menos un experimento con métrica de exactitud de clasificación de Agent2.
4. Toda recomendación de cambio de prompt/modelo viene respaldada por un experimento, no por intuición.

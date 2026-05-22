# Referencia — las 15 herramientas MCP de LangSmith

Servidor: `langsmith-mcp-server` (v0.1.x), arrancado por `.venv/Scripts/langsmith-mcp-server.exe`.
En Claude Code suelen exponerse con prefijo `mcp__langsmith__<nombre>`.

`*` = parámetro obligatorio. Los tipos `str|null` significan opcional.

## Tools de LECTURA (ejecutan y devuelven datos)

### list_projects
Lista proyectos. Útil para verificar conexión y encontrar el `project_name` exacto.
- `limit:int`, `project_name:str`, `more_info:str`, `reference_dataset_id:str`, `reference_dataset_name:str`

### fetch_runs
La tool central de debugging. Trae ejecuciones (runs) con filtros y paginación por presupuesto de caracteres.
- `project_name*:str`, `limit*:int`
- `page_number:int`, `trace_id:str` (todos los nodos de una traza), `run_type:str` (ej. chain/llm),
  `error:str` ("true" para solo errores), `is_root:str` ("true" para solo el nivel raíz del grafo),
  `filter:str`, `trace_filter:str`, `tree_filter:str` (filtros estilo LangSmith),
  `order_by:str` (ej. "start_time desc"), `reference_example_id:str`,
  `max_chars_per_page:int`, `preview_chars:int`

### get_thread_history
Historial de mensajes de un thread (conversación multi-turno), paginado por caracteres.
- `thread_id*:str`, `project_name*:str`, `page_number*:int`, `max_chars_per_page:int`, `preview_chars:int`

### list_datasets
Lista datasets (golden sets de evaluación).
- `dataset_ids:str(json)`, `data_type:str`, `dataset_name:str`, `dataset_name_contains:str`, `metadata:str`, `limit:int`

### read_dataset
Lee un dataset específico. Requiere uno de los dos identificadores.
- `dataset_id:str` o `dataset_name:str`

### list_examples
Trae ejemplos de un dataset, con filtros avanzados (splits, metadata).
- `dataset_id:str` | `dataset_name:str` | `example_ids:str` (uno requerido), `filter:str`, `metadata:str`,
  `splits:str`, `as_of:str`, `limit:int`, `offset:str`, `include_attachments:str`, `inline_s3_urls:str`

### read_example
Lee un ejemplo concreto.
- `example_id*:str`, `as_of:str` (versión/timestamp)

### list_experiments
Lista experimentos (corridas de eval) asociados a un dataset. **Requiere filtrar por dataset.**
- `reference_dataset_name:str` o `reference_dataset_id:str`, `limit:int`, `project_name:str`

### list_prompts
Lista prompts del hub de LangSmith.
- `is_public:str` ("true"/"false"), `limit:int`

### get_prompt_by_name
Trae un prompt por su nombre exacto.
- `prompt_name*:str`

### get_billing_usage
Conteo de trazas de la organización (uso/facturación) por workspace.
- `starting_on*:str` (YYYY-MM-DD), `ending_before*:str` (YYYY-MM-DD), `workspace:str|null`, `on_current_plan:str`

## Tools de GUÍA (no ejecutan — devuelven instrucciones; sin parámetros)

Estas tools devuelven *cómo* hacer la acción con el SDK `langsmith`. El trabajo real se hace en un script.

### create_dataset
Explica cómo crear un dataset. → implementar con `Client.create_dataset` + `create_examples` en `scripts/eval_dataset.py`.

### update_examples
Explica cómo actualizar ejemplos de un dataset. → `Client.update_examples` en un script.

### run_experiment
Explica cómo correr un experimento/eval. → `langsmith.evaluate(target, data=..., evaluators=[...])` en `scripts/eval_agent2.py`.

### push_prompt
Explica cómo versionar/subir un prompt al hub. → `Client.push_prompt` en un script (opcional; el `.txt` local manda).

## Patrón de uso

1. Para **inspeccionar** (trazas, datasets, prompts, costos): llamá la tool de lectura directo.
2. Para **crear/correr** (dataset, experimento, prompt): llamá la tool de guía para confirmar la
   firma actual del SDK, luego escribí/corré el script en `scripts/` con el SDK `langsmith`.
3. Siempre pasá `project_name="anabasis-loft-home-rd-dev"` en local.

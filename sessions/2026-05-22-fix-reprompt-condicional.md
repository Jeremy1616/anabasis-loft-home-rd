# Tarea — Fix de re-prompt: ruteo condicional + acumulación de datos

**Fecha:** 2026-05-22
**Estado:** ✅ Completo y validado end-to-end (LLM real)
**Skill:** `build-agent`

## Problema (diagnóstico real)

El síntoma reportado era "Agent1 no re-pregunta y los scores salen bajos (0/3 leads
notifican al asesor)". Tras revisar el código, el diagnóstico fue distinto al supuesto:

- El re-prompt de Agent1 **ya estaba** en `prompts/agent1_es.txt` (instruye preguntar el dato faltante si `data_complete=false`).
- `data_complete` **ya se calculaba** en `extractors.extract_lead_data`.

La causa raíz eran **dos bugs estructurales**:

1. **Grafo incondicional** — `graph.py` corría siempre `agent1 → agent2 → agent3` en cada turno.
   Aunque Agent1 generaba la pregunta correcta, el grafo no se detenía: Agent2 calificaba sobre
   datos incompletos (score frío prematuro) y Agent3 generaba un mensaje de cierre genérico que
   **sobrescribía** la pregunta de Agent1 en `runner.py` (`reply = final.message_to_lead`).

2. **`lead_data` no se acumulaba entre turnos** — `runner.py` inicia `lead_data={}` en cada
   llamada y Agent1 solo extraía del `current_message`. Entonces en el turno 2 se perdían los
   datos del turno 1 y `data_complete` nunca llegaba a True (loop infinito de preguntas).
   Este segundo bug estaba latente y lo destapó el fix del primero.

## Cambios

| Archivo | Cambio |
|---|---|
| `core/graph.py` | Nueva función `_route_after_agent1` + `add_conditional_edges`: si `data_complete=False` → `END`; si `True` → `agent2`. |
| `core/runner.py` | Branch para flujo incompleto: si `lead_data["data_complete"]` es False, devuelve la última respuesta de Agent1 como `reply`, con `action="continue_conversation"`, `classification="pendiente"`, `score=0`, sin calificación. |
| `core/agents/agent1_reception.py` | Agent1 extrae datos de **todos los mensajes role="user"** (historial + actual), no solo el último. Así `lead_data` se reconstruye correcto desde el historial que n8n ya devuelve. Solo mensajes del lead — el texto del asistente lista opciones y daría falsos positivos. |

## Contrato con n8n (nuevo)

Se añadió una 4ª acción: **`continue_conversation`**. n8n debe solo reenviar `reply` al lead
y esperar el siguiente mensaje (no notificar asesor, no clasificación final todavía).
Acciones totales: `continue_conversation` / `notify_advisor` / `nurturing` / `save_history`.

## Decisión de diseño

Se eligió **reconstruir `lead_data` desde el historial** (que n8n ya round-trippea vía
`updated_history`) en vez de añadir un parámetro `lead_data` al `run_graph()`. Razón: no cambia
el contrato que n8n persiste, y hace el sistema auto-reparable desde el historial.

## Lo que NO hizo falta (vs. el plan viejo del MEMORY)

- No se creó `agent1_es_reprompt.txt` — el prompt único ya maneja ambos casos.
- No se tocaron los umbrales de Agent2 — no eran la causa.
- No se reescribió `extractors.py`.

## Validación

- `tests/test_routing_fix.py` — 17/17 sin gastar tokens (función de ruteo + branching del runner con grafo stubbeado).
- `tests/test_e2e_reprompt.py` — 2 turnos reales con gpt-4o-mini (~$0.0014 USD):
  - Turno 1 ("Hola, busco un apartamento en Piantini") → `continue_conversation`, devuelve pregunta de presupuesto, score 0.
  - Turno 2 ("Tengo $180,000 USD y quiero mudarme este mes") → `data_complete=True`, score 100, caliente, `notify_advisor`, advisor_summary completo.

```bash
./.venv/Scripts/python.exe tests/test_routing_fix.py
./.venv/Scripts/python.exe tests/test_e2e_reprompt.py
```

## Ajustes en el test del skill (`test_build.py`)

- Escenario 1 reescrito al contrato nuevo: un primer mensaje sin los 4 datos espera
  ahora `action=continue_conversation`, `classification=pendiente`, `score=0`
  (antes esperaba frío/tibio + save_history/nurturing — contrato viejo).
- Arreglado el cálculo de path del root (subía 4 niveles, llegaba a `.claude`; ahora
  sube 5 y corre standalone sin `PYTHONPATH`).
- Suite completa: **29/29 pasados** (~$0.0019 USD con gpt-4o-mini en los 3 agentes).

## Pendiente / a vigilar

- `extractors.py` usa regex; matches dependen del catálogo del config. Verificar que el catálogo real de Loft Home RD cubre las zonas/tipos que los leads escriben.
- Calibración de scoring de Agent2 con gpt-4o real (no mini) antes de producción.

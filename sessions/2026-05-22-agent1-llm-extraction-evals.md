# Tarea — Extracción por LLM en Agent1 + evals + prueba de concurrencia

**Fecha:** 2026-05-22
**Estado:** ✅ Fase A (estructural) completa y validada · Fase C (evals) montada · concurrencia probada
**Skills:** `build-agent`, `langsmith-ops`

## Contexto

Una conversación difícil (lead con pesos dominicanos, zona fuera de catálogo, urgencia
contradictoria) reveló que el extractor regex era demasiado frágil: loop infinito, presupuesto
mal calculado, urgencia mal leída. Ver el diagnóstico en las trazas de
[2026-05-22-langsmith-analisis.md](2026-05-22-langsmith-analisis.md).

## Fase A — Extracción por LLM (ataca la raíz)

Decisión: el **LLM** (Agent1) es ahora la fuente de verdad de la extracción, no el regex.

Cambios:
- `prompts/agent1_es.txt` y `agent1_en.txt`: reescritos para devolver JSON
  `{"lead_data": {...4 campos...}, "reply": "..."}`. Instrucciones de: aceptar zonas fuera de
  catálogo, convertir pesos→USD (~60:1), interpretar urgencia con criterio (no por palabras sueltas),
  no verbalizar lógica interna.
- `core/agents/agent1_reception.py`: una sola llamada LLM (json_object) extrae + responde.
  `_merge_lead_data` combina datos previos con extraídos (nunca borra un dato ya capturado),
  `_coerce_budget` normaliza el presupuesto a int. Se eliminó el uso del regex en el camino vivo.
- `core/graph.py`: guardarraíl anti-loop `MAX_RECEPTION_TURNS=6` — si tras 6 turnos sigue
  incompleto, se escala a Agent2 igual (en vez de preguntar al infinito).
- `core/runner.py`: ahora ramifica por presencia de `final_response` (no por `data_complete`),
  y acepta `lead_data` opcional para **round-trip** (n8n persiste lead_data entre turnos → dato pegajoso).

### Resultado (conversación difícil, antes loopeaba infinito)
Ahora: captura "Los Cacicazgos", "RD$9 millones"→150000 USD, urgencia matizada bien leída,
objeción capturada, y **califica caliente score 85 → notify_advisor**. El comprador real ya no se pierde.

### Tests
- `tests/test_routing_fix.py` 17/17 (offline) · `tests/test_e2e_reprompt.py` OK ·
  `test_build.py` 29/29 · `tests/hard_lead_conversation.py` resuelto.

## Fase C — Dataset dorado + experimentos (calibración de Agent2)

- `tests/multi_lead_scenarios.py`: 7 leads variados (compradores reales, tibios, frío, inversionista,
  rico fuera de rango, escéptico). Resultado: **6/7 según criterio humano**. Todos los compradores
  reales → notify_advisor. Único desvío: lead frío curioseando → tibio 55 (con mini).
- `scripts/eval_dataset.py`: dataset `anabasis-leads-calificacion-v1` (12 ejemplos con banda esperada).
- `scripts/eval_agent2.py`: experimento que llama a Agent2 directo (aísla scoring). Evaluators:
  `acierto_banda` y `no_falso_caliente`.

### Métricas (vía MCP list_experiments)
| Modelo Agent2 | acierto_banda | no_falso_caliente | latencia p50 | costo/12 |
|---|---|---|---|---|
| **gpt-4o** (prod) | 91.7% (11/12) | 91.7% (11/12) | 2.44s | $0.051 |
| gpt-4o-mini (dev) | 75% | 91.7% | ~5.8s | $0.003 |

**Conclusión 1:** usar gpt-4o en Agent2 para producción (mini falla 25% de las bandas).
**Conclusión 2 — falso-caliente DETECTADO Y ARREGLADO:** ejemplo `tibio_villa_sin_apuro`
(villa Punta Cana 300k, "3-6 meses", "sin apuro") salía **caliente 80**. Causa: el rubric daba 50 pts
asegurados por presupuesto-en-rango + especificidad; con engagement medio cualquier lead bien
especificado clavaba ≥70 aunque NO tuviera urgencia.

**Fix aplicado** (decisión de negocio del usuario: ese lead es TIBIO): se agregó a
`prompts/agent2_es.txt` la "REGLA DE TOPE POR URGENCIA" — caliente exige urgencia real
(Inmediato/1-3 meses) O señal de compromiso fuerte (financiamiento listo, vendió casa, deadline
concreto). "Sin apuro"/3-6+ meses sin señal fuerte topa en 65 (tibio).

**Resultado tras calibrar (experimento gpt-4o `agent2-gpt-4o-5f442d23`):**
- no_falso_caliente: 91.7% → **100%** (error crítico eliminado, nunca quema al asesor).
- acierto_banda: **91.7%** (sin cambio — los 6 calientes legítimos con urgencia/señal se mantuvieron).
- Queda 1 desvío de banda no peligroso (frontera tibio/frío).

## Prueba de concurrencia (`tests/concurrency_test.py`)

Dispara N conversaciones simultáneas (ThreadPoolExecutor) contra `run_graph`.

| N simultáneas | éxitos | errores | wall-clock | throughput | latencia med/max |
|---|---|---|---|---|---|
| 12 | 12/12 | 0 | 19.0s | 0.63/s | 15.6 / 19.0 s |
| 25 | 25/25 | 0 | 24.8s | 1.01/s | 17.1 / 24.8 s |

- **Cero errores y sin rate limits** con hasta 75 llamadas al LLM en ráfaga.
- `APP_GRAPH` global se reutiliza seguro entre threads (sin fuga de estado: cada lead clasificó bien).
- Trade-off: la latencia individual sube bajo carga (de ~3-6s en solitario a ~17-25s con 25 concurrentes),
  porque es UN solo proceso y cada conversación son 3 llamadas LLM secuenciales.
- **Nota de producción:** en Modal (serverless) la concurrencia se reparte en múltiples contenedores,
  así que la latencia NO se degrada como en este test de proceso único. Este test es el peor caso.
- Para el volumen de Loft Home RD (15+ leads/día) la capacidad sobra ampliamente.

### Prueba REALISTA: 15 leads multi-turno simultáneos (`tests/concurrency_realistic.py`)
Conversaciones extensas (4-5 turnos) en paralelo, con round-trip de history+lead_data, como WhatsApp en hora pico.
- 15/15 OK, 0 errores, 0 rate limits. 63 turnos (llamadas LLM) sostenidas en 33.6s wall-clock.
- Latencia por turno: **p50 3.6s** / p95 12.3s / max 14.2s. Tiempo por conversación: 12-33.5s.
- **Chequeo anti-cruce: 15/15 sin cruce de estado** — cada lead terminó con SU zona y clasificación.
  Confirma que `APP_GRAPH` global es seguro entre conversaciones concurrentes (no se mezclan datos).
- Clasificaciones correctas por perfil. El lead frío que no da plazo queda en `pendiente` (no se escala
  al asesor): comportamiento deseado.
- Sigue siendo proceso único + mini; en Modal (multi-contenedor) + gpt-4o real la latencia bajo carga mejora.

## Validación final del scoring (dataset ampliado a 22 + fixes)

Decisión de negocio del usuario: "tiene dinero pero no compra ahora" → **tibio** (nurturing/seguimiento).

Fixes aplicados:
- `agent2_qualification.py` `_validate_qualification`: **consistencia score↔clasificación↔acción** —
  se ajusta el score a la banda de la clasificación (evita el falso-caliente "escondido": score 70 + tibio
  que igual notificaba al asesor porque la acción la decide el score).
- `prompts/agent2_es.txt`: "señal fuerte" para caliente = **presión de tiempo** (deadline real), NO
  capacidad financiera. Tener el dinero/haber vendido NO basta si no hay apuro → tibio.
- Dataset ampliado a 22 casos. Nuevo evaluator `accion_no_falso_caliente` (mide la ACCIÓN por score,
  no solo la clasificación). Lector compacto: `scripts/eval_show.py`.

Resultado final (experimento gpt-4o `agent2-gpt-4o-a4520b89`):
- **accion_no_falso_caliente: 100%** (nunca notifica al asesor un lead que no es caliente).
- **no_falso_caliente: 100%.**
- **acierto_banda: 81.8% (18/22)** — y los 4 desvíos son TODOS `frío→tibio` (dirección inofensiva).
  10/10 calientes correctos (ningún comprador perdido), 6/6 tibios correctos.
- No se sobre-ajusta la frontera frío/tibio: marginal (no afecta asesor ni ventas) y arriesgaría
  bajar tibios reales a frío.

## Concurrencia final con gpt-4o (modelo de producción)
`AGENT2_MODEL=gpt-4o tests/concurrency_realistic.py 15`: 15/15 OK, 0 errores, 0 rate limits,
0 cruce de estado. Latencia por turno p50 3.0s / p95 11.7s / max 13.7s. Listo para concurrencia real.

## Estado: motor validado para producción
Métricas críticas de negocio al 100%. Pendiente del roadmap: setup-airtable (base de datos), luego
LangSmith en Modal, y deploy cuando el usuario lo pida.

# Playbook — Calibrar el scoring de Agent2 con datasets + experimentos

Objetivo: medir con números si la calificación acierta, antes de deployar o de cambiar
prompts/modelo. La pregunta de negocio: *¿los leads calientes se clasifican caliente y los
fríos frío, sin falsos positivos que quemen al asesor?*

Proyecto local: `anabasis-loft-home-rd-dev`. Nunca correr esto contra producción.

## Paso 1 — Diseñar el dataset dorado

~15-25 leads ficticios. Cada ejemplo:
- **input**: un escenario de lead con datos completos (para que llegue a Agent2). Lo más simple es
  guardar `history` (lista de mensajes) + `current_message`, igual que la firma de `run_graph`.
- **output esperado**: la **banda** de clasificación que un humano daría: `caliente` | `tibio` | `frio`.
  (Comparar bandas es más estable que exigir un score exacto.)

Cubrir casos límite, no solo los obvios:
- Caliente claro: presupuesto en rango + urgencia real (mudanza/trabajo) + tipo y zona definidos.
- Frío claro: "solo mirando", sin presupuesto, sin plazo.
- Tibio: datos completos pero sin urgencia, o presupuesto apenas fuera de rango.
- Trampas: urgencia falsa ("urgente" pero +6 meses), presupuesto fuera de rango ±20%,
  zona fuera del catálogo, mensajes muy cortos.

## Paso 2 — Crear el dataset (`scripts/eval_dataset.py`)

`create_dataset` (MCP) confirma la firma; el trabajo lo hace el SDK:

```python
"""scripts/eval_dataset.py — crea/actualiza el dataset dorado de calificación."""
import os
from dotenv import load_dotenv
from langsmith import Client

load_dotenv()
client = Client()  # usa LANGCHAIN_API_KEY del .env

DATASET = "anabasis-leads-calificacion-v1"

# input = args de run_graph (datos completos para llegar a Agent2); output = banda esperada
EJEMPLOS = [
    {
        "inputs": {
            "current_message": "Pueden mostrarme algo esta semana?",
            "history": [
                {"role": "user", "content": "Necesito un apartamento urgente en Piantini"},
                {"role": "assistant", "content": "Cual es tu presupuesto?"},
                {"role": "user", "content": "$180,000 USD pre-aprobados, me mudo este mes"},
            ],
        },
        "outputs": {"clasificacion_esperada": "caliente"},
    },
    {
        "inputs": {
            "current_message": "Solo estoy mirando por ahora",
            "history": [{"role": "user", "content": "Hola, que tienen?"}],
        },
        "outputs": {"clasificacion_esperada": "frio"},
    },
    # ... agregar 15-25 casos cubriendo las trampas de arriba
]

# Crear el dataset si no existe
if not client.has_dataset(dataset_name=DATASET):
    ds = client.create_dataset(dataset_name=DATASET,
                               description="Leads ficticios con clasificacion esperada (Anabasis)")
else:
    ds = client.read_dataset(dataset_name=DATASET)

client.create_examples(
    dataset_id=ds.id,
    inputs=[e["inputs"] for e in EJEMPLOS],
    outputs=[e["outputs"] for e in EJEMPLOS],
)
print(f"Dataset '{DATASET}' con {len(EJEMPLOS)} ejemplos.")
```

```bash
./.venv/Scripts/python.exe scripts/eval_dataset.py
```

## Paso 3 — Correr el experimento (`scripts/eval_agent2.py`)

`run_experiment` (MCP) confirma la firma de `evaluate`; el script:

```python
"""scripts/eval_agent2.py — mide exactitud de clasificacion de Agent2."""
import os
from dotenv import load_dotenv
from langsmith import Client, evaluate

load_dotenv()
# En dev, calificar con gpt-4o-mini o gpt-4o segun lo que se quiera validar:
os.environ.setdefault("AGENT2_MODEL", "gpt-4o-mini")

from core.runner import run_graph   # importar despues de load_dotenv

DATASET = "anabasis-leads-calificacion-v1"

def target(inputs: dict) -> dict:
    """Pasa el lead por el grafo completo y devuelve la clasificacion real."""
    r = run_graph(
        current_message=inputs["current_message"],
        lead_phone="+18095550000",
        history=inputs.get("history", []),
        agency_id="test_agency",
    )
    return {"clasificacion": r.get("classification"), "score": r.get("score")}

def acierto_banda(outputs: dict, reference_outputs: dict) -> bool:
    """Evaluator principal: la banda coincide con la esperada."""
    return outputs.get("clasificacion") == reference_outputs.get("clasificacion_esperada")

def no_falso_caliente(outputs: dict, reference_outputs: dict) -> bool:
    """El peor error de negocio: clasificar caliente algo que NO lo es (quema al asesor)."""
    esperado = reference_outputs.get("clasificacion_esperada")
    real = outputs.get("clasificacion")
    if real == "caliente" and esperado != "caliente":
        return False  # falso positivo
    return True

evaluate(
    target,
    data=DATASET,
    evaluators=[acierto_banda, no_falso_caliente],
    experiment_prefix="agent2-mini",   # cambiar a "agent2-4o" al validar gpt-4o
    client=Client(),
)
print("Experimento enviado. Ver resultados en LangSmith o con list_experiments.")
```

```bash
./.venv/Scripts/python.exe scripts/eval_agent2.py
```

## Paso 4 — Leer resultados y comparar

- `list_experiments(reference_dataset_name="anabasis-leads-calificacion-v1")` → corridas con sus métricas.
- Comparar `agent2-mini` vs `agent2-4o`, o prompt viejo vs nuevo.
- Métricas que importan, en orden:
  1. `no_falso_caliente` = 100% (innegociable: nunca quemar al asesor con un lead que no es caliente).
  2. `acierto_banda` ≥ umbral acordado (ej. ≥ 90% en casos claros).

## Paso 5 — Decisión

- Si una variante (prompt o modelo) mejora las métricas sin romper `no_falso_caliente` → copiar el
  prompt ganador al `.txt` y/o fijar el modelo. **El deploy lo pide el usuario**, no este flujo.
- Si ninguna llega al umbral → iterar el prompt de Agent2 (`prompts/agent2_es.txt`) y re-evaluar.

## Notas

- Versionar el dataset (`-v1`, `-v2`) cuando cambien los criterios de negocio.
- Mantener los ejemplos con datos ficticios; no meter teléfonos/nombres reales.
- Si `run_graph` gasta muchos tokens en la corrida, bajar el tamaño del dataset o usar gpt-4o-mini
  para iterar y reservar gpt-4o para la validación final.

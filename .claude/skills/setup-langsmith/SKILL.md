---
name: setup-langsmith
description: CONFIGURACIÓN INICIAL de LangSmith (solo el setup, no el uso diario) — crear cuenta y API key, crear el proyecto, poner las variables LANGCHAIN_* en .env, conectar el MCP server, y verificar que las trazas aparecen. Usar cuando el usuario quiera INSTALAR/CONECTAR LangSmith por primera vez, arreglar la conexión del MCP, o configurar tracing en Modal para producción. NOTA: para USAR LangSmith en el día a día (leer trazas reales vía MCP, calibrar el scoring de Agent2 con datasets/experimentos, correr evals, comparar prompts, ver costos) el skill es `langsmith-ops`, no este. Este skill termina cuando el tracing funciona; `langsmith-ops` empieza ahí.
---

# Setup LangSmith — Anabasis

Configurar observabilidad de los agentes LangGraph. Permite ver en tiempo real cada ejecución del grafo: qué input recibió cada agente, qué output generó, cuántos tokens gastó, cuánto tardó, y si hubo errores.

Para tu volumen (450 trazas/mes con 15 leads diarios), el **free tier de 5,000 trazas es suficiente** — no pagas nada.

## Cuándo configurar

**Etapa 1 — Local primero (RECOMENDADO)**
Configurar LangSmith en `.env` local. Cada vez que corras tests con `python scripts/tests.py`, las trazas aparecen en smith.langchain.com en tiempo real.

Beneficios:
- Ver cómo se mueve el state entre los 3 agentes
- Identificar el agente que gasta más tokens
- Comparar variantes de prompts en el Playground antes de deployar

**Etapa 2 — Producción en Modal**
Solo cuando el sistema esté validado en local Y el usuario lo pida explícitamente. Añadir las variables a Modal secrets.

## Prerequisitos

- Cuenta gratuita en `smith.langchain.com`
- Skills `build-agent` completo (sin LangGraph corriendo, LangSmith no tiene qué trazar)
- Variables del proyecto ya configuradas en `.env`

## Orden de implementación

1. Crear cuenta en LangSmith (5 minutos)
2. Crear API key
3. Crear el proyecto `anabasis-loft-home-rd`
4. Añadir variables al `.env` local
5. Ejecutar un test y verificar que la traza aparece
6. (Más adelante) Añadir variables a Modal secrets para producción
7. (Más adelante) Configurar data masking para datos sensibles

## Paso 1 — Crear cuenta

1. Ir a **smith.langchain.com**
2. Sign up con GitHub o email
3. Confirmar email
4. **No requiere tarjeta de crédito** para el free tier

## Paso 2 — Crear API key

1. En smith.langchain.com → Settings → API Keys
2. Click "Create API Key"
3. Nombre: `anabasis-system`
4. Copiar el valor (empieza con `lsv2_pt_...`)

⚠️ La key solo se muestra una vez. Guardarla inmediatamente.

## Paso 3 — Crear proyecto

LangSmith organiza las trazas por proyecto.

1. En smith.langchain.com → Projects → New Project
2. Nombre exacto: `anabasis-loft-home-rd`
3. Description: "Sistema IA atención leads Loft Home RD"

## Paso 4 — Variables de entorno

Añadir al `.env` local:

```env
# LangSmith - Observabilidad
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=lsv2_pt_xxxxxxxxxx
LANGCHAIN_PROJECT=anabasis-loft-home-rd
LANGCHAIN_ENDPOINT=https://api.smith.langchain.com
```

**Importante:** los nombres son `LANGCHAIN_*` (no `LANGSMITH_*`). Es legacy de cuando LangSmith era parte de LangChain.

## Paso 5 — Verificar que funciona

```bash
# Ejecutar un test simple del grafo
python scripts/tests.py
```

Sin cambiar NADA en el código de los agentes, ir inmediatamente a:
`smith.langchain.com/projects/p/anabasis-loft-home-rd`

Deberías ver una traza nueva con:
- El input que recibió el grafo
- Cada nodo (agent1, agent2, agent3) como sub-traza
- El output final
- Latencia total y de cada nodo
- Tokens consumidos por cada agente

Si NO aparece la traza, ver `references/troubleshooting.md`.

## Paso 6 — Producción (cuando el usuario lo pida)

Para que LangSmith capture trazas de producción en Modal:

1. Ir a modal.com/secrets → editar `anabasis-secrets`
2. Añadir las mismas 4 variables del `.env`
3. Redeploy: `modal deploy api/modal_endpoint.py`

LangSmith captura trazas automáticamente — no cambia el código.

## Cómo usar LangSmith para mejorar el sistema

### Caso 1 — Ver qué agente gasta más tokens

1. Abrir cualquier traza
2. Click en cada sub-nodo (agent1, agent2, agent3)
3. Ver "Token usage" en cada uno
4. Identificar el más caro (probablemente Agente 2 con GPT-4o)

### Caso 2 — Probar un prompt nuevo sin afectar producción

1. Abrir una traza real (lead que llegó a producción)
2. Click en el agente que quieres modificar (ej: Agente 2)
3. Click "Playground" (esquina superior derecha)
4. Modificar el system prompt
5. Click "Run" — ejecuta con el mismo input real
6. Comparar lado a lado: tokens, latencia, output
7. Si el nuevo prompt es mejor, copiarlo al archivo `prompts/agent2_es.txt` del proyecto
8. Hacer redeploy cuando el usuario lo pida

### Caso 3 — Debuggear un lead específico

Usuario reporta: "Este lead llegó y el bot le respondió raro."
1. Buscar la traza por teléfono o timestamp
2. Ver exactamente qué state recibió cada agente
3. Identificar dónde se rompió la conversación
4. Probar variantes del prompt en el Playground

### Caso 4 — Monitoreo en producción

Configurar alertas (incluido en free tier):
- Alerta si Agente 2 supera 3,000 tokens (indicador de loop)
- Alerta si latencia P95 supera 15 segundos
- Alerta si tasa de error supera 5%

Detalles en `references/monitoring.md`.

## Privacidad y data masking (importante para producción)

Las trazas incluyen el mensaje completo del lead. Para Loft Home RD esto incluye nombres, presupuestos y zonas — datos personales de clientes.

**Para el MVP en local con test_agency:** sin problema, son datos ficticios.

**Para producción con datos reales:** activar data masking en LangSmith para hashear teléfonos y nombres antes de enviar la traza. Detalles en `references/privacy.md`.

## Decisiones de diseño

**Por qué LangSmith y no Langfuse self-hosted**
Langfuse es open source y self-host gratuito, pero requiere infra adicional (Postgres + Redis). Para el MVP con 15 leads/día, LangSmith free tier es plug-and-play. Si en V2 el cliente requiere que los datos no salgan de su infraestructura, migrar a Langfuse.

**Por qué configurar primero en local**
Permite iterar en prompts y arquitectura sin gastar trazas del límite mensual de producción. En local puedes correr 100 tests en una sesión, en producción cada test es un lead real.

**Por qué proyectos separados**
En el futuro si tienes otros clientes (V2), cada uno tiene su propio proyecto en LangSmith (`anabasis-cliente-2`, `anabasis-cliente-3`). Las trazas no se mezclan.

## Patrones que NUNCA usar

```python
# NUNCA - hardcodear la API key
os.environ["LANGCHAIN_API_KEY"] = "lsv2_pt_xxx"

# NUNCA - logear el contenido de trazas en archivos locales
# (LangSmith ya lo hace, duplicar es waste de disco)

# NUNCA - activar tracing en producción sin data masking
# si hay datos personales del cliente final

# SIEMPRE - cargar desde env
import os
# Las variables LANGCHAIN_* las lee LangChain automáticamente
# No necesitas hacer nada más en el código
```

## Criterio de "skill completo"

1. Cuenta en LangSmith creada
2. Proyecto `anabasis-loft-home-rd` existe
3. Variables LANGCHAIN_* en `.env` local
4. Una corrida de `tests.py` genera trazas visibles en smith.langchain.com
5. Capaz de abrir una traza y ver los 3 agentes con sus tokens
6. Pendiente para más adelante: añadir a Modal secrets cuando el usuario autorice deploy

# Requirements.txt — Dependencias del Sistema

Lista exacta de paquetes Python que necesita el sistema.

## Archivo `requirements.txt`

```
# ─── LangGraph + LangChain (motor de agentes) ─────────────────────
langgraph>=0.2.0,<0.3.0
langchain-openai>=0.2.0,<0.3.0
langchain-core>=0.3.0,<0.4.0

# ─── Modal (plataforma de deploy) ─────────────────────────────────
modal>=0.63.0

# ─── FastAPI (endpoint HTTP) ──────────────────────────────────────
fastapi>=0.110.0
pydantic>=2.0.0

# ─── HTTP requests (Airtable, validaciones) ───────────────────────
requests>=2.31.0
aiohttp>=3.9.0

# ─── Utilidades ──────────────────────────────────────────────────
python-dotenv>=1.0.0
```

---

## Explicación de cada paquete

### LangGraph + LangChain

**`langgraph>=0.2.0,<0.3.0`**
El framework de grafos. Versión pinned a 0.2.x porque 0.3 tiene cambios breaking en el API de nodos.

**`langchain-openai>=0.2.0`**
Wrapper de LangChain sobre OpenAI. Necesario para `ChatOpenAI()`.

**`langchain-core>=0.3.0`**
Tipos base como `SystemMessage`, `HumanMessage`. Es transitiva de langgraph pero la pinneamos explícitamente.

### Modal

**`modal>=0.63.0`**
Cliente de Modal. La versión 0.63 introdujo el decorador `@modal.fastapi_app()` que usamos.

### FastAPI + Pydantic

**`fastapi>=0.110.0`**
Framework web. Modal lo usa internamente pero también lo necesitamos explícito para los type hints.

**`pydantic>=2.0.0`**
Validación de datos. Lo usa FastAPI internamente. v2 es importante porque v1 tiene API completamente diferente.

### HTTP

**`requests>=2.31.0`**
Cliente HTTP sincrono. Lo usamos para Airtable.

**`aiohttp>=3.9.0`**
Cliente HTTP asíncrono. Necesario para algunas operaciones de Modal y para futuras integraciones async.

### Utilidades

**`python-dotenv>=1.0.0`**
Lee variables de `.env` en desarrollo local. En Modal no se usa (los secrets vienen del dashboard).

---

## Lo que NO está en requirements.txt y por qué

**`pyairtable`** — Decidimos usar `requests` directo para tener más control y menos dependencias. `pyairtable` añade ~5MB al contenedor sin beneficio real para nuestro uso.

**`openai`** (paquete oficial) — Lo trae `langchain-openai` transitivamente. No necesitamos importarlo directamente.

**`tiktoken`** — Para contar tokens manualmente. No lo necesitamos porque OpenAI lo devuelve en `response_metadata`.

**`numpy`, `pandas`** — No procesamos datos tabulares en el endpoint. Si lo necesitas para análisis offline, añádelos en un `requirements-dev.txt` separado.

**`pytest`, `black`, `ruff`** — Herramientas de desarrollo, NO van en el contenedor de producción. Van en `requirements-dev.txt` si los usas.

---

## Tamaño aproximado del contenedor

Con las dependencias actuales:
- Imagen base Debian slim: ~50 MB
- Python 3.11: ~30 MB
- Paquetes pip: ~250 MB
- **Total: ~330 MB**

Modal tiene cache de capas, así que después del primer deploy los siguientes son mucho más rápidos (~10 segundos).

---

## Cómo actualizar dependencias en el futuro

Cuando salga una versión nueva (ej: LangGraph 0.3):

1. Probar en local primero:
   ```bash
   pip install langgraph==0.3.0
   python scripts/test_build.py
   ```

2. Si los tests pasan, actualizar `requirements.txt`:
   ```
   langgraph>=0.3.0,<0.4.0
   ```

3. Redeploy:
   ```bash
   modal deploy api/modal_endpoint.py
   ```

4. Verificar health check y un request real con curl

5. Si algo falla, revertir el `requirements.txt` y redeploy

**NO actualices todo a la vez.** Una dependencia a la vez para identificar qué rompió si algo falla.

---

## `requirements-dev.txt` (opcional, para desarrollo local)

Si quieres añadir herramientas de desarrollo que NO van al contenedor:

```
# Tests
pytest>=8.0.0

# Linting/formatting
black>=24.0.0
ruff>=0.4.0

# Type checking
mypy>=1.10.0

# Para correr tests con dotenv
python-dotenv>=1.0.0
```

Instalar con: `pip install -r requirements-dev.txt`

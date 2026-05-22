# Debugging Modal — Cómo Diagnosticar Problemas

Guía práctica para resolver los problemas más comunes con el endpoint Modal.

---

## Comandos esenciales

```bash
# Ver logs en tiempo real (los más recientes primero)
modal app logs anabasis-lead-system

# Ver últimas 100 líneas
modal app logs anabasis-lead-system --last 100

# Ver logs de un timestamp específico
modal app logs anabasis-lead-system --since "1h ago"

# Listar todos los apps deployados
modal app list

# Ver estadísticas del app
modal app stats anabasis-lead-system

# Detener el app (deja de aceptar requests)
modal app stop anabasis-lead-system
```

---

## Problemas comunes y soluciones

### 1. "ModuleNotFoundError" al hacer deploy

**Síntoma:** `modal deploy` falla con error tipo:
```
ModuleNotFoundError: No module named 'core'
```

**Causa:** Modal no está incluyendo la carpeta `core/` en el contenedor.

**Solución:** Verificar que tienes `__init__.py` en cada carpeta de Python:
```
core/
├── __init__.py
├── runner.py
├── agents/
│   └── __init__.py
└── utils/
    └── __init__.py
```

Los `__init__.py` pueden estar vacíos pero deben existir.

---

### 2. "ImportError: cannot import name X"

**Síntoma:** El deploy funciona pero al hacer un request:
```
ImportError: cannot import name 'run_graph' from 'core.runner'
```

**Causa:** Cambio en el código sin re-deploy.

**Solución:** Redeployar:
```bash
modal deploy api/modal_endpoint.py
```

Si persiste, verificar que el código local coincide con lo que esperas:
```bash
# Buscar la función en el código
grep -r "def run_graph" core/
```

---

### 3. "Secret 'anabasis-secrets' not found"

**Síntoma:** El deploy funciona pero al iniciar el contenedor:
```
SecretNotFoundError: 'anabasis-secrets'
```

**Causa:** El secret no existe en tu cuenta de Modal o tiene nombre diferente.

**Solución:**
1. Ir a modal.com/secrets
2. Verificar que existe un secret llamado EXACTAMENTE `anabasis-secrets`
3. Verificar que tu cuenta tiene acceso (debes ser miembro del workspace)
4. Si el nombre es diferente: renombrar o cambiar el código

---

### 4. Cold start lento (>15 segundos)

**Síntoma:** Primer request después de inactividad tarda mucho.

**Causas posibles:**
- Imagen del contenedor muy grande
- Inicialización del grafo es lenta
- Carga de prompts desde disco

**Diagnóstico:**
```bash
modal app logs anabasis-lead-system --since "1h ago" | grep -i "init\|cold"
```

Buscar la línea `[INIT] LangGraph inicializado` — el tiempo entre el inicio del contenedor y esa línea es el tiempo de carga.

**Soluciones:**
- Aceptar el cold start (15 leads/día → poco impacto)
- Cambiar `min_containers=1` (~$5 USD/mes pero elimina cold start)
- Hacer ping al `/health` cada 5 minutos desde n8n (gratis pero feo)

---

### 5. Request devuelve 500 sin información

**Síntoma:** El endpoint devuelve `{"error": "Error interno del sistema"}` consistentemente.

**Causa:** Por diseño NO exponemos el error al cliente (seguridad). El detalle está en los logs.

**Solución:**
```bash
modal app logs anabasis-lead-system --last 50 | grep ERROR
```

Buscar el traceback. Los errores típicos:
- `OpenAI API rate limit` → esperar o subir el rate limit en OpenAI
- `KeyError 'agency_config'` → el state no se está propagando correctamente
- `JSONDecodeError` → el LLM devolvió texto no-JSON, revisar el prompt

---

### 6. Timeouts (request tarda más de 60 segundos)

**Síntoma:** El cliente recibe timeout. Modal corta el request.

**Causa:** Algún agente tardó demasiado o entró en loop.

**Diagnóstico:**
```bash
modal app logs anabasis-lead-system --last 100 | grep -i "timeout\|exceeded"
```

**Soluciones:**
- Si es OpenAI: el modelo está colgado, retry usualmente arregla
- Si es loop en código: revisar prompts y validaciones
- Subir timeout si es necesario (NO recomendado, indica problema real):
  ```python
  @app.cls(timeout=120)  # de 60 a 120 segundos
  ```

---

### 7. "ValidationError" del Pydantic

**Síntoma:** El endpoint devuelve 422 con detalles confusos.

**Causa:** El payload de n8n no coincide con lo esperado.

**Diagnóstico:** Mirar el log:
```
[ERROR] 2026-05-20T... | phone=+1809... | type=ValidationError
```

**Solución:** Verificar que n8n envía exactamente:
```json
{
  "current_message": "string",
  "lead_phone": "+18095551234",
  "history": [...],
  "agency_id": "loft_home_rd"
}
```

Si falta algún campo o tiene tipo incorrecto, ajustar el workflow de n8n.

---

### 8. El grafo se queda en un nodo

**Síntoma:** El request no termina pero tampoco timeout. Los logs muestran que entró al Agente 1 pero nunca pasa al Agente 2.

**Causa:** Un nodo retornó algo que rompió el state.

**Diagnóstico:** Añadir logging temporal en los nodos:
```python
def agent1_node(state):
    print(f"[AGENT1] Entrando con keys: {list(state.keys())}")
    # ... resto
    print(f"[AGENT1] Saliendo con keys: {list(result.keys())}")
    return result
```

Comparar las keys de entrada y salida. Si faltan campos en la salida → estás olvidando el `{**state, ...}`.

---

### 9. "Permission denied" al ejecutar `modal deploy`

**Síntoma:**
```
PermissionError: [Errno 13] Permission denied
```

**Causas:**
- Estás en una carpeta sin permisos
- Algún archivo está abierto en otro programa (Windows)
- Antivirus bloqueando

**Soluciones:**
- En Windows: cerrar VSCode/editores antes de deploy
- Verificar permisos: `ls -la api/modal_endpoint.py`
- Excluir la carpeta del antivirus

---

### 10. Costo más alto de lo esperado

**Síntoma:** Modal dashboard muestra costos mayores a $0.50/mes con bajo tráfico.

**Causas posibles:**
- `min_containers > 0` cuando no debería
- Requests fallidos que generan retries
- Contenedor que no escala a 0

**Diagnóstico:**
1. Ir a modal.com/apps/anabasis-lead-system
2. Ver "Active containers" — debe ser 0 cuando no hay tráfico
3. Ver "Requests in last 24h" — debe coincidir con tu tráfico real

**Soluciones:**
- Asegurar `min_containers=0` en el decorador
- Configurar `max_containers=3` para limitar paralelismo
- Investigar requests fallidos con `modal app logs`

---

## Patrón de debugging recomendado

Cuando algo falle, en este orden:

1. **`modal app logs anabasis-lead-system --last 50`** — leer los últimos logs
2. **Identificar el patrón** — ¿es un error específico o aleatorio?
3. **Reproducir localmente si es posible** — `python core/runner.py` con datos de prueba
4. **Si no se reproduce en local** — es problema de configuración de Modal (secrets, paths)
5. **Si se reproduce en local** — es problema del código del grafo

---

## Cuándo abrir un issue en GitHub de Modal

Si el problema es del lado de Modal (no tu código), abre un issue en github.com/modal-labs/modal-client incluyendo:

1. El comando exacto que ejecutaste
2. El error completo (no truncado)
3. Tu versión: `modal --version`
4. Tu OS: Windows/Mac/Linux
5. Si funciona en local pero no en Modal: el snippet mínimo reproducible

El soporte de Modal es muy bueno y suelen responder en 24h.

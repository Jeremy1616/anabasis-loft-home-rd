---
name: setup-security
description: Implementa la capa de seguridad del sistema Anabasis — autenticación de endpoint Modal, validación de inputs de leads, protección contra path traversal en config loader, verificación HMAC de webhooks Meta, y manejo seguro de errores. Usar SIEMPRE que el usuario quiera construir, revisar o reforzar la seguridad del sistema, cuando mencione palabras como "seguridad", "validación", "autenticación", "endpoint", "webhook", "Meta firma", "path traversal", "rate limiting", "sanitizar", o cuando esté a punto de exponer cualquier endpoint público o procesar datos de leads externos. También usar antes de cualquier deploy a producción o cuando el usuario diga "vamos a deployar" o "está listo para producción".
---

# Setup Security — Anabasis

Construir la capa de seguridad del sistema. Esta capa va PRIMERO, antes que cualquier otro código del proyecto. Si los agentes existen pero la seguridad no, el sistema es vulnerable y no se puede deployar.

## Las 5 vulnerabilidades que se cierran con este skill

1. **Endpoint público sin autenticación** → cualquiera consume tus tokens
2. **Path traversal en agency_id** → lee archivos arbitrarios del sistema
3. **Sin límites en mensaje/historial** → memoria agotada + costos explosivos
4. **Errores que filtran internos** → atacante mapea el sistema
5. **Webhooks Meta no verificados** → cualquiera simula ser WhatsApp

## Orden de implementación

Construir en este orden. Si saltás pasos, el sistema queda inconsistente.

1. `core/utils/security.py` — funciones de validación y sanitización
2. `core/utils/config_loader.py` — loader con whitelist + path traversal guard
3. Actualizar `api/modal_endpoint.py` — añadir autenticación + sanitización en /run
4. Configurar variables de entorno (`.env` y Modal secrets)
5. Añadir verificación HMAC de Meta en el workflow de n8n
6. Correr tests de seguridad antes de marcar como completo

## Paso 1 — Construir security.py

Leer primero `references/security-patterns.md` para los patrones completos.

El archivo debe exponer estas funciones públicas:
- `verify_request_token(token: str) -> bool` — HMAC contra N8N_SHARED_SECRET
- `sanitize_agency_id(agency_id: str) -> str` — whitelist + regex
- `sanitize_phone(phone: str) -> str` — regex `^\+\d{7,15}$`
- `sanitize_payload(payload: dict) -> dict` — orquesta todo
- `safe_error_response(exception, lead_phone) -> dict` — log interno, mensaje genérico afuera

Constantes que van en el módulo:
```python
MAX_MESSAGE_LENGTH = 4000
MAX_HISTORY_TURNS = 20
MAX_HISTORY_CHARS = 40000
ALLOWED_AGENCY_IDS = {"loft_home_rd", "test_agency"}
```

## Paso 2 — Construir config_loader.py

Leer `references/config-loader-pattern.md` para la implementación completa con protección contra path traversal.

Clave del patrón: validar `agency_id` contra whitelist ANTES de tocar el filesystem, y verificar que el path resultante esté dentro del directorio permitido con `os.path.abspath` y `startswith`.

## Paso 3 — Actualizar modal_endpoint.py

En el endpoint `/run` aplicar en este orden exacto:
1. Verificar token `X-Anabasis-Token` → 401 si falla
2. Sanitizar payload completo → 422 si falla
3. Recién ahí ejecutar el grafo

Leer `references/endpoint-security.md` para el código exacto del endpoint protegido.

## Paso 4 — Variables de entorno

Generar valores seguros para los secrets nuevos:

```bash
# Generar N8N_SHARED_SECRET (32 bytes hex)
python -c "import secrets; print(secrets.token_hex(32))"
```

Variables nuevas que se añaden al `.env` y al Modal secret `anabasis-secrets`:
```env
N8N_SHARED_SECRET=<generado_arriba>
META_APP_SECRET=<de_Meta_Developers_Configuracion>
```

## Paso 5 — Verificación HMAC en n8n

Antes del nodo HTTP Request a Modal, añadir un nodo Function que verifique la firma `X-Hub-Signature-256` contra `META_APP_SECRET`. Ver código completo en `references/meta-hmac-verification.md`.

## Paso 6 — Tests de seguridad

Correr el script de validación que verifica TODAS las protecciones:

```bash
python scripts/test_security.py
```

Está en `scripts/test_security.py` dentro de este skill. Ejecuta 12 ataques simulados y todos deben ser bloqueados antes de marcar el skill como completo.

## Reglas de oro al implementar

Estas son las que más se olvidan:

- **Comparar tokens con `hmac.compare_digest`**, nunca con `==` — protección contra timing attacks.
- **El error al exterior es siempre genérico** — "Error interno del sistema". El detalle va a `print()` o logger, nunca al response del cliente.
- **Las constantes de límites van en una variable**, no hardcodeadas en `if len(x) > 4000`. Eso permite ajustarlas sin tocar la lógica.
- **`ALLOWED_AGENCY_IDS` es un `set`**, no una lista. Búsqueda O(1) y semánticamente correcto.
- **Nunca logear el mensaje completo del lead** — puede contener datos sensibles. Solo el teléfono y el hash del mensaje si necesitás trazabilidad.

## Criterio de "skill completo"

El skill está completo cuando:
1. Los 6 pasos están implementados
2. `python scripts/test_security.py` pasa los 12 ataques
3. Un curl al endpoint sin token devuelve 401
4. Un curl al endpoint con payload malicioso devuelve 422
5. Los logs muestran intentos bloqueados con timestamp

Si alguno falla, NO marcar como completo y NO pasar al siguiente skill.

## Patrones que NUNCA usar

```python
# ❌ NUNCA
except Exception as e:
    return {"error": str(e)}             # filtra internos

config_path = f"config/agencies/{agency_id}.json"   # path traversal

if token == os.getenv("SECRET"):         # timing attack vulnerable

# ✅ SIEMPRE
except Exception as e:
    log_internal(e)
    return safe_error_response(e, phone)

if agency_id not in ALLOWED_AGENCY_IDS:
    raise ValueError(...)

if not hmac.compare_digest(token, expected):
    raise HTTPException(401)
```

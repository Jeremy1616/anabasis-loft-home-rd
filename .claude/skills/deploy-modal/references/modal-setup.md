# Modal Setup — Configuración Inicial Completa

Pasos detallados para configurar Modal desde Cuba sin restricciones.

---

## Paso 1 — Crear cuenta en Modal

1. Ir a **modal.com**
2. Clic en **"Get started"**
3. Registrarse con email o GitHub (cualquiera funciona desde Cuba)
4. Verificar email

**NO requiere tarjeta de crédito** para el free tier. Confirmado que funciona desde Cuba sin VPN.

---

## Paso 2 — Instalar Modal CLI

```bash
pip install modal
```

Verificar instalación:
```bash
modal --version
# Esperado: modal 0.63.x o superior
```

Si Python no encuentra el comando `modal`, puede ser un problema de PATH. En Windows verificar que Python Scripts está en el PATH del sistema:

```bash
# Windows PowerShell
$env:Path -split ';' | Select-String python
```

Si no aparece, añadir manualmente:
```
C:\Users\TuUsuario\AppData\Local\Programs\Python\Python311\Scripts
```

---

## Paso 3 — Autenticación

```bash
modal token new
```

Esto abre tu navegador automáticamente. Si no abre:
1. Copia la URL que aparece en la terminal
2. Pégala en el navegador
3. Inicia sesión en Modal
4. Confirma el token

El token queda guardado en:
- Linux/Mac: `~/.modal.toml`
- Windows: `C:\Users\TuUsuario\.modal.toml`

Verificar que funciona:
```bash
modal token current
# Esperado: muestra info del token activo
```

---

## Paso 4 — Crear secret `anabasis-secrets`

Los secrets NO se configuran por CLI — se configuran en el dashboard web.

1. Ir a **modal.com/secrets**
2. Clic en **"Create new secret"**
3. Elegir tipo **"Custom"**
4. Nombre exacto: `anabasis-secrets` (el código espera este nombre)
5. Añadir cada variable como par clave-valor

### Variables del secret

```
OPENAI_API_KEY=sk-proj-...
AIRTABLE_API_KEY=pat...
AIRTABLE_BASE_ID=app...
N8N_SHARED_SECRET=<el hex de 32 bytes de setup-security>
META_APP_SECRET=...
ASESOR_WHATSAPP=+1829XXXXXXX
AGENT2_MODEL=gpt-4o-mini
```

### Generar `N8N_SHARED_SECRET` si aún no existe

```bash
python -c "import secrets; print(secrets.token_hex(32))"
# Output: 64 caracteres hex
```

Copiar este valor y ponerlo en:
1. El secret de Modal (`N8N_SHARED_SECRET`)
2. Las variables de entorno de Railway donde corre n8n

Debe ser **exactamente el mismo string** en ambos lados.

---

## Paso 5 — Verificar acceso al secret

Una vez creado el secret, verificar que tu cuenta puede acceder:

```bash
modal secret list
# Esperado:
# anabasis-secrets    Created 2026-xx-xx    Last used: -
```

Si aparece, el secret está listo para ser referenciado desde el código.

---

## Paso 6 — Estructura mínima del proyecto

Modal espera que tu proyecto tenga esta estructura:

```
G:\Clasifacdor_leads\
├── api/
│   └── modal_endpoint.py         ← entry point
├── core/                          ← todo el código del grafo
│   ├── __init__.py
│   ├── runner.py
│   ├── graph.py
│   ├── state.py
│   ├── agents/
│   └── utils/
├── config/
│   └── agencies/
│       └── test_agency.json
├── prompts/
│   ├── agent1_es.txt
│   ├── agent2_es.txt
│   └── agent3_es.txt
└── requirements.txt
```

Modal "monta" todo el directorio al contenedor cuando deployas. NO necesitas Dockerfile.

---

## Paso 7 — Login para Claude Code (opcional pero recomendado)

Si quieres que Claude Code haga deploys directamente, asegúrate de que la terminal donde corres Claude Code tenga acceso al token de Modal:

```bash
# En la terminal donde abres Claude Code:
modal token current
# Si no muestra el token, ejecutar:
modal token new
```

Una vez autenticado en esa terminal, Claude Code puede ejecutar `modal deploy` por ti.

---

## Verificar todo antes de continuar

Antes de pasar al siguiente paso del skill, confirmar:

- [ ] `modal --version` muestra una versión válida
- [ ] `modal token current` muestra info del token
- [ ] `modal secret list` muestra `anabasis-secrets`
- [ ] El secret tiene todas las variables listadas
- [ ] La estructura del proyecto coincide con lo esperado

Si algo falla, revisar primero los permisos de tu cuenta de Modal en modal.com/settings.

---

## Problemas comunes

**"Token expired"** — El token nunca expira en Modal, pero si cambiaste de cuenta o re-instalaste: ejecutar `modal token new` otra vez.

**"Cannot connect to Modal"** — Verificar que tu conexión a internet funciona. Modal usa el dominio `modal.com` que es accesible desde Cuba sin VPN.

**"Secret not found"** — El nombre debe ser EXACTAMENTE `anabasis-secrets`. Sensible a mayúsculas y guiones.

**"Insufficient permissions"** — Verificar en modal.com/settings/teams que tu usuario tiene rol "Owner" o "Member" en el workspace.

# Anabasis — Sistema IA de Leads Loft Home RD

Sistema multiagente que atiende leads inmobiliarios por WhatsApp 24/7.
Cliente: Loft Home RD (30 asesores, RD, leads en español, presupuesto $60K-$350K USD).

## Stack
LangGraph + Modal + n8n (Railway) + Meta Cloud API + OpenAI + Airtable + AlterEstate CRM + LangSmith (observability)

## Reglas inviolables

### Seguridad
1. NUNCA path traversal — whitelist agency_id antes de tocar filesystem
2. NUNCA exponer `str(e)` al cliente — log interno, mensaje genérico afuera
3. NUNCA omitir `{**state, ...}` en nodos LangGraph — crashea silencioso
4. NUNCA hardcodear datos de Loft Home RD en código — todo va en config JSON
5. NUNCA usar Twilio, Baileys, AWS, GCP, DigitalOcean (OFAC / no oficial)

### Política de deployment (CRÍTICO)
6. NUNCA hacer `git push` ni `modal deploy` sin que el usuario lo pida explícitamente
7. SIEMPRE probar agentes en local con `python scripts/tests.py` antes de cualquier deploy
8. SIEMPRE configurar LangSmith ANTES del primer deploy a producción

### Flujo correcto de testing y deployment
```
1. Construir código en local
2. Probar con tests.py (test_agency ficticia, GPT-4o-mini en los 3 agentes)
3. Probar con LangSmith activado para ver trazas en local
4. Esperar autorización explícita del usuario
5. Solo entonces: git push y modal deploy
```

## Cómo usar este proyecto

Al iniciar CADA sesión:
1. Leer este CLAUDE.md
2. Leer MEMORY.md para entender el estado del proyecto
3. Identificar la tarea solicitada
4. Cargar el skill correspondiente

Cada tarea tiene un skill. Invocá el skill ANTES de codificar:

| Si vas a... | Cargá skill |
|---|---|
| Construir agente 1, 2 o 3 | `build-agent` |
| Implementar capa de seguridad | `setup-security` |
| Definir schema/cliente de Airtable (datos del sistema) | `setup-airtable` |
| Construir base + dashboards/interfaces en Airtable (vía MCP) | `airtable-dashboard` |
| Deployar en Modal | `deploy-modal` |
| Integrar AlterEstate | `integrate-alterestate` |
| Configurar Meta WhatsApp | `setup-whatsapp` |
| Correr tests / evals | `test-system` |
| Configurar/conectar LangSmith por primera vez | `setup-langsmith` |
| Usar LangSmith: leer trazas, calibrar scoring, evals, costos (vía MCP) | `langsmith-ops` |
| Debuggear algo que falla | `systematic-debugging` (externo) |

Si la tarea no encaja en ningún skill, primero preguntar al usuario qué skill crear.

## Sistema de memoria

**`MEMORY.md` es SOLO un índice.** No contiene el detalle de lo que se hizo —
contiene punteros a dónde está ese detalle. Estructura fija de `MEMORY.md`:
1. Estado actual (1-2 líneas: última tarea hecha + próxima acción)
2. Tabla "Dónde mirar según el caso" (qué archivo abrir para cada tema)
3. Lista de skills del proyecto
4. Roadmap compacto (qué falta, en orden)
5. Bloque "Última actualización automática"

**El detalle explícito de lo que ya se hizo va SEPARADO, un archivo por tarea:**
- `sessions/YYYY-MM-DD-tema.md` — qué se construyó/cambió en esa tarea, decisiones,
  bugs resueltos, cómo verificar. Uno por tarea (ver plantilla en `sessions/README.md`).
- `references/<tema>.md` — info estable de referencia (datos del cliente, decisiones
  de arquitectura, schemas). No es trabajo fechado, es referencia consultable.

Regla: cuando se complete una tarea, escribir/actualizar su archivo de detalle en
`sessions/` (o `references/`), y luego SOLO ajustar el índice en `MEMORY.md`
(estado actual + una fila en la tabla + roadmap). Nunca volcar el detalle en `MEMORY.md`.

Al terminar CADA sesión, hacer esto automáticamente y avisar al usuario.

## Referencias on-demand
`@references/architecture.md` — diagrama completo del sistema
`@references/agency-config-schema.md` — estructura del JSON de Loft Home RD
`@references/graph-state.md` — campos del GraphState
`@references/cost-model.md` — costos por lead y presupuesto

## Convenciones de código

- Comentarios explicativos en TODO el código (en español)
- Generar archivo `docs/SYSTEM_GUIDE.md` con explicación del sistema completo
- Type hints en todas las funciones
- Docstrings en funciones públicas
- Nombres de variables en español cuando aplique al dominio

## Restricciones del entorno
- Dev desde Cuba — sin AWS/GCP/DO/Hetzner
- Presupuesto tokens OpenAI: $9 USD para validación
- Plan Claude Pro $20 — ser eficiente con contexto

## Política de actualización del MEMORY.md

Claude Code actualiza `MEMORY.md` automáticamente (sin que el usuario lo pida) cada vez que:
- Termina de crear un archivo de código que funciona
- Completa un paso del orden de construcción del MEMORY
- Resuelve un error que tardó más de 10 minutos
- Toma una decisión de arquitectura importante

La actualización es inmediata — no al final de la sesión.
Esto protege el progreso si la sesión se corta por falta de tokens o electricidad.

Al actualizar (siguiendo el "Sistema de memoria" de arriba):
1. Escribir/actualizar el archivo de detalle de la tarea en `sessions/` o `references/`.
2. En `MEMORY.md` actualizar SOLO: estado actual, la fila correspondiente de la tabla
   de índice, el roadmap, y el bloque "Última actualización automática":
```
## Última actualización automática
Fecha/hora: YYYY-MM-DD HH:MM
Último archivo completado: nombre_del_archivo.py
Próximo paso: descripción breve
```
Nunca volcar el detalle de lo hecho dentro de `MEMORY.md` — ese detalle vive en el
archivo de la tarea.
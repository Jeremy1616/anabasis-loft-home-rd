# Sessions — Historial de Trabajo

Esta carpeta guarda el detalle de cada sesión de trabajo con Claude Code.

## Cómo funciona

Al **final de cada sesión** Claude Code debe:

1. Crear un archivo nuevo aquí con formato `YYYY-MM-DD-tema.md`
2. Documentar lo que se construyó en esa sesión
3. Actualizar `MEMORY.md` en la raíz con el nuevo estado
4. Avisar al usuario que se actualizó el MEMORY

Ejemplo de nombres:
- `2026-05-22-setup-security.md`
- `2026-05-23-build-agent1.md`
- `2026-05-24-fix-cold-start.md`

## Plantilla para cada archivo de sesión

```markdown
# Sesión YYYY-MM-DD — Tema

**Duración aproximada:** X horas
**Tokens Claude Code usados:** ~XXX,XXX
**Tarea principal:** descripción breve

## Lo que se construyó

- Lista de archivos creados o modificados
- Funcionalidades implementadas

## Decisiones tomadas

- Decisión 1: por qué
- Decisión 2: por qué

## Problemas encontrados y resueltos

- Problema X → solución Y

## Pendiente para próxima sesión

- Cosas que quedaron a medias
- Cosas descubiertas que requieren atención

## Comandos importantes ejecutados

```bash
# Comandos relevantes para referencia futura
```

## Tests ejecutados

- Test X → resultado
- Test Y → resultado
```

## Por qué este sistema

**Sin sesiones documentadas:** cada vez que abres Claude Code, él no sabe en qué estabas trabajando, qué se hizo, qué decisiones tomaste. Repite preguntas, repite trabajo, contradice decisiones anteriores.

**Con sesiones documentadas:** Claude Code lee `MEMORY.md` en 5 segundos y sabe exactamente dónde quedó todo. Si necesita más detalle de una sesión específica, lee solo ese archivo (no todos).

## Cuándo Claude Code actualiza automáticamente

Al detectar cualquiera de estas señales, Claude Code DEBE actualizar MEMORY.md y crear archivo de sesión:

- Terminó una tarea grande (ej: completó un skill, deployó algo)
- El usuario dice "ya terminamos", "guardemos", "hasta aquí"
- Han pasado 30+ minutos de trabajo activo
- El usuario va a cerrar la sesión

Si Claude Code no está seguro si guardar, debe preguntar al usuario antes de cerrar.

## Cuándo actualizar manualmente

El usuario puede pedir en cualquier momento:
- "Actualiza el memory"
- "Guarda lo que llevamos"
- "Crea un archivo de sesión para esto"

Y Claude Code debe hacerlo inmediatamente.

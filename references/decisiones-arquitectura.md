# Decisiones de arquitectura tomadas

## Infraestructura

- **Ruta A (Meta Cloud API directa)** elegida sobre Ruta B (BSP) — ahorra $50/mes.
- **n8n como puente** entre WhatsApp y Modal — self-hosted en Railway.
- **Modal en lugar de AWS Lambda** — funciona desde Cuba sin restricciones OFAC.
- **AlterEstate vía n8n, no vía Modal** — si el CRM cae, el sistema principal sigue funcionando.
- **Solo leads calientes a AlterEstate inicialmente** — score ≥ 70.
- **AlterEstate via Zapier (no API directa)** — AlterEstate no tiene API REST publica. El puente es un webhook de Zapier que ejecuta la accion "New Deal". Detalle: [../sessions/2026-05-22-studio-dashboard-alterestate.md](../sessions/2026-05-22-studio-dashboard-alterestate.md)
- **Asignacion a agentes via Round Robin de AlterEstate** — AlterEstate distribuye automaticamente y en secuencia. No construimos logica de asignacion propia.

## Dashboard del cliente (Alexander)

- **Airtable Interfaces, no dashboard custom** — Alexander necesita metricas de negocio (leads/dia, objeciones frecuentes, score, conversion). Airtable ya tiene los datos y sus Interfaces hacen charts sin codigo extra. Un dashboard React seria 2-3 dias de dev para un solo usuario sin beneficio adicional.
- **AlterEstate es para los asesores** — pipeline Kanban, historial de prospectos, seguimiento. No para Alexander.

| Herramienta | Usuario | Para que |
|---|---|---|
| Airtable (Interfaces) | Alexander (dueno) | Ver metricas analiticas del negocio |
| AlterEstate | Asesores (30 agentes) | Gestionar y cerrar prospectos |

## Modelos IA

- Agente 1 (Recepción): GPT-4o Mini, temperatura 0.7
- Agente 2 (Calificación): GPT-4o, temperatura 0.1 (variable `AGENT2_MODEL` permite override)
- Agente 3 (Decisión): GPT-4o Mini, temperatura 0.5
- **Durante desarrollo:** los 3 en GPT-4o Mini para ahorrar tokens.

## Política de deployment

- Construir y probar SIEMPRE en local primero.
- LangSmith activado en local para ver trazas antes de cualquier deploy.
- Solo deployar (git push + modal deploy) cuando el usuario lo pida explícitamente.

## Flujo del grafo (tras el fix de re-prompt)

```
agent1 ─┬─ (data_complete=False) ─→ END        (sigue recopilando datos; n8n reenvía la pregunta)
        └─ (data_complete=True)  ─→ agent2 → agent3 → END
```

Detalle: [../sessions/2026-05-22-fix-reprompt-condicional.md](../sessions/2026-05-22-fix-reprompt-condicional.md)

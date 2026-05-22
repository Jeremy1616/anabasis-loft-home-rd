# Sesion 2026-05-22 — LangGraph Studio + Decisiones Dashboard + AlterEstate

## Que se hizo

### 1. LangGraph Studio configurado y corriendo en local

**Archivos creados:**
- `langgraph.json` — apunta al grafo `APP_GRAPH` en `core/graph.py`
- `pyproject.toml` — declaracion minima del proyecto (requerido por `langgraph dev`)

**Problema resuelto:** el `.env` tenia caracteres UTF-8 (tildes, guiones de caja ─, flechas →)
que Windows leia como cp1252 y causaban `UnicodeDecodeError` en la libreria `dotenv`
de `langgraph-api`. Se reescribieron los comentarios en ASCII puro. Los valores no cambiaron.

**Instalacion:**
```
pip install "langgraph-cli[inmem]"   # version 0.4.26, sin Docker
```

**Para levantar el servidor:**
```
cd g:\Clasifacdor_leads
.venv\Scripts\langgraph.exe dev --no-browser
```

**URL de acceso (mientras el servidor corre):**
```
https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2024
```

**Lo que muestra Studio:**
- Grafo visual: agent1 -> (condicional) -> agent2 -> agent3 -> END
- Panel de inputs para enviar mensajes de prueba
- Estado del GraphState en cada nodo en tiempo real
- Historial de runs

**Nota de performance:** el servidor avisa "Graph import exceeded expected startup time (4.2s)".
Es normal — los agentes importan modelos OpenAI al arrancar. No es un error.

---

### 2. Decision sobre el dashboard de Alexander

**Contexto investigado:** Se evaluo si construir un dashboard custom o usar Airtable.

**Decision tomada: Airtable Interfaces para el dashboard de Alexander.**

Razon: Alexander necesita un dashboard de *visualizacion de metricas de negocio*
(leads por dia, objeciones frecuentes, score promedio, conversion por clasificacion).
Airtable ya tiene los datos, ya esta configurado, y sus Interfaces permiten charts
y bloques de metricas sin codigo adicional. Un dashboard custom (React + charts +
hosting + auth) seria 2-3 dias de dev para un solo usuario.

**Lo que NO es el dashboard de Airtable:** no es para que los agentes gestionen leads.
Eso lo hace AlterEstate (el CRM que ya usan).

**Division de responsabilidades:**
| Herramienta | Para que |
|---|---|
| Airtable | Metricas de negocio para Alexander (dashboard analitico) |
| AlterEstate | Pipeline de ventas, seguimiento, historial por prospecto (para los asesores) |

---

### 3. AlterEstate — Investigacion de capacidades

**Asignacion automatica de leads a agentes: SI, tiene Round Robin nativo.**

AlterEstate distribuye leads equitativamente entre asesores en secuencia automatica.
El feature se llama "Leads Round Robin". No requiere configuracion manual por lead.

**API de AlterEstate:** NO tiene API REST publica documentada.
La integracion se hace via **Zapier** (actua como puente).

**Campos disponibles en la accion "New Deal" de Zapier:**
- Nombre completo, email, telefono, notas
- Canal/origen del lead
- Tipo de operacion (compra, alquiler, etc.)
- Codigo de propiedad de interes
- Seleccion de Round Robin
- Asignacion a agente especifico (alternativa al Round Robin)

**Clasificacion de leads en AlterEstate:** tiene etapas Kanban personalizables
(prospecto frio, calificado, en visita, en negociacion, cerrado). Podemos mapear
nuestra clasificacion (caliente/tibio/frio) a estas etapas al crear el deal.
Pendiente confirmar si el campo "stage" esta disponible en el Zapier action —
requiere acceso a la cuenta de AlterEstate del cliente.

**Trigger disponible:** "New Lead on Round Robin" — se dispara cuando AlterEstate
asigna un lead. Util si en el futuro queremos notificar al asesor por WhatsApp.

---

### 4. Flujo de integracion definido (cuando lleguen las credenciales)

```
Lead envia mensaje WhatsApp
    |
n8n recibe (Meta Cloud API)
    |
Modal / LangGraph clasifica el lead
    |
    +-- Guarda en Airtable (metricas + historial para Alexander)
    |
    +-- Si score >= 70 (caliente): POST webhook Zapier
            |
            Zapier ejecuta "New Deal" en AlterEstate
                    |
                    AlterEstate asigna por Round Robin al siguiente asesor disponible
```

**Lo que falta para implementar la integracion con AlterEstate:**
- API key / acceso Zapier del cliente (Alexander)
- Confirmar campos disponibles en "New Deal" (especialmente stage/clasificacion)
- Definir si se usa Round Robin o asignacion directa por zona/especialidad

**Pendiente del cliente:** credenciales AlterEstate + decision sobre criterio de asignacion
(Round Robin equitativo vs por zona/tipo de propiedad).

---

## Como verificar que Studio funciona

1. Correr `.venv\Scripts\langgraph.exe dev --no-browser` desde la raiz del proyecto
2. Abrir `https://smith.langchain.com/studio/?baseUrl=http://127.0.0.1:2024`
3. Seleccionar grafo "anabasis" en el panel izquierdo
4. Enviar un mensaje de prueba con el payload minimo:
```json
{
  "current_message": "Hola, busco apartamento",
  "lead_phone": "+18091234567",
  "messages": [],
  "agency_id": "loft_home_rd"
}
```
5. Ver como fluye por agent1 y se detiene esperando mas datos (data_complete=False)

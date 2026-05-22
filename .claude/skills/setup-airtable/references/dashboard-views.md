# Dashboard Views — Configuración de Vistas en Airtable

Las vistas del dashboard son lo que Alexander Lantigua va a ver cuando abra Airtable. Es el "producto visible" del cliente.

Estas vistas se crean manualmente en la UI de Airtable porque la API de creación de vistas es muy limitada (no permite configurar Kanban con todos los detalles).

---

## Vista 1: Pipeline (Kanban) — la principal

**Tipo:** Kanban
**Tabla:** Leads
**Propósito:** Alexander ve sus leads como tarjetas agrupadas por estado

### Configuración paso a paso

1. En la tabla Leads, clic en **"Create view"** (esquina inferior izquierda)
2. Seleccionar **"Kanban"**
3. Nombre de la vista: `Pipeline`
4. Configurar agrupación:
   - **Stack by:** `classification`
   - **Sort by:** `score` (descendente)
5. Configurar tarjetas:
   - **Card front shows:** `name` o `whatsapp_number` si no hay nombre
   - **Card includes:**
     - `score` (número grande)
     - `zone` (ubicación)
     - `budget_usd` (formato moneda USD)
     - `purchase_timeframe`
     - `last_interaction` (relativo: "hace 2 horas")
6. **Color coding:**
   - Las tarjetas heredan el color de `classification`
   - Rojo = caliente, amarillo = tibio, azul = frío

### Filtros recomendados (Alexander los activa/desactiva)

- **Solo hoy:** `IS_SAME({last_interaction}, TODAY(), 'day')`
- **Sin contactar:** `{asesor_notified} = FALSE()`
- **Score > 50:** `{score} > 50`

---

## Vista 2: Calientes Hoy (Grid filtrada)

**Tipo:** Grid
**Tabla:** Leads
**Propósito:** Lista priorizada de leads urgentes del día

### Configuración

1. Crear vista Grid llamada `🔥 Calientes Hoy`
2. **Filtros (AND):**
   - `{classification} = '🔴 Caliente'`
   - `IS_SAME({last_interaction}, TODAY(), 'day')`
3. **Sort:**
   - `score` descendente (los más calientes arriba)
   - `last_interaction` descendente (los más recientes primero)
4. **Campos visibles (en este orden):**
   - `whatsapp_number`
   - `name`
   - `score`
   - `zone`
   - `budget_usd`
   - `purchase_timeframe`
   - `last_interaction`
   - `asesor_notified`
   - `asesor_summary`
5. **Ocultar el resto** de campos para no saturar la vista

### Color condicional

Botón derecho en `score` → "Color this field" → Conditional:
- `{score} >= 85` → rojo intenso
- `{score} >= 70` → naranja
- `{score} >= 60` → amarillo

---

## Vista 3: Mis Leads (para V2, configurar vacía ahora)

**Tipo:** Grid
**Tabla:** Leads
**Propósito:** En V2 cuando se asignen leads, cada asesor ve los suyos

### Configuración

1. Crear vista Grid llamada `Mis Leads`
2. **Filtro:** `{asesor_asignado} = USERNAME()`
3. Por ahora aparecerá vacía porque no se asignan leads en el MVP
4. Documentar en el README del proyecto que esta vista es para V2

---

## Vista 4: Todos los Leads (Grid completa)

**Tipo:** Grid (la default)
**Tabla:** Leads
**Propósito:** Vista de referencia con todos los campos

### Configuración

1. Renombrar la vista default a `All Leads`
2. **Sort:** `last_interaction` descendente
3. **Sin filtros** — muestra todo
4. **Todos los campos visibles**

Esta es la vista de "backup" — si Alexander necesita ver algo específico que las otras vistas filtran, va a esta.

---

## Vista 5: Pendientes Outcome (para sistema de aprendizaje)

**Tipo:** Grid
**Tabla:** Leads
**Propósito:** Leads cerrados que necesitan marcar outcome — esencial para el aprendizaje futuro

### Configuración

1. Crear vista Grid llamada `✏️ Marcar Outcome`
2. **Filtros (AND):**
   - `{status} = 'Cerrado'` OR `{status} = 'Perdido'`
   - `{outcome} = 'pendiente'`
3. **Sort:** `last_interaction` descendente
4. **Campos visibles:**
   - `name`, `whatsapp_number`, `score`, `classification`, `status`, `outcome`, `asesor_summary`

Alexander entra a esta vista una vez por semana y marca el outcome de cada lead. Es la única tarea manual que necesita hacer regularmente.

---

## Vista 6: Métricas (para ti, no para el cliente)

**Tipo:** Grid
**Tabla:** Leads
**Propósito:** Verificar que el sistema está funcionando bien

### Configuración

1. Crear vista Grid llamada `📊 Métricas`
2. **Sin filtros** pero agrupar por:
   - `classification`
   - Luego por `outcome`
3. **Sort:** ninguno especial
4. Solo campos: `score`, `classification`, `outcome`, `last_interaction`

Esta vista te permite ver de un vistazo cuántos leads calientes terminaron comprando. Es la base del feedback loop futuro.

---

## Dashboard alternativo con widgets (Pro feature)

Si en el futuro el cliente paga el plan Pro de Airtable ($24/mes), se puede agregar un **Dashboard** con widgets:

- **Widget 1 — Leads Calientes Hoy** (Record list)
- **Widget 2 — Score Promedio** (Summary number)
- **Widget 3 — Distribución por Clasificación** (Pie chart)
- **Widget 4 — Leads por Día** (Line chart, últimos 14 días)
- **Widget 5 — Tasa de Conversión** (Number, % de outcome=compró)

Documentar estos widgets como "disponibles cuando se haga upgrade" en la propuesta al cliente.

---

## Permisos por usuario

Cuando Loft Home RD tenga sus 30 asesores en el sistema (V2):

- **Owner (Alexander):** acceso completo
- **Editor:** asesores que pueden marcar outcome y status
- **Commenter:** asesores junior que solo ven leads asignados
- **Read-only:** sólo lectura para auditoría externa

Por ahora en el MVP solo Alexander y tú tienen acceso.

---

## Cómo demostrar el dashboard al cliente

Cuando hagas la demo:

1. Empieza por la vista **Pipeline (Kanban)** — visualmente impactante
2. Muestra cómo arrastrar tarjetas cambia el `status`
3. Pasa a **Calientes Hoy** — explica que esto es lo que ven al empezar el día
4. Muestra **Marcar Outcome** — esto es lo único manual que tienen que hacer
5. Termina con un caso real: "Este lead llegó a las 11pm, fue calificado caliente, y mañana al abrir esto ya tienes su info lista para llamar"

El cliente debe sentir que: cualquier persona del equipo puede entender esto sin entrenamiento.

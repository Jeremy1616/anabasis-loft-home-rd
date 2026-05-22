# Field Mapping — Grafo LangGraph → AlterEstate

Mapeo detallado de cada campo del output del grafo a su equivalente en AlterEstate.

**IMPORTANTE:** Los nombres exactos de campos en AlterEstate son **estimados** basados en patrones estándar de CRMs inmobiliarios. Cuando AlterEstate confirme su schema oficial, actualizar este documento.

---

## Tabla maestra de mapping

| Origen (Grafo) | Destino (AlterEstate) | Tipo | Notas |
|---|---|---|---|
| `lead_phone` | `phone` | string | Formato +18095551234, sin guiones |
| `lead_data.name` | `name` | string | "Lead WhatsApp" si Agente 1 no capturó nombre |
| `lead_data.email` | `email` | string | Solo si el lead lo proporcionó |
| `lead_data.property_type` | `interested_in` | string | apartamento/villa/etc |
| `lead_data.zone` | `preferred_zone` | string | Piantini, Naco, etc |
| `lead_data.budget_usd` | `budget` | integer | Monto exacto |
| `lead_data.budget_usd - 20000` | `budget_min` | integer | Rango inferior (-$20K) |
| `lead_data.budget_usd + 20000` | `budget_max` | integer | Rango superior (+$20K) |
| `lead_data.purchase_timeframe` | `urgency` | string | Inmediato / 1-3 meses / etc |
| `advisor_summary` | `notes` | text | Resumen completo del Agente 3 |
| `"WhatsApp IA - Anabasis"` | `source` | string | Literal, identifica origen |

---

## Campos custom propuestos (depende de plan AlterEstate)

Algunos planes de CRM soportan campos personalizados. Si Loft Home RD tiene este feature:

| Campo Grafo | Campo Custom AlterEstate | Tipo |
|---|---|---|
| `qualification.score` | `ai_score` | integer (0-100) |
| `qualification.classification` | `ai_classification` | enum: caliente / tibio / frio |
| `qualification.urgency_level` | `ai_urgency_level` | enum: alta / media / baja |
| `True` (literal) | `ai_qualified` | boolean |
| `qualification.buying_signals[:3]` | `ai_buying_signals` | string (concatenado) |
| `qualification.objections[:2]` | `ai_objections` | string (concatenado) |
| `score_breakdown_json` | `ai_score_breakdown` | JSON string |

Confirmar con AlterEstate cuáles soporta. Si no soporta custom fields, todos estos van al campo `notes` concatenados.

---

## Estructura del campo `notes` (cuando no hay custom fields)

Si AlterEstate solo permite `notes` como texto libre, usar este formato consistente:

```
SCORE: 78/100 | CLASIFICACIÓN: 🔴 CALIENTE | URGENCIA: ALTA

DATOS DEL LEAD:
- Tipo: Apartamento
- Zona: Piantini
- Presupuesto: USD $150,000
- Plazo: Inmediato (1-3 meses)

SEÑALES DE COMPRA:
- Pre-aprobación bancaria confirmada
- Cambio de trabajo, mudanza necesaria

OBJECIONES DETECTADAS:
- Preocupación por zona ruidosa

RESUMEN DEL ANÁLISIS:
Lead muy calificado, alta intención de compra. Recomendar
contactar dentro de las próximas 24 horas.

---
Generado automáticamente por Sistema Anabasis
ID interno: phone_hash_abc12345
Fecha: 2026-05-20 10:30 AST
```

Esto es legible para el asesor humano sin necesitar campos custom.

---

## Ejemplo real de payload

### Lead caliente

```json
{
  "name": "Juan Pérez",
  "phone": "+18095551234",
  "email": null,
  "source": "WhatsApp IA - Anabasis",
  "interested_in": "apartamento",
  "preferred_zone": "Piantini",
  "budget_min": 130000,
  "budget_max": 170000,
  "budget": 150000,
  "urgency": "Inmediato",
  "notes": "🔴 LEAD CALIENTE | Score: 78/100\n\n📱 Número: +18095551234\n🏠 Busca: apartamento en Piantini\n💰 Presupuesto: USD 150,000\n⏰ Plazo: Inmediato\n\n⚡ Señales: pre-aprobación bancaria, urgencia por trabajo\n⚠️ Objeciones: ninguna destacable\n\n📝 Notas: Lead muy calificado, contactar en próximas 24h",
  "custom_fields": {
    "ai_score": 78,
    "ai_classification": "caliente",
    "ai_qualified": true,
    "ai_urgency_level": "alta",
    "buying_signals": "pre-aprobación bancaria, urgencia por trabajo"
  }
}
```

### Lead tibio (datos parciales)

```json
{
  "name": "Lead WhatsApp",
  "phone": "+18095555678",
  "source": "WhatsApp IA - Anabasis",
  "interested_in": "villa",
  "preferred_zone": null,
  "budget_min": null,
  "budget_max": null,
  "urgency": null,
  "notes": "🟡 LEAD TIBIO | Score: 52/100\n\n📱 Número: +18095555678\n🏠 Busca: villa (zona no especificada)\n💰 Presupuesto: no mencionado\n⏰ Plazo: no especificado\n\n📝 Notas: Lead expresó interés general pero sin urgencia ni detalles específicos. Programa de nurturing recomendado.",
  "custom_fields": {
    "ai_score": 52,
    "ai_classification": "tibio",
    "ai_qualified": true,
    "ai_urgency_level": "media"
  }
}
```

### Lead frío (NO se envía a AlterEstate)

Por diseño, leads con score < 40 no se crean en AlterEstate para no inundarlo. Si Loft Home RD quiere todos, bajar el umbral en `MIN_SCORE_FOR_CRM`.

---

## Casos especiales del mapping

### Cuando el lead NO dio su nombre

El Agente 1 puede no haber capturado el nombre. En ese caso:
- `name` en AlterEstate: `"Lead WhatsApp"` o `"Lead +18095551234"`
- Esto da contexto al asesor cuando lo ve en el dashboard

### Cuando el lead da presupuesto en pesos dominicanos

El Agente 1 detecta esto y convierte mentalmente a USD. El payload a AlterEstate siempre va en USD. Si el lead dijo "RD$ 9 millones":
- `budget_usd` en lead_data: `150000` (ya convertido por Agente 1)
- `budget` en AlterEstate: `150000`

### Cuando el lead menciona varios tipos de propiedad

Si dijo "busco apartamento o villa", el Agente 1 toma el primero mencionado. Si quieres registrar ambas opciones:
- `interested_in` en AlterEstate: el primero (apartamento)
- En `notes` incluir: "También consideró: villa"

### Cuando la zona NO está en el catálogo

Si el lead pide algo en Gazcue (no está en el catálogo de Loft Home RD), igual se manda:
- `preferred_zone` en AlterEstate: "Gazcue"
- En `notes`: "Zona fuera del catálogo principal"

El asesor decide qué hacer. NO descartar leads solo porque pidan zonas que no manejas.

---

## Validación del mapping

Una vez que AlterEstate confirme su schema oficial, hacer un test exhaustivo:

```python
# scripts/test_mapping.py
from core.integrations.alterestate import _map_to_alterestate_format

casos_test = [
    {
        "nombre": "Lead caliente completo",
        "input": {...},  # output completo del grafo
        "expected_keys": ["name", "phone", "budget", "urgency", "notes"]
    },
    {
        "nombre": "Lead sin nombre ni email",
        "input": {...},
        "expected_keys": ["name", "phone"]
    },
    # etc
]

for caso in casos_test:
    payload = _map_to_alterestate_format(caso["input"])
    for key in caso["expected_keys"]:
        assert key in payload, f"Falta {key} en {caso['nombre']}"
```

---

## Cuando AlterEstate añada un campo nuevo

Si en el futuro AlterEstate añade un campo nuevo (ej: `lead_quality_score`), actualizar:
1. Añadir el campo en `_map_to_alterestate_format`
2. Añadir entrada en esta tabla maestra
3. Probar con un lead real
4. Documentar en este archivo

NO añadir el campo en código sin documentarlo aquí — futuros mantenedores se confundirán.

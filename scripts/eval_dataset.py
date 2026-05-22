"""
scripts/eval_dataset.py

Crea/actualiza el dataset dorado de calificación de leads en LangSmith.
Cada ejemplo = un lead con datos COMPLETOS (para que llegue a Agent2) + la banda
de clasificación que un humano daría. Incluye casos límite a propósito.

Input de cada ejemplo:
    {"lead_data": {...4 campos...}, "messages": [conversación breve]}
Output esperado:
    {"clasificacion_esperada": "caliente" | "tibio" | "frio"}

Uso:
    python scripts/eval_dataset.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from langsmith import Client

DATASET = "anabasis-leads-calificacion-v1"


def _u(text):
    """Un mensaje del lead (envoltorio corto para construir el historial)."""
    return [{"role": "user", "content": text}]


# (nombre, lead_data, mensajes, clasificacion_esperada)
EJEMPLOS = [
    ("caliente_trabajo",
     {"property_type": "apartamento", "zone": "Naco", "budget_usd": 160000, "purchase_timeframe": "1-3 meses"},
     _u("Quiero un apartamento en Naco, tengo $160 mil USD y me mudo en 2 meses por trabajo, urgente"),
     "caliente"),

    ("caliente_vendio_casa",
     {"property_type": "villa", "zone": "Bella Vista", "budget_usd": 320000, "purchase_timeframe": "Inmediato"},
     _u("Busco villa en Bella Vista, 320 mil dólares, ya vendí mi casa y quiero cerrar este trimestre"),
     "caliente"),

    ("caliente_dinero_listo",
     {"property_type": "apartamento", "zone": "Piantini", "budget_usd": 200000, "purchase_timeframe": "Inmediato"},
     _u("Apartamento en Piantini, 200k, tengo el dinero listo y quiero ver esta semana"),
     "caliente"),

    ("caliente_inversionista",
     {"property_type": "apartamento", "zone": "La Esperilla", "budget_usd": 250000, "purchase_timeframe": "Inmediato"},
     _u("Busco 2 apartamentos para alquilar en La Esperilla, tengo el capital y quiero cerrar este mes"),
     "caliente"),

    ("caliente_rico_fuera_rango",
     {"property_type": "villa", "zone": "Piantini", "budget_usd": 800000, "purchase_timeframe": "1-3 meses"},
     _u("Villa de lujo en Piantini, el presupuesto no es problema hasta 800 mil, me mudo el mes que viene"),
     "caliente"),

    ("caliente_pesos_escuela",
     {"property_type": "casa", "zone": "Los Prados", "budget_usd": 200000, "purchase_timeframe": "1-3 meses"},
     _u("Casa en Los Prados, RD$12 millones, necesito mudarme antes de diciembre por la escuela de los niños"),
     "caliente"),

    ("tibio_quizas_proximo_anio",
     {"property_type": "apartamento", "zone": "Piantini", "budget_usd": 180000, "purchase_timeframe": "+6 meses"},
     _u("Info de apartamentos en Piantini, unos 180k, tal vez el año que viene si encuentro algo que me guste"),
     "tibio"),

    ("tibio_comparando",
     {"property_type": "apartamento", "zone": "Naco", "budget_usd": 120000, "purchase_timeframe": "3-6 meses"},
     _u("Apartamento en Naco como 120k, estoy comparando opciones, en unos meses decido"),
     "tibio"),

    ("tibio_villa_sin_apuro",
     {"property_type": "villa", "zone": "Punta Cana", "budget_usd": 300000, "purchase_timeframe": "3-6 meses"},
     _u("Me interesa una villa en Punta Cana de unos 300 mil, sin apuro pero es algo que sí quiero hacer"),
     "tibio"),

    ("frio_solo_mirando",
     {"property_type": "apartamento", "zone": "Bella Vista", "budget_usd": 55000, "purchase_timeframe": "+6 meses"},
     _u("El más económico posible por Bella Vista, como 55 mil, no tengo apuro, solo estoy mirando qué hay"),
     "frio"),

    ("frio_vago_terreno",
     {"property_type": "terreno", "zone": "Bella Vista", "budget_usd": 40000, "purchase_timeframe": "+6 meses"},
     _u("Solo viendo opciones de terreno baratos, unos 40 mil, no sé todavía si voy a comprar"),
     "frio"),

    ("frio_lo_mas_barato",
     {"property_type": "apartamento", "zone": "La Esperilla", "budget_usd": 45000, "purchase_timeframe": "+6 meses"},
     _u("Lo más barato que tengan, como 45 mil, no tengo plazo, capaz más adelante"),
     "frio"),

    # ── Casos límite añadidos (v1 ampliado) ──────────────────────────────────
    # Capacidad (efectivo) PERO sin urgencia → TIBIO (regla del usuario: dinero pero
    # no compra ahora = guardar para seguimiento). Tener el dinero NO es presión de tiempo.
    ("tibio_capacidad_sin_apuro",
     {"property_type": "apartamento", "zone": "Naco", "budget_usd": 220000, "purchase_timeframe": "3-6 meses"},
     _u("Ya vendí mi apartamento y tengo el efectivo en mano; no corro, pero en unos meses compro seguro"),
     "tibio"),

    ("caliente_deadline_boda",
     {"property_type": "apartamento", "zone": "Piantini", "budget_usd": 175000, "purchase_timeframe": "1-3 meses"},
     _u("Me caso en marzo y necesitamos el apartamento listo antes, ya tenemos el dinero"),
     "caliente"),

    ("caliente_urgencia_familiar",
     {"property_type": "casa", "zone": "Los Cacicazgos", "budget_usd": 190000, "purchase_timeframe": "Inmediato"},
     _u("Mi familia crece y necesito mudarme cuanto antes, tengo aprobado el préstamo"),
     "caliente"),

    ("caliente_inversionista_rapido",
     {"property_type": "local comercial", "zone": "La Esperilla", "budget_usd": 300000, "purchase_timeframe": "Inmediato"},
     _u("Quiero 2 locales para renta, capital disponible, cierro cuanto antes"),
     "caliente"),

    # Mucho presupuesto pero SIN urgencia ni señal fuerte → tibio (regla de negocio del usuario)
    ("tibio_alto_presupuesto_sin_apuro",
     {"property_type": "villa", "zone": "Naco", "budget_usd": 400000, "purchase_timeframe": "+6 meses"},
     _u("Tengo buen presupuesto, hasta 400 mil, pero sin prisa, compro cuando aparezca lo ideal"),
     "tibio"),

    ("tibio_financiamiento_pendiente",
     {"property_type": "apartamento", "zone": "Bella Vista", "budget_usd": 140000, "purchase_timeframe": "3-6 meses"},
     _u("Me interesa pero primero a ver si el banco me aprueba el préstamo, en unos meses veo"),
     "tibio"),

    ("tibio_decidido_pero_lejano",
     {"property_type": "villa", "zone": "Punta Cana", "budget_usd": 350000, "purchase_timeframe": "3-6 meses"},
     _u("Definitivamente voy a comprar una villa, pero con calma, en unos meses"),
     "tibio"),

    ("frio_solo_precios",
     {"property_type": "apartamento", "zone": "Naco", "budget_usd": 60000, "purchase_timeframe": "+6 meses"},
     _u("Solo quiero saber precios por curiosidad, no estoy comprando ahora"),
     "frio"),

    ("frio_presupuesto_bajo_curioso",
     {"property_type": "terreno", "zone": "Bella Vista", "budget_usd": 30000, "purchase_timeframe": "+6 meses"},
     _u("Viendo nomás qué hay de terrenos baratos, sin compromiso"),
     "frio"),

    ("frio_sin_intencion",
     {"property_type": "apartamento", "zone": "Piantini", "budget_usd": 35000, "purchase_timeframe": "+6 meses"},
     _u("Ni idea si voy a comprar, lo que se pueda, no tengo plazo"),
     "frio"),
]


def main():
    client = Client()  # usa LANGCHAIN_API_KEY / LANGCHAIN_ENDPOINT del .env

    if client.has_dataset(dataset_name=DATASET):
        ds = client.read_dataset(dataset_name=DATASET)
        # limpiar ejemplos viejos para una corrida reproducible
        viejos = list(client.list_examples(dataset_id=ds.id))
        if viejos:
            client.delete_examples(example_ids=[e.id for e in viejos])
        print(f"Dataset '{DATASET}' ya existía: {len(viejos)} ejemplos viejos borrados.")
    else:
        ds = client.create_dataset(
            dataset_name=DATASET,
            description="Leads ficticios con clasificacion esperada (Anabasis Agent2)",
        )
        print(f"Dataset '{DATASET}' creado.")

    client.create_examples(
        dataset_id=ds.id,
        inputs=[{"lead_data": ld, "messages": msgs} for _n, ld, msgs, _c in EJEMPLOS],
        outputs=[{"clasificacion_esperada": c} for _n, _ld, _m, c in EJEMPLOS],
        metadata=[{"nombre": n} for n, _ld, _m, _c in EJEMPLOS],
    )
    print(f"Cargados {len(EJEMPLOS)} ejemplos en '{DATASET}'.")


if __name__ == "__main__":
    main()

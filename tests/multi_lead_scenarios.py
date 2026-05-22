"""
tests/multi_lead_scenarios.py

Corre 7 conversaciones de leads VARIADOS contra el grafo, con round-trip de
lead_data (como hará n8n). Genera trazas en LangSmith y muestra cómo reacciona
el sistema con cada perfil — incluyendo compradores que SÍ quieren comprar.

No tiene asserts: es exploratorio. La medición formal (esperado vs real) la hace
el experimento de eval (scripts/eval_agent2.py).

Uso:
    python tests/multi_lead_scenarios.py
"""

import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()
os.environ.setdefault("AGENT2_MODEL", "gpt-4o-mini")

from core.runner import run_graph


# nombre → (teléfono, expectativa humana, lista de turnos del lead)
LEADS = {
    "1_caliente_todo_de_una": (
        "+18091110001", "caliente",
        ["Hola, quiero comprar un apartamento en Naco, tengo $160 mil USD y necesito mudarme en 2 meses por trabajo"],
    ),
    "2_caliente_serio_multiturno": (
        "+18091110002", "caliente",
        ["buenas, estoy buscando una villa", "en Bella Vista", "presupuesto unos 320 mil dólares",
         "quiero cerrar este trimestre, ya vendí mi casa actual"],
    ),
    "3_tibio_sin_urgencia": (
        "+18091110003", "tibio",
        ["hola, info de apartamentos", "en Piantini", "unos 180k usd",
         "no sé, tal vez el año que viene si encuentro algo que me guste"],
    ),
    "4_frio_curioseando": (
        "+18091110004", "frio",
        ["hola, qué precios manejan", "un apartamento cualquiera, el más económico",
         "por la zona de Bella Vista da igual", "como 55 mil dólares",
         "no tengo apuro, solo estoy mirando qué hay, capaz el otro año o más adelante"],
    ),
    "5_comprador_rico_fuera_de_rango": (
        "+18091110005", "caliente",
        ["necesito una villa de lujo en Piantini", "el presupuesto no es problema, hasta 800 mil dólares",
         "me mudo el mes que viene, vendí una propiedad afuera"],
    ),
    "6_inversionista_decidido": (
        "+18091110006", "caliente",
        ["busco 2 apartamentos para alquilar en La Esperilla", "tengo el capital listo, unos 250 mil por cada uno",
         "quiero cerrar lo antes posible este mes"],
    ),
    "7_esceptico_pesos_zona_no_catalogo": (
        "+18091110007", "caliente",
        ["hola vi un anuncio", "una casa en Los Prados", "mi presupuesto es RD$ 12 millones",
         "ustedes no inflan los precios? he visto cosas más baratas",
         "necesito mudarme antes de diciembre, los niños entran a otra escuela"],
    ),
}


def main():
    print("=" * 80)
    print("7 conversaciones de leads variados (round-trip lead_data) → LangSmith")
    print("=" * 80)

    resumen = []
    gran_total_tokens = 0

    for nombre, (phone, esperado, turnos) in LEADS.items():
        print(f"\n############ LEAD {nombre}  (esperado: {esperado}) ############")
        history, lead_data, tokens = [], {}, 0
        r = None
        for i, msg in enumerate(turnos, 1):
            print(f"  T{i} LEAD : {msg}")
            r = run_graph(current_message=msg, lead_phone=phone, history=history,
                          lead_data=lead_data, agency_id="test_agency")
            tokens += r.get("tokens_used", 0)
            print(f"     SOFÍA: {r.get('reply')}")
            print(f"     [{r.get('action')} | {r.get('classification')} | score={r.get('score')} | {r.get('lead_data')}]")
            history = r.get("updated_history", history)
            lead_data = r.get("lead_data", lead_data)
        gran_total_tokens += tokens
        resumen.append((nombre, esperado, r.get("classification"), r.get("score"),
                        r.get("action"), lead_data.get("data_complete"), tokens))

    print("\n" + "=" * 80)
    print("RESUMEN")
    print(f"{'lead':<38}{'esper.':<10}{'real':<11}{'score':<7}{'action':<22}{'compl':<6}")
    for nombre, esperado, real, score, action, compl, _t in resumen:
        print(f"{nombre:<38}{esperado:<10}{str(real):<11}{str(score):<7}{str(action):<22}{str(compl):<6}")
    print(f"\nTokens totales: {gran_total_tokens}  (~${gran_total_tokens*0.0000004:.4f} USD con mini)")


if __name__ == "__main__":
    main()

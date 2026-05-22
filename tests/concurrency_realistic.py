"""
tests/concurrency_realistic.py

Prueba de carga REALISTA: N leads manteniendo conversaciones EXTENSAS (multi-turno)
al MISMO tiempo, como WhatsApp real en hora pico. Cada lead corre su conversación
turno a turno con round-trip de history + lead_data (igual que n8n). Los leads
corren en paralelo (ThreadPoolExecutor); dentro de cada lead los turnos son secuenciales.

Mide: latencia por turno bajo carga, tiempo total por conversación, errores,
throughput, y CHEQUEO ANTI-CRUCE — cada lead debe terminar con SU propia zona
(si el estado se cruzara entre conversaciones concurrentes, fallaría).

Uso:
    python tests/concurrency_realistic.py [N]      (N leads simultáneos, default 15)
"""

import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

try:
    sys.stdout.reconfigure(encoding="utf-8")
except (AttributeError, ValueError):
    pass

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()
os.environ.setdefault("AGENT2_MODEL", "gpt-4o-mini")  # mini para abaratar el stress test

from core.runner import run_graph

N = int(sys.argv[1]) if len(sys.argv) > 1 else 15

# nombre → (clase_esperada, zona_unica_para_chequeo_anti_cruce, [turnos del lead])
SCRIPTS = {
    "duro_esceptico_pesos": ("caliente", "Los Prados", [
        "hola vi un anuncio de ustedes",
        "una casa en Los Prados",
        "mi presupuesto es como RD$ 12 millones",
        "ustedes no inflan los precios? he visto cosas más baratas",
        "necesito mudarme antes de diciembre por la escuela de los niños",
    ]),
    "comprador_urgente": ("caliente", "Naco", [
        "buenas, quiero comprar",
        "un apartamento en Naco",
        "tengo 160 mil dólares listos",
        "me mudo en 2 meses por un trabajo nuevo, urgente",
    ]),
    "tibio_sin_apuro": ("tibio", "Piantini", [
        "hola, información de propiedades",
        "un apartamento en Piantini",
        "unos 180 mil usd",
        "sin apuro la verdad, tal vez el año que viene",
    ]),
    "frio_curioso": ("frio", "Bella Vista", [
        "qué precios manejan?",
        "algo económico en Bella Vista",
        "como 50 mil dólares",
        "solo estoy mirando, no tengo plazo ni apuro",
    ]),
    "inversionista_decidido": ("caliente", "La Esperilla", [
        "busco para invertir",
        "dos apartamentos en La Esperilla",
        "250 mil cada uno, tengo el capital listo",
        "quiero cerrar este mes",
    ]),
}

NOMBRES = list(SCRIPTS.keys())


def una_conversacion(lead_idx: int) -> dict:
    nombre = NOMBRES[lead_idx % len(NOMBRES)]
    esperado, zona_esperada, turnos = SCRIPTS[nombre]
    phone = f"+1809{lead_idx:07d}"

    history, lead_data, tokens = [], {}, 0
    latencias_turno = []
    t0 = time.perf_counter()
    try:
        r = None
        for msg in turnos:
            tt = time.perf_counter()
            r = run_graph(current_message=msg, lead_phone=phone, history=history,
                          lead_data=lead_data, agency_id="test_agency")
            latencias_turno.append(time.perf_counter() - tt)
            tokens += r.get("tokens_used", 0)
            history = r.get("updated_history", history)
            lead_data = r.get("lead_data", lead_data)
        elapsed = time.perf_counter() - t0
        zona_final = (lead_data.get("zone") or "")
        # chequeo anti-cruce: la zona final debe ser la del propio script
        identidad_ok = zona_esperada.lower() in zona_final.lower()
        return {"idx": lead_idx, "nombre": nombre, "ok": True, "elapsed": elapsed,
                "turnos": len(turnos), "lat_turno": latencias_turno,
                "class": r.get("classification"), "esperado": esperado,
                "zona_final": zona_final, "identidad_ok": identidad_ok,
                "tokens": tokens, "error": None}
    except Exception as e:
        return {"idx": lead_idx, "nombre": nombre, "ok": False, "elapsed": time.perf_counter() - t0,
                "turnos": len(turnos), "lat_turno": latencias_turno, "class": None,
                "esperado": esperado, "zona_final": "", "identidad_ok": False,
                "tokens": tokens, "error": f"{type(e).__name__}: {e}"}


def main():
    print("=" * 78)
    print(f"Concurrencia REALISTA: {N} leads multi-turno simultáneos (WhatsApp hora pico)")
    print(f"Modelo Agent2: {os.getenv('AGENT2_MODEL')}")
    print("=" * 78)

    wall0 = time.perf_counter()
    res = []
    with ThreadPoolExecutor(max_workers=N) as pool:
        futuros = [pool.submit(una_conversacion, i) for i in range(N)]
        for fut in as_completed(futuros):
            r = fut.result()
            res.append(r)
            est = "OK " if r["ok"] else "ERR"
            cruce = "" if r["identidad_ok"] else "  ⚠️CRUCE"
            print(f"  [{est}] lead {r['idx']:>2} {r['nombre']:<24} {r['elapsed']:5.1f}s "
                  f"{r['turnos']}t  class={str(r['class']):<10} zona={r['zona_final']:<14}{cruce}"
                  f"{('  ' + r['error']) if r['error'] else ''}")
    wall = time.perf_counter() - wall0

    oks = [r for r in res if r["ok"]]
    errs = [r for r in res if not r["ok"]]
    todas_lat = [l for r in res for l in r["lat_turno"]]
    todas_lat.sort()
    total_turnos = sum(r["turnos"] for r in res)
    total_tokens = sum(r["tokens"] for r in res)
    cruces = [r for r in oks if not r["identidad_ok"]]
    p = lambda q: todas_lat[min(int(len(todas_lat) * q), len(todas_lat) - 1)] if todas_lat else 0

    print("\n" + "=" * 78)
    print("RESULTADOS")
    print(f"  Leads simultáneos:        {N}")
    print(f"  Conversaciones OK/ERR:    {len(oks)} / {len(errs)}")
    print(f"  Turnos totales (req LLM): {total_turnos}")
    print(f"  Wall-clock total:         {wall:.1f}s")
    print(f"  Tiempo por conversación:  min {min(r['elapsed'] for r in res):.1f}s / "
          f"max {max(r['elapsed'] for r in res):.1f}s")
    print(f"  Latencia por TURNO:       p50 {p(0.5):.1f}s / p95 {p(0.95):.1f}s / max {todas_lat[-1] if todas_lat else 0:.1f}s")
    print(f"  Throughput:               {total_turnos / wall:.2f} turnos/seg")
    print(f"  Chequeo anti-cruce:       {len(oks) - len(cruces)}/{len(oks)} sin cruce de estado")
    print(f"  Tokens totales:           {total_tokens}  (~${total_tokens*0.0000004:.4f} USD)")
    if errs:
        print("\n  ERRORES:")
        for r in errs:
            print(f"    lead {r['idx']} ({r['nombre']}): {r['error']}")
    if cruces:
        print("\n  ⚠️ CRUCES DE ESTADO DETECTADOS:")
        for r in cruces:
            print(f"    lead {r['idx']} ({r['nombre']}): esperaba zona '{r['zona_final']}'")


if __name__ == "__main__":
    main()

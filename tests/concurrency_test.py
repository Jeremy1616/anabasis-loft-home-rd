"""
tests/concurrency_test.py

Prueba de CARGA: dispara N conversaciones simultáneas contra run_graph para ver
cómo reaccionan el sistema y la API del LLM bajo concurrencia (latencia, errores,
rate limits). Cada request es un lead con datos completos → ejecuta los 3 agentes
(≈3 llamadas al LLM por request), así un burst de N requests = ~3N llamadas en paralelo.

run_graph es síncrono pero las llamadas de red liberan el GIL, así que ThreadPoolExecutor
da concurrencia real.

Uso:
    python tests/concurrency_test.py [N]      (N = nº de conversaciones simultáneas, default 12)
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

N = int(sys.argv[1]) if len(sys.argv) > 1 else 12

# Mensajes con datos completos (un solo turno → corre los 3 agentes)
PLANTILLAS = [
    "Quiero un apartamento en Naco, $160 mil USD, me mudo en 2 meses por trabajo",
    "Busco villa en Bella Vista, 320 mil dólares, ya vendí mi casa, cierro este trimestre",
    "Apartamento en Piantini, unos 180k, tal vez el año que viene",
    "Casa en Los Prados, RD$12 millones, mudarme antes de diciembre por la escuela",
    "Lo más barato en La Esperilla, 45 mil, sin apuro, solo mirando",
]


def una_conversacion(i: int) -> dict:
    msg = PLANTILLAS[i % len(PLANTILLAS)]
    t0 = time.perf_counter()
    try:
        r = run_graph(current_message=msg, lead_phone=f"+1809000{i:04d}",
                      history=[], agency_id="test_agency")
        return {"i": i, "ok": r.get("success", False), "elapsed": time.perf_counter() - t0,
                "class": r.get("classification"), "action": r.get("action"),
                "tokens": r.get("tokens_used", 0), "error": None}
    except Exception as e:
        return {"i": i, "ok": False, "elapsed": time.perf_counter() - t0,
                "class": None, "action": None, "tokens": 0,
                "error": f"{type(e).__name__}: {e}"}


def main():
    print("=" * 70)
    print(f"Prueba de concurrencia: {N} conversaciones simultáneas")
    print(f"Modelo Agent2: {os.getenv('AGENT2_MODEL')}")
    print("=" * 70)

    wall0 = time.perf_counter()
    resultados = []
    with ThreadPoolExecutor(max_workers=N) as pool:
        futuros = [pool.submit(una_conversacion, i) for i in range(N)]
        for fut in as_completed(futuros):
            r = fut.result()
            resultados.append(r)
            estado = "OK " if r["ok"] else "ERR"
            print(f"  [{estado}] req {r['i']:>2}  {r['elapsed']:.2f}s  "
                  f"class={r['class']}  {('ERROR: ' + r['error']) if r['error'] else ''}")
    wall = time.perf_counter() - wall0

    oks = [r for r in resultados if r["ok"]]
    errs = [r for r in resultados if not r["ok"]]
    lat = sorted(r["elapsed"] for r in resultados)
    suma_lat = sum(r["elapsed"] for r in resultados)
    total_tokens = sum(r["tokens"] for r in resultados)

    print("\n" + "=" * 70)
    print("RESULTADOS")
    print(f"  Requests:            {N}")
    print(f"  Éxitos / Errores:    {len(oks)} / {len(errs)}")
    print(f"  Wall-clock total:    {wall:.2f}s")
    print(f"  Latencia min/med/max:{lat[0]:.2f} / {lat[len(lat)//2]:.2f} / {lat[-1]:.2f} s")
    print(f"  Throughput:          {N / wall:.2f} conversaciones/seg")
    print(f"  Speedup concurrencia:{suma_lat / wall:.1f}x  (suma de latencias / wall-clock)")
    print(f"  Tokens totales:      {total_tokens}  (~${total_tokens*0.0000004:.4f} USD)")
    if errs:
        print("\n  ERRORES:")
        for r in errs:
            print(f"    req {r['i']}: {r['error']}")


if __name__ == "__main__":
    main()

"""Evalúa el modelo sobre las boletas de prueba: exactitud por campo y latencia.

Uso: python evaluar.py [--sin-llm]
Guarda el resultado en metricas_modelo_llm.json o metricas_modelo_reglas.json (lo muestra el panel de métricas).
"""
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import ia

norm = lambda s: re.sub(r"[^a-z0-9]", "", str(s).lower())


def comparar(pred, truth):
    ok = total = 0
    fallos = []
    for campo in ("proveedor", "numero", "fecha"):
        total += 1
        if norm(pred.get(campo)) == norm(truth[campo]):
            ok += 1
        else:
            fallos.append(f"{campo}: '{pred.get(campo)}' ≠ '{truth[campo]}'")
    pitems = {norm(i.get("producto")): i for i in pred.get("items", [])}
    for it in truth["items"]:
        p = pitems.get(norm(it["producto"]))
        for campo in ("producto", "cantidad", "precio"):
            total += 1
            if p and norm(p.get(campo)) == norm(it[campo]):
                ok += 1
            else:
                fallos.append(f"{it['producto']}.{campo}: '{p.get(campo) if p else None}' ≠ '{it[campo]}'")
    extra = len(pitems) - len(truth["items"])  # productos inventados (falsos positivos)
    return ok, total, max(extra, 0), fallos


def main(usar_llm=True):
    carpeta = Path(__file__).parent / "datos_prueba"
    ok = total = extras = 0
    tiempos, detalle, motor = [], [], ""
    for img in sorted(carpeta.glob("boleta_*.png")):
        truth = json.loads(img.with_suffix(".json").read_text(encoding="utf-8"))
        t0 = time.perf_counter()
        pred, motor = ia.extraer(img, usar_llm)
        tiempos.append(time.perf_counter() - t0)
        o, t, e, fallos = comparar(pred, truth)
        ok, total, extras = ok + o, total + t, extras + e
        detalle.append({"boleta": img.name, "aciertos": o, "campos": t, "fallos": fallos})
        print(f"{img.name}: {o}/{t}", "; ".join(fallos))
    res = {"fecha": datetime.now().strftime("%Y-%m-%d %H:%M"), "motor": motor, "boletas": len(detalle),
           "campos": total, "aciertos": ok, "exactitud": round(100 * ok / total, 1),
           "productos_inventados": extras, "latencia_promedio_s": round(sum(tiempos) / len(tiempos), 2), "detalle": detalle}
    (Path(__file__).parent / f"metricas_modelo_{'llm' if usar_llm else 'reglas'}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nExactitud: {res['exactitud']}% ({ok}/{total} campos) | inventados: {extras} | latencia: {res['latencia_promedio_s']} s | {motor}")


if __name__ == "__main__":
    main("--sin-llm" not in sys.argv)


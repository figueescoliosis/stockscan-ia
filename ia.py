"""Componente de IA: OCR (RapidOCR, modelo ONNX local) + interpretación con LLM local (LM Studio).

Si LM Studio no está disponible se usa un extractor por reglas, para que la app no se caiga (plan B).
"""
import json
import os
import re
import urllib.request

from rapidocr_onnxruntime import RapidOCR

LM_URL = os.getenv("LM_STUDIO_BASE_URL", "http://localhost:1234/v1")
LM_MODEL = os.getenv("LM_STUDIO_MODEL", "qwen2.5-3b-instruct")
_ocr = RapidOCR()

PROMPT = """Eres un extractor de datos de boletas chilenas. A partir del texto OCR devuelve SOLO un JSON con esta forma:
{"proveedor": str, "numero": str, "fecha": "dd/mm/aaaa", "items": [{"producto": str, "cantidad": int, "precio": int}]}
"precio" es el precio unitario en pesos, sin puntos ni signo $. No inventes productos que no estén en el texto.
Texto OCR:
"""


def ocr(path):
    """Devuelve líneas [(texto, confianza, y)] ordenadas de arriba hacia abajo."""
    result, _ = _ocr(str(path))
    lines = [(t, float(c), box[0][1], box[0][0]) for box, t, c in (result or [])]
    lines.sort(key=lambda l: l[2])
    rows, cur = [], []
    for ln in lines:  # agrupa por renglón (misma altura)
        if cur and abs(ln[2] - cur[0][2]) > 15:
            rows.append(cur)
            cur = []
        cur.append(ln)
    if cur:
        rows.append(cur)
    rows = [sorted(r, key=lambda l: l[3]) for r in rows]  # de izquierda a derecha
    return [(" ".join(l[0] for l in r), min(l[1] for l in r)) for r in rows]


def _num(s):
    return int(re.sub(r"\D", "", s) or 0)


def por_reglas(rows):
    texts = [t for t, _ in rows]
    data = {"proveedor": texts[0].title() if texts else "", "numero": "", "fecha": "", "items": []}
    for t, conf in rows:
        if m := re.search(r"N\D{0,3}?(\d{5,})", t):
            data["numero"] = m.group(1)
        if m := re.search(r"(\d{2}/\d{2}/\d{4})", t):
            data["fecha"] = m.group(1)
        # "Arroz 1 kg   10  $1.200"
        if m := re.match(r"^(.*?[A-Za-zÁÉÍÓÚáéíóúñ].*?)\s+(\d{1,3})\s+\$?\s?([\d\.]{3,})$", t.strip()):
            if not re.search(r"TOTAL|RUT|DESCRIP", m.group(1), re.I):
                data["items"].append({"producto": m.group(1).strip(), "cantidad": int(m.group(2)), "precio": _num(m.group(3)), "confianza": conf})
    return data


def por_llm(rows):
    body = json.dumps({"model": LM_MODEL, "temperature": 0, "messages": [
        {"role": "user", "content": PROMPT + "\n".join(t for t, _ in rows)}]}).encode()
    req = urllib.request.Request(LM_URL + "/chat/completions", body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=float(os.getenv("LM_STUDIO_TIMEOUT", 120))) as r:
        txt = json.load(r)["choices"][0]["message"]["content"]
    data = json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
    # la confianza se toma del OCR de la línea donde aparece el producto
    for it in data.get("items", []):
        it["cantidad"], it["precio"] = _num(str(it.get("cantidad", 0))), _num(str(it.get("precio", 0)))
        it["confianza"] = next((c for t, c in rows if it.get("producto", "")[:5].lower() in t.lower()), 0.5)
    return data


def extraer(path, usar_llm=True):
    """Recibe la imagen y devuelve los datos estructurados. Devuelve (datos, motor_usado)."""
    rows = ocr(path)
    datos, motor = None, "OCR + reglas"
    if usar_llm:
        try:
            datos, motor = por_llm(rows), "OCR + LLM local (" + LM_MODEL + ")"
        except Exception:
            pass  # LM Studio apagado o respuesta inválida, se usan las reglas
    datos = datos or por_reglas(rows)
    # total impreso en la boleta: permite verificar si falta o sobra algún producto
    datos["total_boleta"] = next((_num(m.group(1)) for t, _ in rows if (m := re.search(r"TOTAL\D*([\d\.]{3,})", t, re.I))), None)
    return datos, motor


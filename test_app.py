"""Prueba de humo del flujo completo. Ejecutar: python test_app.py"""
import os
import re
import tempfile
from pathlib import Path

import app as m

m.BASE = Path(tempfile.mkdtemp())  # base de datos temporal
m.init_db()
c = m.app.test_client()

assert c.post("/login", data={"email": "demo@stockscan.cl", "password": "mala"}).status_code == 200  # rechaza clave mala
assert c.post("/login", data={"email": "demo@stockscan.cl", "password": "demo1234"}).status_code == 302

img = Path(__file__).parent / "datos_prueba" / "boleta_01.png"
r = c.post("/escanear", data={"imagen": (img.open("rb"), "b.png"), "motor": "reglas"}, content_type="multipart/form-data")
doc = r.headers["Location"]
html = c.get(doc).get_data(as_text=True)
assert "Aceite 1 L" in html, "la IA no extrajo productos"

form = {k: re.findall(rf'name="{k}"[^>]*value="([^"]*)"', html) for k in ("proveedor", "numero", "fecha", "producto", "cantidad", "precio")}
data = {k: v[0] for k, v in form.items() if k in ("proveedor", "numero", "fecha")} | {"accion": "validar"}
from werkzeug.datastructures import MultiDict
data = MultiDict(list(data.items()) + [(k, v) for k in ("producto", "cantidad", "precio") for v in form[k]])
assert c.post(doc, data=data).headers["Location"].endswith("/inventario")
assert "Aceite 1 L" in c.get("/inventario").get_data(as_text=True)

# el mismo documento otra vez debe detectarse como duplicado
r = c.post("/escanear", data={"imagen": (img.open("rb"), "b.png"), "motor": "reglas"}, content_type="multipart/form-data")
doc2 = r.headers["Location"]
c.post(doc2, data=data)
assert "duplicado" in c.get(doc2).get_data(as_text=True)

assert "Documentos validados" in c.get("/metricas").get_data(as_text=True)
print("OK: login, escaneo, validación, inventario, duplicados y métricas")


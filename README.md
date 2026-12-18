# StockScan IA (MVP)

Aplicación web para pequeños comercios. Lee boletas y facturas de compra con IA y actualiza el inventario después de que el usuario revisa y valida los datos.

Evaluación Sumativa 4, Aplicaciones de Inteligencia Artificial (TI2082), INACAP Los Ángeles.
Integrantes: Raphael Cid y Benjamín Figueroa. Docente: Enso Guidotti.

## Funcionamiento

1. El usuario inicia sesión. Las contraseñas se guardan con hash (werkzeug).
2. En "Escanear" sube una foto JPG o PNG de la boleta.
3. El OCR (RapidOCR, modelos PP-OCR en ONNX que corren en el mismo equipo) lee el texto por línea y entrega la confianza de cada una. Después se extraen proveedor, número, fecha y productos con su cantidad y precio. Se puede elegir entre dos motores:
   - OCR + reglas (por defecto): 96,1 % de exactitud, unos 2 s por documento.
   - OCR + LLM local (Qwen2.5-3B en LM Studio, igual que en el material del curso): 42,7 % de exactitud, unos 25 s por documento. Si LM Studio no responde, la app usa las reglas.
4. El resultado aparece en una tabla editable. Las líneas con confianza menor a 90 % se marcan. El inventario no se modifica hasta que el usuario valida.
5. Al validar se actualiza el stock, se revisa si el documento está duplicado (mismo proveedor y número) y se guarda cuántos campos corrigió el usuario.
6. Las secciones Inventario, Historial y Métricas muestran el stock, los documentos procesados y las métricas calculadas con los datos guardados: tiempo por documento comparado con los 5 min del registro manual, porcentaje de campos corregidos, latencia y exactitud del modelo.

## Instalación (Windows)

Se necesita Python 3.10 a 3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Luego se abre http://127.0.0.1:5000 y se entra con el usuario demo@stockscan.cl / demo1234, o se crea una cuenta. La base `stockscan.db` se crea al iniciar la app.

Para probar se puede subir cualquier boleta de la carpeta `datos_prueba/`.

### Motor LLM local

1. Instalar LM Studio y descargar `qwen2.5-3b-instruct`.
2. Ejecutar `lms server start` y `lms load qwen2.5-3b-instruct`, o activar el servidor desde Developer > Local Server.
3. En "Escanear", elegir "OCR + LLM local". Se pueden cambiar `LM_STUDIO_BASE_URL`, `LM_STUDIO_MODEL` y `LM_STUDIO_TIMEOUT`.

## Evaluación del modelo

```powershell
python gen_boletas.py 20       # crea 20 boletas ficticias con su respuesta correcta en JSON
python evaluar.py --sin-llm    # OCR + reglas, guarda metricas_modelo_reglas.json
python evaluar.py              # OCR + LLM, guarda metricas_modelo_llm.json (necesita LM Studio)
```

Métrica usada: exactitud por campo, es decir, campos correctos dividido por campos esperados (proveedor, número, fecha y, en cada producto, nombre, cantidad y precio). Se midió con 20 boletas, 255 campos en total. El resultado del LLM cambia entre ejecuciones (entre 37 % y 43 %).

| Motor | Exactitud | Productos inventados | Latencia media |
|---|---|---|---|
| OCR + reglas | 96,1 % (245/255) | 0 | ~2 s |
| OCR + LLM local Qwen2.5-3B | 42,7 % (109/255) | 0 | ~25 s (CPU) |

Elegimos OCR + reglas como motor por defecto porque, con boletas en formato de tabla, el LLM pequeño en CPU fue 15 veces más lento y tuvo más errores: confundió cantidades, dejó el "N°" pegado al número y se saltó productos. Lo dejamos disponible para formatos que las reglas no reconocen y para probar más adelante un modelo más grande o multimodal.

### Limitaciones

- El OCR a veces confunde `I` con `1`, junta palabras ("Galletas120g") o lee precios al revés ("066$"). Los casos están en el campo `detalle` de `metricas_modelo_reglas.json`.
- Las reglas esperan el formato "producto cantidad precio" en una misma línea. Para facturas con varias columnas hay que usar el LLM o corregir a mano.
- La confianza que se muestra es la del OCR por línea, no la probabilidad de que la extracción esté bien.
- Las boletas de prueba son generadas. Falta probar con fotos reales (mala luz, papel arrugado).

## Datos y privacidad

Solo se usan boletas ficticias creadas con `gen_boletas.py` o documentos propios sin datos personales. El OCR y el LLM corren en el equipo local, así que las imágenes no se envían a otros servicios. Para publicar la app hay que configurar `SECRET_KEY` y HTTPS.

## Archivos

```
app.py              Flask: rutas, base SQLite, validación, duplicados y métricas
ia.py               OCR (RapidOCR) y extracción (reglas o LLM local)
evaluar.py          Evaluación del modelo con las boletas de prueba
gen_boletas.py      Genera boletas ficticias con su respuesta correcta
templates/ static/  Interfaz, basada en los mockups de la Evaluación Sumativa 3
PLAN_CICLO_VIDA.md  Plan de ciclo de vida (versionado, monitoreo, re-entrenamiento y roles)
```

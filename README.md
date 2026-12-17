# StockScan IA — MVP

Aplicación web para pequeños comercios que **digitaliza boletas y facturas de compra con IA** y actualiza el inventario después de que el usuario valida los datos.

Evaluación Sumativa 4 · Aplicaciones de Inteligencia Artificial (TI2082) · INACAP Los Ángeles
Integrantes: Raphael Cid, Benjamín Figueroa · Docente: Enso Guidotti

## Qué hace

1. **Inicio de sesión**: contraseñas guardadas con hash (werkzeug).
2. **Escanear documento**: el usuario sube una foto JPG o PNG.
3. **IA**: un OCR de deep learning (RapidOCR, modelos PP-OCR en ONNX que corren localmente) lee el texto línea por línea y entrega una confianza por línea. Luego un extractor estructura proveedor, número, fecha y productos (cantidad y precio unitario). Hay dos motores para elegir:
   - **OCR + reglas** (por defecto): 96,1 % de exactitud y unos 2 s por documento.
   - **OCR + LLM local** (Qwen2.5-3B en LM Studio, como en el material del curso): 42,7 % de exactitud y unos 25 s por documento. Si LM Studio no responde, la app pasa automáticamente a reglas.
4. **Resultado de la IA**: tabla editable; las líneas con confianza bajo 90 % aparecen resaltadas. **La IA nunca actualiza el inventario sin validación humana.**
5. **Validar**: actualiza el stock, detecta documentos duplicados (mismo proveedor y número) y guarda los campos que el usuario corrigió.
6. **Inventario, Historial y Métricas**: el panel muestra métricas **reales**: tiempo por documento contra la línea base manual de 5 min, % de campos corregidos, latencia y exactitud del modelo.

## Cómo ejecutar (Windows)

Requisitos: Python 3.10–3.12.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Abre <http://127.0.0.1:5000> e ingresa con el usuario de demostración **demo@stockscan.cl / demo1234**, o crea una cuenta. La base `stockscan.db` se crea sola al iniciar.

Para probar, genera boletas ficticias con `python gen_boletas.py 20` (quedan en `datos_prueba/`) y sube cualquiera.

### Opcional: motor LLM local

1. Instala [LM Studio](https://lmstudio.ai/) y descarga `qwen2.5-3b-instruct`.
2. Ejecuta `lms server start` y `lms load qwen2.5-3b-instruct`, o actívalo desde **Developer > Local Server**.
3. En *Escanear*, elige "OCR + LLM local". Variables opcionales: `LM_STUDIO_BASE_URL`, `LM_STUDIO_MODEL`, `LM_STUDIO_TIMEOUT`.

## Evaluación del modelo

```powershell
python gen_boletas.py 20       # 20 boletas ficticias con su verdad de referencia (JSON)
python evaluar.py --sin-llm    # OCR + reglas  → metricas_modelo_reglas.json
python evaluar.py              # OCR + LLM     → metricas_modelo_llm.json (requiere LM Studio)
python test_app.py             # prueba de humo del flujo completo
```

**Métrica:** exactitud por campo = campos correctos / campos esperados (proveedor, número, fecha y, por producto, nombre, cantidad y precio). Se mide sobre 20 boletas y 255 campos. (El LLM varía entre corridas: 37–43 %.)

| Motor | Exactitud | Productos inventados | Latencia media |
|---|---|---|---|
| OCR + reglas | **96,1 %** (245/255) | 0 | ~2 s |
| OCR + LLM local Qwen2.5-3B | 42,7 % (109/255) | 0 | ~25 s (CPU) |

**Por qué se eligió OCR + reglas como motor por defecto:** con boletas de formato tabular, el LLM pequeño en CPU es 15 veces más lento y se equivoca más (confunde cantidades, deja el prefijo "N°" en el número y omite productos). El LLM queda disponible para formatos que las reglas no cubran, que es la vía para mejorar con un modelo más grande o multimodal.

### Limitaciones conocidas

- Errores del OCR: confunde `I`/`1`, nombres pegados ("Galletas120g") y precios leídos al revés ("066$"). Estos casos se ven en `metricas_modelo_reglas.json`, campo `detalle`.
- Las reglas suponen el formato "producto cantidad precio" en una línea. Otros formatos (facturas con varias columnas) requieren el LLM o una corrección manual.
- La confianza que se muestra es la del OCR por línea, no una probabilidad calibrada de la extracción.
- Los datos de prueba son sintéticos. Falta validar con fotos reales (iluminación, arrugas).

## Datos y privacidad

Se usan solo documentos **ficticios** generados por `gen_boletas.py` o propios anonimizados. El OCR y el LLM corren **en el equipo local**; ninguna imagen se envía a servicios externos. Las contraseñas se guardan con hash. Antes de desplegar se debe configurar `SECRET_KEY` y HTTPS.

## Estructura

```
app.py            Flask: rutas, persistencia SQLite, validación, duplicados, métricas
ia.py             Componente IA: OCR (RapidOCR) + extracción (reglas / LLM local)
evaluar.py        Evaluación del modelo sobre casos de prueba
gen_boletas.py    Generador de boletas ficticias con verdad de referencia
test_app.py       Prueba de humo del flujo completo
templates/ static/  Interfaz (basada en los mockups de la Ev. Sumativa 3)
PLAN_CICLO_VIDA.md  Plan MLOps (versionado, monitoreo, re-entrenamiento, roles)
```


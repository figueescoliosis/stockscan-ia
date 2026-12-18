# Plan de ciclo de vida del modelo, StockScan IA

## 1. Versionado de modelo y datos

- Código y reglas de extracción: se guardan en Git con una etiqueta por versión (por ejemplo `v1.0-reglas`, `v1.1-llm`). Cada documento guarda en la base el motor que lo procesó (columna `motor`), para saber qué versión extrajo cada dato.
- Modelos: las versiones quedan fijas en `requirements.txt` (`rapidocr-onnxruntime==1.4.4`, que incluye los modelos PP-OCR en ONNX) y el nombre del LLM en `LM_STUDIO_MODEL`. Un modelo nuevo solo se usa si mejora el resultado de `evaluar.py`.
- Datos: las boletas de prueba (`datos_prueba/`, imagen y JSON con la respuesta correcta) también se guardan en Git. Las correcciones de los usuarios (diferencia entre `ia_json` y lo validado) sirven para mejorar el modelo; se exportan sin datos personales y con fecha (`dataset_AAAA-MM`).

## 2. Qué se monitorea

| Indicador | De dónde sale | Alerta si |
|---|---|---|
| Porcentaje de campos corregidos por el usuario | `documentos.corregidos / campos` | supera 10 % en el mes |
| Exactitud con las boletas de prueba | `evaluar.py` en cada versión | baja de 90 % |
| Latencia de la IA | `documentos.latencia` | promedio sobre 5 s |
| Líneas con confianza OCR menor a 90 % | `lineas.confianza` | van en aumento |
| Tiempo por documento | panel de métricas | más de 1 min |
| Duplicados y errores de extracción | historial y logs | se revisan cada semana |

## 3. Cuándo se re-entrena o ajusta

- Si el porcentaje de corrección pasa de 10 % durante un mes o la exactitud de prueba baja de 90 %.
- Si aparece un proveedor o formato nuevo que las reglas no reconocen (muchas líneas sin productos detectados).
- Cada tres meses, con las correcciones juntadas en ese periodo.

Primero se ajustan las reglas o el prompt, que es lo más barato. Si no alcanza, se re-entrena el reconocedor del OCR o se cambia a un LLM multimodal más grande. La versión nueva se compara con la actual usando `evaluar.py` y solo se publica si sale mejor. Se guarda la etiqueta anterior para poder volver atrás.

## 4. Despliegue

Por ahora corre en local (Flask y SQLite, con el OCR y el LLM en el mismo equipo, sin mandar datos a terceros). Para producción la idea es un contenedor Docker en un VPS con HTTPS, `SECRET_KEY` propia, PostgreSQL y respaldo diario, y que `evaluar.py` se ejecute en GitHub Actions antes de cada despliegue.

## 5. Roles técnicos

- Ingeniero de datos: junta las correcciones, les quita los datos personales y mantiene el dataset versionado.
- Ingeniero ML: evalúa modelos, ajusta reglas y prompt, re-entrena y define los umbrales.
- DevOps / MLOps: CI/CD, contenedores, monitoreo, alertas y respaldos.
- Desarrollador full-stack: interfaz y flujo de validación.
- Responsable de negocio: decide qué formatos y proveedores priorizar y revisa que se cumpla la meta de 1 min por documento.

Como somos dos, nos repartimos los roles: Benjamín se encarga de ML y datos, y Raphael de full-stack y DevOps.

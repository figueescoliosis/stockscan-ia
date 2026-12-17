# Plan de ciclo de vida del modelo — StockScan IA

**1. Versionado de modelo y datos**
- **Código y reglas de extracción:** Git, con una etiqueta por versión (`v1.0-reglas`, `v1.1-llm`…). Cada documento guarda en la base el motor que lo procesó (columna `motor`), así se puede rastrear qué versión extrajo cada dato.
- **Modelos:** versiones fijadas en `requirements.txt` (`rapidocr-onnxruntime==1.4.4`, con sus modelos PP-OCR ONNX) y el identificador del LLM en `LM_STUDIO_MODEL`. Un modelo nuevo entra solo si mejora la métrica en `evaluar.py`.
- **Datos:** el conjunto de prueba (`datos_prueba/`, imagen + JSON de referencia) se versiona en Git. Las correcciones que hacen los usuarios (diferencia entre `ia_json` y lo validado) forman el dataset de mejora; se exportan anonimizadas y con fecha (`dataset_AAAA-MM`).

**2. Qué se monitorea**
| Indicador | Fuente | Umbral de alerta |
|---|---|---|
| % de campos corregidos por el usuario | `documentos.corregidos / campos` | > 10 % mensual |
| Exactitud en el conjunto de prueba | `evaluar.py` (cada versión) | < 90 % |
| Latencia de la IA | `documentos.latencia` | > 5 s promedio |
| Líneas con confianza OCR < 90 % | `lineas.confianza` | tendencia al alza |
| Tiempo por documento contra la meta | panel de métricas | > 1 min |
| Duplicados detectados y errores de extracción | historial y logs | revisión semanal |

**3. Cuándo se re-entrena o ajusta**
- **Por desempeño:** si el % de corrección supera 10 % durante un mes, o la exactitud de prueba baja de 90 %.
- **Por cambio de datos (drift):** aparece un proveedor o formato nuevo que las reglas no cubren (muchas líneas sin productos detectados).
- **Periódico:** revisión trimestral con las correcciones acumuladas.
- **Cómo:** primero se ajustan las reglas o el prompt (barato). Si no basta, se hace *fine-tuning* del reconocedor OCR o se cambia a un LLM multimodal más grande. La nueva versión se compara con `evaluar.py` contra la actual y solo se publica si mejora (despliegue con vuelta atrás: se conserva la etiqueta anterior).

**4. Despliegue**
Hoy corre en local (Flask + SQLite, OCR y LLM en el equipo, sin enviar datos a terceros). En producción: contenedor Docker en un VPS con HTTPS, `SECRET_KEY` propia, PostgreSQL y respaldo diario. Las pruebas automáticas (`test_app.py` y `evaluar.py`) corren en CI (GitHub Actions) antes de cada despliegue.

**5. Roles técnicos que sostienen la solución**
- **Ingeniero de datos:** recolecta y anonimiza las correcciones y mantiene el dataset versionado.
- **Ingeniero ML:** evalúa modelos, ajusta reglas y prompt, re-entrena y define los umbrales.
- **DevOps / MLOps:** CI/CD, contenedores, monitoreo, alertas y respaldos.
- **Desarrollador full-stack:** interfaz y flujo de validación.
- **Responsable de negocio / producto:** prioriza formatos y proveedores y valida que se cumpla la meta de 1 min por documento.

En un equipo pequeño (2 personas) los roles se reparten: Benjamín (ML + datos) y Raphael (full-stack + DevOps).

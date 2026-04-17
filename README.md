# Foto de tabla manuscrita → Excel (offline, gratis)

Convierte una foto de una tabla rellenada a mano en un archivo `.xlsx`.
100% local, 100% open source, 100% gratis.

## Stack

| Componente     | Rol                                          | Licencia   |
|----------------|----------------------------------------------|------------|
| **PaddleOCR**  | OCR (incluye manuscrito, multi‑idioma)       | Apache 2.0 |
| **img2table**  | Detección de estructura de tablas + OCR glue | MIT        |
| **openpyxl**   | Generación del `.xlsx`                       | MIT        |
| **FastAPI**    | API web + frontend estático                  | MIT        |
| **OpenCV**     | Preprocesado de imagen (viene con img2table) | Apache 2.0 |

Tras la primera ejecución (descarga modelos ~15 MB), la app funciona **sin
conexión a internet**. No envía datos a ningún servidor.

## Instalar

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

> En Apple Silicon, si `paddlepaddle` falla, instala la rueda específica:
> `pip install paddlepaddle==2.6.1 -f https://www.paddlepaddle.org.cn/whl/mac/cpu/develop.html`

## Usar (web)

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Abre <http://localhost:8000>, sube la foto, descarga el `.xlsx`.

## Usar (línea de comandos / script)

```python
from app.extraction import image_to_xlsx_file

image_to_xlsx_file("mi_foto.jpg", "salida.xlsx", lang="es")
```

## Parámetros que puedes ajustar

| Parámetro           | Descripción                                                          | Default |
|---------------------|----------------------------------------------------------------------|---------|
| `lang`              | Idioma OCR (`es`, `en`, `pt`, `fr`, `de`, ...)                       | `es`    |
| `borderless_tables` | Detectar tablas sin bordes visibles                                  | `True`  |
| `implicit_rows`     | Inferir separaciones de filas no dibujadas                           | `True`  |
| `min_confidence`    | Umbral de confianza OCR (0–100). Más alto = menos texto, más limpio. | `50`    |

## Consejos para mejores resultados

- Buena luz, foto perpendicular (no inclinada).
- La letra no tiene que ser bonita, pero sí legible.
- Si la tabla no tiene líneas, deja `borderless_tables=True`.
- Si sale texto con mucho ruido, sube `min_confidence` a 70–80.

## ¿Por qué no usar una API en la nube (ChatGPT, Claude, Gemini)?

Porque pediste **gratis + offline**. Esta stack cubre ambos requisitos. Si en
el futuro quieres precisión aún mayor en manuscrita compleja, se puede
añadir un backend opcional con `TrOCR` (Microsoft, también offline) o una
LLM con visión — pero el default seguirá siendo offline.

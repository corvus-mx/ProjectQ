from __future__ import annotations

import io
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.extraction import image_to_xlsx

app = FastAPI(title="Tabla Manuscrita → Excel")

STATIC_DIR = Path(__file__).parent / "static"
ALLOWED_MIME = {"image/jpeg", "image/png", "image/webp", "image/bmp", "image/tiff"}
MAX_BYTES = 25 * 1024 * 1024


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.post("/api/convert")
async def convert(
    file: UploadFile = File(...),
    lang: str = Form("es"),
    borderless: bool = Form(True),
    implicit_rows: bool = Form(True),
    min_confidence: int = Form(50),
) -> StreamingResponse:
    if file.content_type not in ALLOWED_MIME:
        raise HTTPException(
            status_code=400,
            detail=f"Formato no soportado: {file.content_type}. Usa JPG, PNG, WEBP, BMP o TIFF.",
        )

    data = await file.read()
    if len(data) == 0:
        raise HTTPException(status_code=400, detail="El archivo está vacío.")
    if len(data) > MAX_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"Archivo demasiado grande ({len(data)} bytes). Máximo {MAX_BYTES} bytes.",
        )

    try:
        xlsx_bytes = image_to_xlsx(
            data,
            lang=lang,
            implicit_rows=implicit_rows,
            borderless_tables=borderless,
            min_confidence=min_confidence,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Error procesando imagen: {exc}")

    original = Path(file.filename or "tabla").stem or "tabla"
    download_name = f"{original}.xlsx"

    return StreamingResponse(
        io.BytesIO(xlsx_bytes),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{download_name}"'},
    )


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

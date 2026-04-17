"""OCR + table extraction.

Heavy imports (paddleocr, paddlepaddle, opencv) are done lazily so the API
server process doesn't need to load them — only the worker does.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any

from openpyxl import Workbook


@dataclass(slots=True)
class ExtractionResult:
    xlsx_bytes: bytes
    tables_detected: int


_ocr_cache: dict[str, Any] = {}


def _get_ocr(lang: str):  # type: ignore[no-untyped-def]
    from img2table.ocr import PaddleOCR

    if lang not in _ocr_cache:
        _ocr_cache[lang] = PaddleOCR(lang=lang)
    return _ocr_cache[lang]


def extract_to_xlsx(
    image_bytes: bytes,
    *,
    lang: str = "es",
    implicit_rows: bool = True,
    borderless_tables: bool = True,
    min_confidence: int = 50,
) -> ExtractionResult:
    from img2table.document import Image

    doc = Image(src=io.BytesIO(image_bytes))
    ocr = _get_ocr(lang)
    tables = doc.extract_tables(
        ocr=ocr,
        implicit_rows=implicit_rows,
        borderless_tables=borderless_tables,
        min_confidence=min_confidence,
    )

    wb = Workbook()
    wb.remove(wb.active)

    if not tables:
        ws = wb.create_sheet("Tabla_1")
        ws["A1"] = "No se detectó ninguna tabla en la imagen."
    else:
        for i, table in enumerate(tables, start=1):
            ws = wb.create_sheet(f"Tabla_{i}")
            df = table.df
            for col_idx, col_name in enumerate(df.columns, start=1):
                ws.cell(row=1, column=col_idx, value=str(col_name))
            for row_idx, row in enumerate(df.itertuples(index=False), start=2):
                for col_idx, value in enumerate(row, start=1):
                    ws.cell(
                        row=row_idx,
                        column=col_idx,
                        value="" if value is None else str(value),
                    )

    buf = io.BytesIO()
    wb.save(buf)
    return ExtractionResult(xlsx_bytes=buf.getvalue(), tables_detected=len(tables))

from __future__ import annotations

import io
from pathlib import Path
from typing import Optional

from img2table.document import Image
from img2table.ocr import PaddleOCR
from openpyxl import Workbook

_ocr: Optional[PaddleOCR] = None


def get_ocr(lang: str = "es") -> PaddleOCR:
    global _ocr
    if _ocr is None:
        _ocr = PaddleOCR(lang=lang)
    return _ocr


def image_to_xlsx(
    image_bytes: bytes,
    lang: str = "es",
    implicit_rows: bool = True,
    borderless_tables: bool = True,
    min_confidence: int = 50,
) -> bytes:
    """Detect every table in `image_bytes` and return a single .xlsx file
    (one worksheet per detected table)."""
    doc = Image(src=io.BytesIO(image_bytes))
    ocr = get_ocr(lang=lang)

    extracted = doc.extract_tables(
        ocr=ocr,
        implicit_rows=implicit_rows,
        borderless_tables=borderless_tables,
        min_confidence=min_confidence,
    )

    wb = Workbook()
    wb.remove(wb.active)

    if not extracted:
        ws = wb.create_sheet("Tabla_1")
        ws["A1"] = "No se detectó ninguna tabla en la imagen."
    else:
        for idx, table in enumerate(extracted, start=1):
            ws = wb.create_sheet(f"Tabla_{idx}")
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
    return buf.getvalue()


def image_to_xlsx_file(image_path: str | Path, output_path: str | Path, **kwargs) -> None:
    data = Path(image_path).read_bytes()
    Path(output_path).write_bytes(image_to_xlsx(data, **kwargs))

"""Batch processing helpers for the Data Processing page.

Reads one or more uploaded consumption files (or the files found inside an
uploaded ZIP) and builds a single ZIP download that holds one processed
workbook per source file.
"""

import zipfile
from io import BytesIO
from typing import Dict, List, Tuple

import pandas as pd

SUPPORTED_EXTENSIONS = (".xlsx", ".xls", ".csv")


def is_supported_file(file_name: str) -> bool:
    """Return True when the file name has an extension this app can process."""
    return file_name.lower().endswith(SUPPORTED_EXTENSIONS)


def read_tables(file_name: str, file_bytes: bytes) -> Dict[str, pd.DataFrame]:
    """Read every sheet (or the single CSV table) of an uploaded file."""
    if file_name.lower().endswith(".csv"):
        return {"CSV Data": pd.read_csv(BytesIO(file_bytes), encoding="utf-8-sig")}

    engine = "openpyxl" if file_name.lower().endswith(".xlsx") else "xlrd"
    excel_file = pd.ExcelFile(BytesIO(file_bytes), engine=engine)
    return {
        sheet: pd.read_excel(excel_file, sheet_name=sheet, engine=engine)
        for sheet in excel_file.sheet_names
    }


def safe_stem(file_name: str) -> str:
    """Build a file-system safe name (without extension) from an uploaded name."""
    stem = file_name.rsplit(".", 1)[0] or "file"
    cleaned = "".join(
        char if char.isalnum() or char in (" ", "-", "_") else "_"
        for char in stem
    ).strip()
    return cleaned or "file"


def build_processed_zip(
    files: List[Tuple[str, bytes]],
    columns: List[str],
    processor,
    vessel_type: str,
) -> Tuple[bytes, List[str], List[str]]:
    """Process every file and bundle one processed workbook per file into a ZIP.

    Returns (zip_bytes, processed_file_names, skipped_file_names).
    """
    zip_buffer = BytesIO()
    processed: List[str] = []
    skipped: List[str] = []
    used_names = set()

    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zip_file:
        for file_name, file_bytes in files:
            try:
                tables = read_tables(file_name, file_bytes)
            except Exception:
                skipped.append(file_name)
                continue

            processed_sheets = {}
            for sheet_name, dataframe in tables.items():
                sheet_columns = [col for col in columns if col in dataframe.columns]
                if not sheet_columns:
                    continue
                result = processor.process_data(dataframe, sheet_columns)
                if not result.empty:
                    processed_sheets[sheet_name] = result

            if not processed_sheets:
                skipped.append(file_name)
                continue

            workbook_bytes, _ = processor.create_multi_sheet_excel_download(
                processed_sheets, vessel_type
            )
            if not workbook_bytes:
                skipped.append(file_name)
                continue

            stem = safe_stem(file_name)
            output_name = f"{stem}_processed.xlsx"
            suffix = 2
            while output_name in used_names:
                output_name = f"{stem}_processed_{suffix}.xlsx"
                suffix += 1
            used_names.add(output_name)

            zip_file.writestr(output_name, workbook_bytes)
            processed.append(output_name)

    return zip_buffer.getvalue(), processed, skipped

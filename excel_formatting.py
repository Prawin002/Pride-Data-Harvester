"""Shared Excel output styling for every workbook this app generates.

Each exported sheet gets thin borders on all cells, wrapped text and columns
fitted to their content, so the merged, split and processed workbooks look the
same.
"""

from typing import Dict, Optional

import pandas as pd

MIN_COLUMN_WIDTH = 8
MAX_COLUMN_WIDTH = 50
DATE_COLUMNS = ("Report Date", "UTC Date & Time")


def build_formats(workbook) -> Dict[str, object]:
    """Create the header/body/date formats shared by the sheets of a workbook."""
    return {
        "header": workbook.add_format(
            {"bold": True, "border": 1, "text_wrap": True, "valign": "top"}
        ),
        "cell": workbook.add_format({"border": 1, "text_wrap": True, "valign": "top"}),
        "date": workbook.add_format(
            {
                "num_format": "mm/dd/yyyy hh:mm",
                "border": 1,
                "text_wrap": True,
                "valign": "top",
            }
        ),
    }


def _cell_value(value):
    """Blank out empty values so Excel shows an empty bordered cell."""
    if pd.isna(value) or str(value).lower() in ("nan", "inf", "-inf"):
        return ""
    return value


def _column_width(series: pd.Series, header) -> int:
    longest = series.astype(str).str.len().max() if not series.empty else 0
    return min(
        max(len(str(header)) + 2, int(longest or 0) + 2, MIN_COLUMN_WIDTH),
        MAX_COLUMN_WIDTH,
    )


def format_worksheet(
    workbook,
    worksheet,
    dataframe: pd.DataFrame,
    formats: Optional[Dict[str, object]] = None,
) -> None:
    """Write borders on every cell and fit each column to its content.

    Rows keep the default height, so Excel fits wrapped text automatically.
    """
    formats = formats or build_formats(workbook)

    for col_idx, col_name in enumerate(dataframe.columns):
        worksheet.write(0, col_idx, col_name, formats["header"])
        series = dataframe.iloc[:, col_idx]
        cell_format = formats["date"] if col_name in DATE_COLUMNS else formats["cell"]
        for row_idx, value in enumerate(series.tolist(), start=1):
            worksheet.write(row_idx, col_idx, _cell_value(value), cell_format)
        worksheet.set_column(col_idx, col_idx, _column_width(series, col_name))

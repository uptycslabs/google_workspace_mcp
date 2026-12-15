"""Fork-only Sheets helpers used by the Juno flavor of read_sheet_values."""

from typing import List


def _flatten_sheet_values(values: List[List[object]]) -> List[dict]:
    """Zip the header row (row 0) onto each data row, padding short rows with ""."""
    if len(values) < 2:
        return []
    headers = [str(cell) for cell in values[0]]
    return [
        {header: (row[i] if i < len(row) else "") for i, header in enumerate(headers)}
        for row in values[1:]
    ]

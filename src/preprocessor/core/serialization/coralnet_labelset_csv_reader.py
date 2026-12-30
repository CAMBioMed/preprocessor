"""Read CoralNet labelsets without modifying project data."""

import csv
from pathlib import Path

from pydantic import BaseModel, Field


class CoralNetLabelsetRow(BaseModel):
    """One validated CoralNet labelset entry."""

    coralnet_id: int = Field(strict=True)
    """CoralNet identifier, including zero and negative identifiers."""
    coralnet_short_code: str = Field(min_length=1)
    """Nonempty, trimmed CoralNet short code."""
    name: str | None = None
    """Original nonblank name text, or ``None`` when not supplied."""


def read_coralnet_labelset(path: Path) -> list[CoralNetLabelsetRow]:
    """
    Read an entire UTF-8 CSV in row order, accepting an optional BOM.

    Headers, IDs and codes are trimmed; nonblank names retain their exact text.
    ``Name`` takes precedence over ``CoralNet Name``. Other named columns are
    ignored. Blank records are skipped; a header-only file returns an empty list.

    :param path: CSV file to read.
    :raises OSError: If the file cannot be opened or read.
    :raises UnicodeError: If the file is not valid UTF-8.
    :raises ValueError: If headers, CSV structure, or rows are invalid, including
        repeated numeric IDs. Diagnostics include the physical CSV line.
    """
    with path.open(encoding="utf-8-sig", newline="") as file:
        reader = csv.reader(file, strict=True)
        try:
            headers = [header.strip() for header in next(reader, [])]
            if not headers or any(not header for header in headers):
                message = "Missing or empty headers"
                raise ValueError(message)
            if len(set(headers)) != len(headers):
                message = "Duplicate headers"
                raise ValueError(message)
            if not {"Label ID", "Short Code"}.issubset(headers):
                message = "Required headers: Label ID, Short Code"
                raise ValueError(message)
            rows: list[CoralNetLabelsetRow] = []
            seen: set[int] = set()
            for cells in reader:
                if not any(cell.strip() for cell in cells):
                    continue
                if len(cells) != len(headers):
                    message = f"Expected {len(headers)} cells, got {len(cells)}"
                    raise ValueError(message)
                values = dict(zip(headers, cells, strict=True))
                id_text = values["Label ID"].strip()
                try:
                    coralnet_id = int(id_text, 10)
                except ValueError as exc:
                    message = f"Label ID must be an integer: {id_text!r}"
                    raise ValueError(message) from exc
                name = next((values[key] for key in ("Name", "CoralNet Name") if values.get(key, "").strip()), None)
                row = CoralNetLabelsetRow(
                    coralnet_id=coralnet_id,
                    coralnet_short_code=values["Short Code"].strip(),
                    name=name,
                )
                if row.coralnet_id in seen:
                    message = f"Duplicate Label ID: {row.coralnet_id}"
                    raise ValueError(message)
                seen.add(row.coralnet_id)
                rows.append(row)
            return rows
        except (ValueError, csv.Error) as exc:
            message = f"CSV line {reader.line_num}: {exc}"
            raise ValueError(message) from exc

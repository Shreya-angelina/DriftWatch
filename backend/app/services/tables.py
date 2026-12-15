"""Tabular file I/O: CSV / Parquet in, validated DataFrame out."""

import io
from pathlib import Path

import pandas as pd
from pandas.errors import EmptyDataError, ParserError

from app.core.errors import ValidationFailed
from app.core.security import decrypt_bytes

ALLOWED_SUFFIXES = {".csv", ".parquet"}


def read_table(path: Path) -> pd.DataFrame:
    suffix = path.suffix.lower()
    try:
        raw = decrypt_bytes(path.read_bytes())
        buf = io.BytesIO(raw)
        if suffix == ".parquet":
            frame = pd.read_parquet(buf)
        elif suffix == ".csv":
            frame = pd.read_csv(buf, low_memory=False)
        else:
            raise ValidationFailed(f"Unsupported file type '{suffix}'. Use .csv or .parquet.")
    except ValidationFailed:
        raise
    except (EmptyDataError, ParserError, UnicodeDecodeError, ValueError, OSError) as exc:
        raise ValidationFailed(f"Could not read the file as {suffix[1:].upper()}: {exc}") from exc

    frame.columns = [str(c).strip() for c in frame.columns]
    if frame.columns.duplicated().any():
        dupes = sorted(set(frame.columns[frame.columns.duplicated()]))
        raise ValidationFailed(
            "Duplicate column names are not allowed.", details={"columns": dupes}
        )
    if frame.empty:
        raise ValidationFailed("The file contains no data rows.")
    return frame

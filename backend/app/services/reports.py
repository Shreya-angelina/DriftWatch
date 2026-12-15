"""Evidently data-drift report (HTML) for a batch. Best effort: never raises."""

import logging
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)


def generate_drift_report(
    reference: pd.DataFrame,
    current: pd.DataFrame,
    numerical: list[str],
    categorical: list[str],
    output: Path,
    max_rows: int,
) -> bool:
    """Write an Evidently DataDriftPreset report comparing current vs reference."""
    columns = [*numerical, *categorical]
    if not columns:
        return False
    try:
        # Imported lazily: Evidently is heavy and only needed here.
        from evidently import DataDefinition, Dataset, Report
        from evidently.presets import DataDriftPreset

        def prepare(frame: pd.DataFrame) -> pd.DataFrame:
            frame = frame[columns].copy()
            if len(frame) > max_rows:
                frame = frame.sample(max_rows, random_state=42)
            for col in numerical:
                frame[col] = pd.to_numeric(frame[col], errors="coerce")
            for col in categorical:
                frame[col] = (
                    frame[col]
                    .astype("object")
                    .where(frame[col].notna(), None)
                    .map(lambda v: None if v is None else str(v))
                )
            return frame

        definition = DataDefinition(numerical_columns=numerical, categorical_columns=categorical)
        ref_ds = Dataset.from_pandas(prepare(reference), data_definition=definition)
        cur_ds = Dataset.from_pandas(prepare(current), data_definition=definition)
        snapshot = Report([DataDriftPreset()]).run(cur_ds, ref_ds)
        output.parent.mkdir(parents=True, exist_ok=True)
        snapshot.save_html(str(output))
        return True
    except Exception:
        logger.exception("Evidently report generation failed (batch results are unaffected)")
        return False

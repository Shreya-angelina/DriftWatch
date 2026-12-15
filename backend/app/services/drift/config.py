from pydantic import BaseModel, Field, model_validator

from app.core.config import settings


class DriftConfig(BaseModel):
    """Binning and decision thresholds. Frozen into the baseline at creation time."""

    n_bins: int = Field(default_factory=lambda: settings.psi_bins, ge=2, le=50)
    psi_warning: float = Field(default_factory=lambda: settings.psi_warning, gt=0)
    psi_critical: float = Field(default_factory=lambda: settings.psi_critical, gt=0)
    ks_alpha: float = Field(default_factory=lambda: settings.ks_alpha, gt=0, lt=1)
    # Minimum effect size (KS statistic / Cramer's V) before a significant p-value counts as drift.
    # With large batches p-values hit zero for trivially small shifts, so p alone is noisy.
    ks_min_statistic: float = Field(default_factory=lambda: settings.ks_min_statistic, ge=0, le=1)
    max_categories: int = Field(default_factory=lambda: settings.max_categories, ge=2, le=100)
    ks_sample_size: int = Field(default_factory=lambda: settings.ks_sample_size, ge=100, le=20000)

    @model_validator(mode="after")
    def _ordered(self) -> "DriftConfig":
        if self.psi_critical <= self.psi_warning:
            raise ValueError("psi_critical must be greater than psi_warning")
        return self

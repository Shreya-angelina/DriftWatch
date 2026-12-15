"""Synthetic churn-model data: one reference set and three production days of rising drift.

The "model" is a fixed logistic scorer (its coefficients never change, like a deployed model).
Production labels follow the same relationship in day 1 and drift away from it afterwards,
so accuracy falls on later days even though the model itself did not change.
"""

from pathlib import Path

import numpy as np
import pandas as pd

PLANS = ["basic", "pro", "team"]
REGIONS = ["NA", "EU", "APAC", "LATAM"]

# What the deployed model learned.
MODEL_COEF = {"intercept": -1.6, "tickets": 0.55, "tenure": -0.035, "annual": -0.9, "income": -0.25}


def _sigmoid(z: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-z))


def _frame(
    rng: np.random.Generator,
    rows: int,
    start: str,
    *,
    age_shift: float = 0.0,
    income_mu: float = 10.4,
    ticket_rate: float = 1.4,
    plan_p: tuple[float, ...] = (0.55, 0.33, 0.12),
    region_p: tuple[float, ...] = (0.42, 0.28, 0.2, 0.1),
    annual_p: float = 0.35,
    concept_shift: float = 0.0,
    new_plan_share: float = 0.0,
) -> pd.DataFrame:
    df = pd.DataFrame(
        {
            "customer_id": rng.integers(10_000_000, 99_999_999, rows),
            "age": np.clip(rng.normal(38 + age_shift, 11, rows), 18, 80).round(1),
            "income": rng.lognormal(income_mu, 0.45, rows).round(0),
            "tenure_months": np.clip(rng.gamma(2.2, 11, rows), 0, 120).round(0),
            "plan": rng.choice(PLANS, rows, p=plan_p),
            "region": rng.choice(REGIONS, rows, p=region_p),
            "support_tickets": rng.poisson(ticket_rate, rows),
            "is_annual": rng.random(rows) < annual_p,
        }
    )
    if new_plan_share:
        df.loc[rng.random(rows) < new_plan_share, "plan"] = "enterprise"  # never seen in reference

    c = MODEL_COEF
    z_model = (
        c["intercept"]
        + c["tickets"] * df["support_tickets"]
        + c["tenure"] * df["tenure_months"]
        + c["annual"] * df["is_annual"]
        + c["income"] * (np.log(df["income"]) - 10.4)
    )
    # Ground truth: identical to the model in the reference period, then the world changes.
    z_true = z_model * (1 - concept_shift) + concept_shift * rng.normal(0, 1.6, rows)
    df["churned"] = (rng.random(rows) < _sigmoid(z_true)).astype(int)
    df["churn_probability"] = _sigmoid(z_model).round(4)
    df["predicted_churn"] = (df["churn_probability"] >= 0.5).astype(int)
    df["event_time"] = pd.date_range(start, periods=rows, freq="min").strftime("%Y-%m-%dT%H:%M:%SZ")
    return df


def generate(rows: int = 4000, seed: int = 11) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    return {
        "reference": _frame(rng, rows, "2026-10-01"),
        "day1_stable": _frame(rng, rows // 2, "2026-12-01"),
        "day2_mild_drift": _frame(
            rng,
            rows // 2,
            "2026-12-02",
            age_shift=2.5,
            income_mu=10.55,
            ticket_rate=1.8,
            plan_p=(0.48, 0.38, 0.14),
            concept_shift=0.25,
        ),
        "day3_severe_drift": _frame(
            rng,
            rows // 2,
            "2026-12-03",
            age_shift=8,
            income_mu=10.95,
            ticket_rate=3.2,
            plan_p=(0.25, 0.35, 0.40),
            region_p=(0.15, 0.2, 0.25, 0.4),
            annual_p=0.15,
            concept_shift=0.75,
            new_plan_share=0.12,
        ),
    }


def write_csvs(out_dir: Path, rows: int = 4000, seed: int = 11) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, frame in generate(rows, seed).items():
        paths[name] = out_dir / f"{name}.csv"
        frame.to_csv(paths[name], index=False)
    return paths


# The column contract that matches this data.
MODEL_CONTRACT = {
    "task_type": "classification",
    "prediction_column": "predicted_churn",
    "probability_column": "churn_probability",
    "target_column": "churned",
    "timestamp_column": "event_time",
}

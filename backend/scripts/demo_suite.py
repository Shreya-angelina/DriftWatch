"""Five more synthetic production models, each with a reference set and three batches that drift.

Every model is a *fixed* scoring function (it never changes after "deployment"). Production data
drifts away from the reference in a story-specific way, and ground truth drifts away from the
model's assumptions (concept shift), so both drift alerts and performance drops are realistic.

    demand_forecaster   regression       heatwave, then a supply shock
    fraud_detector      classification   new merchant category, then a fraud ring
    credit_risk         classification   rising rates squeeze borrowers
    ctr_predictor       classification   new device class, then a layout change
    predictive_maint    regression       sensor recalibration, then a new machine line
"""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd

BATCH_NAMES = ("week1_stable", "week2_mild_drift", "week3_severe_drift")


def _sigmoid(z):
    return 1 / (1 + np.exp(-z))


def _stamp(rng_rows: int, start: str) -> pd.Series:
    return pd.Series(
        pd.date_range(start, periods=rng_rows, freq="min").strftime("%Y-%m-%dT%H:%M:%SZ")
    )


@dataclass
class Spec:
    key: str
    name: str
    description: str
    version: str
    tags: list[str]
    contract: dict[str, str]
    build: Callable[[np.random.Generator, int, str, int], pd.DataFrame]  # rng, rows, start, level
    # Batches to send. Fewer than three leaves the model in a calmer state for a varied demo fleet.
    batches: tuple[str, ...] = BATCH_NAMES


# ----------------------------------------------------------------------------- demand forecaster
def _demand(rng, rows, start, level):
    # level 0 reference/stable, 1 mild (heatwave + promos), 2 severe (supply shock)
    temp_mu, promo_p, price_mu, stock_mu = [
        (18, 0.2, 9.5, 420),
        (21, 0.26, 9.7, 410),
        (27, 0.3, 12.4, 140),
    ][level]
    df = pd.DataFrame(
        {
            "sku_id": rng.integers(100_000, 999_999, rows),
            "region": rng.choice(
                ["north", "south", "east", "west"], rows, p=[0.3, 0.25, 0.25, 0.2]
            ),
            "category": rng.choice(
                ["beverages", "snacks", "dairy", "frozen"],
                rows,
                p=[0.35, 0.3, 0.2, 0.15] if level < 2 else [0.2, 0.2, 0.3, 0.3],
            ),
            "price": np.clip(rng.normal(price_mu, 2.2, rows), 2, 40).round(2),
            "promo_active": rng.random(rows) < promo_p,
            "temperature_c": rng.normal(temp_mu, 5, rows).round(1),
            "day_of_week": rng.integers(0, 7, rows),
            "is_holiday": rng.random(rows) < 0.08,
            "stock_level": np.clip(rng.normal(stock_mu, 90, rows), 0, 900).round(0),
        }
    )
    model = (
        120
        - 6.5 * df["price"]
        + 38 * df["promo_active"]
        + 2.1 * df["temperature_c"]
        + 18 * df["is_holiday"]
        + 4 * (df["day_of_week"] >= 5)
    ).clip(lower=0)
    shock = (0.0, 0.25, 0.8)[level]
    truth = model * (1 - shock * 0.55) + rng.normal(0, 9 + 12 * shock, rows)
    truth = np.minimum(truth, df["stock_level"] * 0.9) if level == 2 else truth
    df["units_sold"] = truth.clip(lower=0).round(0)
    df["predicted_units"] = model.round(1)
    df["event_time"] = _stamp(rows, start)
    return df


# ------------------------------------------------------------------------------- fraud detector
def _fraud(rng, rows, start, level):
    countries = ["US", "GB", "DE", "IN", "BR"]
    cp = [0.45, 0.15, 0.15, 0.15, 0.1] if level < 2 else [0.25, 0.1, 0.1, 0.15, 0.1]
    mcc = ["grocery", "travel", "electronics", "restaurants", "fuel"]
    mp = [0.3, 0.1, 0.12, 0.3, 0.18]
    if level >= 1:
        mcc.append("crypto")
        mp = [p * 0.93 for p in mp] + [0.025 if level == 1 else 0.18]
        mp = list(np.array(mp) / sum(mp))
    df = pd.DataFrame(
        {
            "transaction_id": rng.integers(10**9, 10**10 - 1, rows),
            "amount": rng.lognormal((4.0, 4.2, 5.1)[level], 0.9, rows).round(2),
            "merchant_category": rng.choice(mcc, rows, p=mp),
            "country": rng.choice(
                countries + (["XX"] if level == 2 else []),
                rows,
                p=(cp + [0.3] if level == 2 else cp),
            ),
            "hour_of_day": np.where(
                rng.random(rows) < (0.04, 0.09, 0.35)[level],
                rng.integers(0, 5, rows),
                rng.integers(7, 23, rows),
            ),
            "account_age_days": np.clip(
                rng.gamma(2.0, (400, 380, 150)[level], rows), 1, 4000
            ).round(0),
            "device_type": rng.choice(["mobile", "desktop", "tablet"], rows, p=[0.6, 0.3, 0.1]),
            "txns_last_hour": rng.poisson((0.4, 0.6, 2.2)[level], rows),
        }
    )
    z = (
        -6.2
        + 0.9 * np.log1p(df["amount"]) / 2
        + 0.55 * df["txns_last_hour"]
        + 1.1 * (df["hour_of_day"] < 5)
        - 0.0009 * df["account_age_days"]
        + 0.8 * (df["merchant_category"].isin(["electronics", "travel"]))
    )
    shift = (0.0, 0.3, 0.8)[level]
    # Fraudsters adapt: the pattern the model learned stops describing real fraud.
    z_true = z * (1 - shift) + shift * (rng.normal(-3.5, 1.4, rows) + 0.4 * (df["country"] == "XX"))
    df["is_fraud"] = (rng.random(rows) < _sigmoid(z_true)).astype(int)
    df["fraud_score"] = _sigmoid(z).round(4)
    df["predicted_fraud"] = (df["fraud_score"] >= 0.25).astype(int)
    df["event_time"] = _stamp(rows, start)
    return df


# ------------------------------------------------------------------------------------ credit risk
def _credit(rng, rows, start, level):
    df = pd.DataFrame(
        {
            "application_id": rng.integers(10**8, 10**9, rows),
            "income": rng.lognormal((10.9, 10.85, 10.7)[level], 0.5, rows).round(0),
            "debt_to_income": np.clip(
                rng.normal((0.28, 0.31, 0.46)[level], 0.1, rows), 0.02, 0.95
            ).round(3),
            "credit_utilization": np.clip(
                rng.beta((2, 2.25, 4.2)[level], (5, 4.7, 3)[level], rows), 0, 1
            ).round(3),
            "employment_years": np.clip(rng.gamma(2.5, 3.2, rows), 0, 40).round(1),
            "loan_amount": np.clip(
                rng.lognormal((9.4, 9.5, 9.7)[level], 0.55, rows), 1000, 150000
            ).round(0),
            "loan_purpose": rng.choice(
                ["debt_consolidation", "home_improvement", "auto", "medical", "business"],
                rows,
                p=[0.4, 0.2, 0.2, 0.1, 0.1] if level < 2 else [0.55, 0.08, 0.1, 0.2, 0.07],
            ),
            "home_ownership": rng.choice(
                ["rent", "mortgage", "own"],
                rows,
                p=[0.4, 0.45, 0.15] if level < 2 else [0.58, 0.34, 0.08],
            ),
        }
    )
    z = (
        -3.2
        + 4.2 * df["debt_to_income"]
        + 2.1 * df["credit_utilization"]
        - 0.09 * df["employment_years"]
        - 0.35 * (np.log(df["income"]) - 10.9)
        + 0.25 * (df["loan_purpose"] == "medical")
        + 0.3 * (df["home_ownership"] == "rent")
    )
    shift = (0.0, 0.2, 0.6)[level]
    z_true = z * (1 - shift) + shift * rng.normal(-1.2, 1.5, rows) + (0.6 if level == 2 else 0.0)
    df["defaulted"] = (rng.random(rows) < _sigmoid(z_true)).astype(int)
    df["default_probability"] = _sigmoid(z).round(4)
    df["predicted_default"] = (df["default_probability"] >= 0.3).astype(int)
    df["event_time"] = _stamp(rows, start)
    return df


# ------------------------------------------------------------------------------------ CTR model
def _ctr(rng, rows, start, level):
    devices = (
        ["ios", "android", "desktop"] if level == 0 else ["ios", "android", "desktop", "foldable"]
    )
    dp = [0.4, 0.4, 0.2] if level == 0 else [0.36, 0.36, 0.18, 0.05 if level == 1 else 0.22]
    dp = list(np.array(dp) / sum(dp))
    df = pd.DataFrame(
        {
            "impression_id": rng.integers(10**9, 10**10 - 1, rows),
            "user_segment": rng.choice(
                ["new", "casual", "loyal", "lapsed"],
                rows,
                p=[0.2, 0.4, 0.3, 0.1] if level < 2 else [0.35, 0.3, 0.15, 0.2],
            ),
            "device": rng.choice(devices, rows, p=dp),
            "session_depth": rng.poisson((4.0, 4.3, 2.6)[level], rows),
            "item_price": np.clip(rng.lognormal(3.4, 0.7, rows), 1, 400).round(2),
            "hour_of_day": rng.choice(24, rows, p=_hour_profile(level)),
            "ad_position": rng.choice(
                [1, 2, 3, 4], rows, p=[0.4, 0.3, 0.2, 0.1] if level < 2 else [0.1, 0.2, 0.3, 0.4]
            ),
            "days_since_last_visit": np.clip(
                rng.exponential((6, 6.5, 11)[level], rows), 0, 90
            ).round(0),
        }
    )
    z = (
        -3.4
        + 0.18 * df["session_depth"]
        - 0.45 * (df["ad_position"] - 1)
        - 0.03 * df["days_since_last_visit"]
        + 0.35 * (df["user_segment"] == "loyal")
        - 0.004 * df["item_price"]
    )
    shift = (0.0, 0.2, 0.65)[level]
    z_true = z * (1 - shift) + shift * rng.normal(-2.6, 1.0, rows)
    df["clicked"] = (rng.random(rows) < _sigmoid(z_true)).astype(int)
    df["click_probability"] = _sigmoid(z).round(4)
    df["predicted_click"] = (df["click_probability"] >= 0.12).astype(int)
    df["event_time"] = _stamp(rows, start)
    return df


def _hour_profile(level):
    base = np.array(
        [1, 1, 1, 1, 1, 2, 3, 5, 6, 6, 6, 6, 7, 6, 6, 6, 6, 7, 8, 9, 9, 7, 4, 2], dtype=float
    )
    if level == 1:
        base[18:23] *= 1.6
    if level == 2:
        base[0:6] *= 4
    return base / base.sum()


# ------------------------------------------------------------------------- predictive maintenance
def _maint(rng, rows, start, level):
    types = ["pump_a", "pump_b", "compressor"] + (["turbine_x"] if level == 2 else [])
    tp = [0.45, 0.35, 0.2] if level < 2 else [0.3, 0.25, 0.15, 0.3]
    df = pd.DataFrame(
        {
            "machine_id": rng.integers(10_000, 99_999, rows),
            "machine_type": rng.choice(types, rows, p=tp),
            "vibration_mm_s": np.clip(
                rng.normal((2.4, 2.55, 4.3)[level], 0.7, rows), 0.1, 12
            ).round(3),
            "bearing_temp_c": rng.normal((62, 62.4, 74)[level], 6, rows).round(1),
            "pressure_bar": rng.normal((6.0, 6.0, 5.1)[level], 0.5, rows).round(2),
            "runtime_hours": np.clip(
                rng.gamma(3.0, (1800, 1830, 2300)[level], rows), 10, 40000
            ).round(0),
            "load_pct": np.clip(rng.normal((68, 69, 82)[level], 12, rows), 5, 110).round(1),
        }
    )
    model = (
        900
        - 0.07 * df["runtime_hours"]
        - 70 * df["vibration_mm_s"]
        - 4.5 * (df["bearing_temp_c"] - 60)
        - 1.8 * (df["load_pct"] - 65)
    ).clip(lower=20)
    shift = (0.0, 0.1, 0.7)[level]
    truth = model * (1 - 0.35 * shift) + rng.normal(0, 40 + 90 * shift, rows)
    if level == 2:
        truth = truth - 120 * (df["machine_type"] == "turbine_x")
    df["remaining_hours"] = truth.clip(lower=0).round(0)
    df["predicted_remaining_hours"] = model.round(0)
    df["event_time"] = _stamp(rows, start)
    return df


SPECS: list[Spec] = [
    Spec(
        "demand_forecaster",
        "Demand forecaster",
        "Weekly SKU-level unit-sales regression for replenishment planning.",
        "3.2.1",
        ["demo", "regression", "retail"],
        {
            "task_type": "regression",
            "prediction_column": "predicted_units",
            "target_column": "units_sold",
            "timestamp_column": "event_time",
        },
        _demand,
    ),
    Spec(
        "fraud_detector",
        "Fraud detector",
        "Real-time card-transaction fraud classifier (about 2% positive rate).",
        "5.0.0",
        ["demo", "classification", "payments"],
        {
            "task_type": "classification",
            "prediction_column": "predicted_fraud",
            "probability_column": "fraud_score",
            "target_column": "is_fraud",
            "timestamp_column": "event_time",
        },
        _fraud,
    ),
    Spec(
        "credit_risk",
        "Credit risk scorer",
        "Probability-of-default model for unsecured personal loans.",
        "2.7.4",
        ["demo", "classification", "lending"],
        {
            "task_type": "classification",
            "prediction_column": "predicted_default",
            "probability_column": "default_probability",
            "target_column": "defaulted",
            "timestamp_column": "event_time",
        },
        _credit,
        BATCH_NAMES[:2],
    ),
    Spec(
        "ctr_predictor",
        "Ad CTR predictor",
        "Click-through-rate model that ranks sponsored placements.",
        "1.9.0",
        ["demo", "classification", "ads"],
        {
            "task_type": "classification",
            "prediction_column": "predicted_click",
            "probability_column": "click_probability",
            "target_column": "clicked",
            "timestamp_column": "event_time",
        },
        _ctr,
        BATCH_NAMES[:1],
    ),
    Spec(
        "predictive_maint",
        "Predictive maintenance",
        "Remaining-useful-life regression for pumps, compressors and turbines.",
        "4.1.2",
        ["demo", "regression", "industrial"],
        {
            "task_type": "regression",
            "prediction_column": "predicted_remaining_hours",
            "target_column": "remaining_hours",
            "timestamp_column": "event_time",
        },
        _maint,
        BATCH_NAMES[:2],
    ),
]


def generate(spec: Spec, rows: int = 3000, seed: int = 21) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed + sum(map(ord, spec.key)))
    batch_rows = max(rows // 2, 600)
    frames = {"reference": spec.build(rng, rows, "2026-10-01", 0)}
    for level, name in enumerate(BATCH_NAMES):
        frames[name] = spec.build(rng, batch_rows, f"2026-12-0{level + 1}", level)
    return frames

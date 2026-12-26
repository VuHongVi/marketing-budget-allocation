"""Does the model deserve to steer a budget? Checks that could each have said no.

1. Holdout: predict the last 8 weeks of every brand and compare with simple baselines.
2. Placebo: next week's spend cannot cause this week's sales. If it "explains" them, spend is
   following demand and the plain regression is too optimistic.
3. Replication: do the brand differences found in half of the quarters show up in the other half?
4. Sensitivity: do the assumed carry-over rates change the ranking of channels?
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import (
    BOOTSTRAP_DRAWS,
    BRAND_RIDGE_GRID,
    GROUPS,
    HORIZON_WEEKS,
    OPTIMISED,
    SEED,
    SHARE_POWER_GRID,
    TUNING_WINDOWS,
)
from .features import Panel, build_panel
from .model import (
    N_VARYING,
    design_matrix,
    draw_block_weights,
    fit,
    fit_moments,
    interval,
    moments,
    predict,
    refit,
)


def percent_error(prediction: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Absolute error as a share of actual sales, from values on the log scale."""
    return np.abs(np.exp(prediction - target) - 1)


@dataclass(frozen=True)
class Settings:
    """The two tuned settings, see SHARE_POWER_GRID and BRAND_RIDGE_GRID in config.py."""

    share_power: float
    brand_ridge: float | None


def tune(weekly: pd.DataFrame) -> tuple[Settings, pd.DataFrame]:
    """Pick the settings with the lowest error over three validation windows before the holdout."""
    records = []
    for share_power in SHARE_POWER_GRID:
        for start in TUNING_WINDOWS:
            panel = build_panel(weekly, exclude_from_scale=start, share_power=share_power)
            design = design_matrix(panel)
            train, window = panel.rows_before(start), panel.window(start)
            summary = moments(design[train], panel.target[train], panel.brand[train], len(panel.brands))
            for strength in BRAND_RIDGE_GRID:
                fitted = fit_moments(summary, strength)
                error = predict(fitted, panel, design, window) - panel.target[window]
                records.append((share_power, strength, start, float(np.mean(error**2))))
    errors = pd.DataFrame(records, columns=["share_power", "brand_ridge", "window", "mse"])
    table = errors.groupby(["share_power", "brand_ridge"], dropna=False)["mse"].mean().reset_index()
    table["rmse"] = np.sqrt(table.pop("mse"))
    best = table.loc[table["rmse"].idxmin()]
    strength = None if np.isnan(best["brand_ridge"]) else float(best["brand_ridge"])
    return Settings(float(best["share_power"]), strength), table


def holdout(panel: Panel, brand_ridge: float | None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Score every candidate on the last 8 weeks. Returns weekly predictions and a summary."""
    train, test = panel.rows_before(HORIZON_WEEKS), panel.window(HORIZON_WEEKS)
    full = design_matrix(panel)
    target = panel.target
    season_only = panel.season
    gram = season_only[train].T @ season_only[train] + 5 * np.eye(season_only.shape[1])
    season_fit = np.linalg.solve(gram, season_only[train].T @ target[train])
    candidates = {
        "naive": np.zeros(test.sum()),
        "seasonal": season_only[test] @ season_fit,
        "pooled": predict(fit(panel, full, train, None), panel, full, test),
        "partially_pooled": predict(fit(panel, full, train, brand_ridge), panel, full, test),
    }
    weekly = pd.DataFrame({"brand": panel.brand[test], "week": panel.week[test], "actual": target[test]})
    summary = []
    naive_by_brand = None
    for name, prediction in candidates.items():
        weekly[name] = prediction
        error = pd.Series(percent_error(prediction, target[test]))
        by_brand = error.groupby(weekly["brand"].to_numpy()).median()
        naive_by_brand = by_brand if naive_by_brand is None else naive_by_brand
        summary.append(
            {
                "candidate": name,
                "median_ape": error.median(),
                "mean_ape": error.mean(),
                "share_brands_better_than_naive": float((by_brand < naive_by_brand).mean()),
            }
        )
    return weekly, pd.DataFrame(summary)


def calibration(weekly: pd.DataFrame, bins: int = 5) -> pd.DataFrame:
    """Group holdout weeks by predicted change and compare with what happened."""
    grouped = weekly.assign(bin=pd.qcut(weekly["partially_pooled"], bins, labels=False))
    table = grouped.groupby("bin").agg(
        n_weeks=("actual", "size"),
        predicted_change=("partially_pooled", lambda x: float(np.expm1(x.median()))),
        actual_change=("actual", lambda x: float(np.expm1(x.median()))),
    )
    return table.reset_index()


SPECIFICATIONS = {
    "spend_season": {"promo": False},
    "plus_promotions": {"promo": True},
    "plus_unpaid_visits": {"promo": True, "visits": True},
    "plus_next_week_spend": {"promo": True, "visits": True, "next_week": True},
}


def specification_ladder(panel: Panel) -> pd.DataFrame:
    """Shared spend coefficients under each specification, with intervals over brands."""
    records = []
    complete = ~np.isnan(panel.next_week_spend).any(axis=1)
    for name, options in SPECIFICATIONS.items():
        rows = complete if options.get("next_week") else np.ones(len(panel.target), dtype=bool)
        design = np.nan_to_num(design_matrix(panel, **options))
        weights = draw_block_weights(panel, rows, BOOTSTRAP_DRAWS, SEED, resample="brands")
        point = fit(panel, design, rows, None).shared
        low, high = interval(np.stack([f.shared for f in refit(panel, design, rows, weights, None)]))
        for column, group in enumerate(GROUPS):
            records.append((name, "same_week", group, point[column], low[column], high[column]))
            if options.get("next_week"):
                lead = len(GROUPS) + column
                records.append((name, "next_week", group, point[lead], low[lead], high[lead]))
    return pd.DataFrame(
        records, columns=["specification", "timing", "channel_group_key", "estimate", "low", "high"]
    )


def replication(panel: Panel, rows: np.ndarray, brand_ridge: float, draws: int, seed: int) -> pd.DataFrame:
    """Learn how each brand differs from the average in half of the quarters, test it in the other.

    A slope of 1 means that the differences come back at full strength, 0 that they were noise.
    """
    design = design_matrix(panel)
    n_brands = len(panel.brands)
    rng = np.random.default_rng(seed)
    records = []
    for parity, name in ((0, "even quarters to odd quarters"), (1, "odd quarters to even quarters")):
        learn, judge = rows & (panel.block % 2 == parity), rows & (panel.block % 2 != parity)
        own = fit(panel, design, learn, brand_ridge).deviation
        difference = np.einsum("ij,ij->i", panel.spend[:, :N_VARYING], own[panel.brand])
        extended = np.column_stack([design, difference])
        summary = moments(extended[judge], panel.target[judge], panel.brand[judge], n_brands)
        slope = fit_moments(summary, None).shared[-1]
        sample = [
            fit_moments(summary[rng.integers(0, n_brands, n_brands)], None).shared[-1] for _ in range(draws)
        ]
        low, high = interval(np.array(sample))
        records.append({"direction": name, "slope": float(slope), "low": float(low), "high": float(high)})
    return pd.DataFrame(records)


def adstock_sensitivity(weekly: pd.DataFrame, settings: Settings) -> pd.DataFrame:
    """Refit under other carry-over rates and record validation error and coefficients."""
    records = []
    start = TUNING_WINDOWS[0]
    for search, shopping, meta in itertools.product((0, 0.3, 0.5), (0, 0.3, 0.5), (0, 0.3, 0.6)):
        decay = {"search": search, "shopping_pmax": shopping, "meta": meta}
        panel = build_panel(
            weekly, {**decay, "display_video": 0.5, "tiktok": 0.4}, start, settings.share_power
        )
        design = design_matrix(panel)
        fitted = fit(panel, design, panel.rows_before(start), settings.brand_ridge)
        window = panel.window(start)
        error = predict(fitted, panel, design, window) - panel.target[window]
        records.append(
            {f"decay_{group}": decay[group] for group in OPTIMISED}
            | {"rmse": float(np.sqrt(np.mean(error**2)))}
            | {f"beta_{group}": float(fitted.shared[i]) for i, group in enumerate(OPTIMISED)}
        )
    return pd.DataFrame(records)

"""Turn weekly brand data into forecasting rows.

Each row asks the question a planner asks: "compared with the last 8 weeks, how much will sales
change in week h, given how much spend changes?". Working with changes removes everything that is
constant for a brand (its size, prices, reputation), which a model of levels would have to guess.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from .config import (
    ADSTOCK_DECAY,
    BASELINE_WEEKS,
    BLOCK_WEEKS,
    GROUPS,
    HORIZON_WEEKS,
    ORIGIN_STEP,
    TUNING_WINDOWS,
)

WEEKS_IN_YEAR = 52


@dataclass(frozen=True)
class Panel:
    """Forecasting rows for all brands. Every array has one entry (or row) per forecast week."""

    brand: np.ndarray  # position of the brand in `brands`
    week: np.ndarray  # position of the forecast week in the brand's history
    origin: np.ndarray  # first week of the forecast window
    n_weeks: np.ndarray  # length of the brand's history
    block: np.ndarray  # quarter-long block, the unit that the bootstrap resamples
    target: np.ndarray  # ln(net sales) minus ln(mean net sales of the baseline weeks)
    spend: np.ndarray  # change in saturated, carried-over spend times `weight`, per channel group
    next_week_spend: np.ndarray  # same for the week after the forecast week: the placebo
    promo: np.ndarray  # change in the discount rate
    visits: np.ndarray  # change in ln(1 + unpaid visits)
    season: np.ndarray  # change in week-of-year indicators
    brands: list[str]
    scale: np.ndarray  # (brands, groups) typical weekly spend while the channel is on
    weight: np.ndarray  # (brands, groups) how much a channel can matter, see `share_weight`

    def rows_before(self, weeks_from_end: int) -> np.ndarray:
        """Rows whose forecast week lies before the last `weeks_from_end` weeks of the brand."""
        return self.week < self.n_weeks - weeks_from_end

    def window(self, weeks_from_end: int) -> np.ndarray:
        """The forecast rows that start exactly `weeks_from_end` weeks before the brand's end."""
        return self.origin == self.n_weeks - weeks_from_end


def adstock(spend: np.ndarray, decay: float) -> np.ndarray:
    """Carry a share of advertising pressure into later weeks, keeping total spend unchanged."""
    carried = np.empty(len(spend), dtype=float)
    pressure = 0.0
    for position, value in enumerate(spend):
        pressure = value + decay * pressure
        carried[position] = pressure
    return carried * (1.0 - decay)


def typical_spend(spend: np.ndarray) -> float:
    """Mean weekly spend over the weeks when the channel is on, or 0 if it never is."""
    active = spend[spend > 0]
    return float(active.mean()) if len(active) else 0.0


def saturate(spend: np.ndarray, scale: np.ndarray | float) -> np.ndarray:
    """ln(1 + spend / scale): each extra dollar adds less than the one before. 0 without a scale."""
    used = np.asarray(scale) > 0
    return np.where(used, np.log1p(spend / np.where(used, scale, 1.0)), 0.0)


def share_weight(scale: np.ndarray, power: float) -> np.ndarray:
    """(share of the brand's budget) ** power, scaled to average 1 over the brands using a channel.

    With power 0, a 10% change in Meta spend moves sales by the same percentage whether Meta is 5%
    or 80% of the budget. That flatters small budgets: their dollars would look many times stronger.
    With power 1, the default assumption is that a dollar works equally well in both.
    """
    share = scale / scale.sum(axis=1, keepdims=True)
    weight = np.where(scale > 0, np.where(scale > 0, share, 1.0) ** power, 0.0)
    return weight / np.array([column[column > 0].mean() if column.any() else 1.0 for column in weight.T])


def forecast_origins(n_weeks: int) -> list[int]:
    """Origins every few weeks, always including the holdout and the validation windows."""
    regular = range(BASELINE_WEEKS, n_weeks - HORIZON_WEEKS, ORIGIN_STEP)
    fixed = {n_weeks - start for start in (HORIZON_WEEKS, *TUNING_WINDOWS)}
    return sorted(set(regular) | {origin for origin in fixed if origin >= BASELINE_WEEKS})


def build_panel(
    weekly: pd.DataFrame,
    decay: dict[str, float] = ADSTOCK_DECAY,
    exclude_from_scale: int = HORIZON_WEEKS,
    share_power: float = 1.0,
) -> Panel:
    """Build the forecasting rows from `mart_model_input_weekly`.

    `exclude_from_scale` keeps the last weeks out of the saturation scale and the budget shares, so
    that nothing about a test window, not even its spend level, reaches the features.
    """
    columns: dict[str, list] = {
        name: []
        for name in [
            *("brand", "week", "origin", "n_weeks", "block", "target"),
            *("spend", "next_week_spend", "promo", "visits", "season"),
        ]
    }
    brands, scales = [], []
    for brand_key, history in weekly.groupby("brand_key", sort=True):
        n_weeks = len(history)
        if n_weeks < 3 * HORIZON_WEEKS:
            continue
        spend = history[[f"spend_{group}_local" for group in GROUPS]].to_numpy(dtype=float)
        scale = np.array([typical_spend(column) for column in spend[: n_weeks - exclude_from_scale].T])
        carried = np.column_stack([adstock(spend[:, i], decay[group]) for i, group in enumerate(GROUPS)])
        plain = saturate(spend, scale)
        next_week = np.vstack([plain[1:], np.full(len(GROUPS), np.nan)])
        sales = history["net_sales_local"].clip(lower=1).to_numpy()
        week_of_year = history["week_start_date"].dt.isocalendar().week.clip(upper=WEEKS_IN_YEAR)

        origins = np.array(forecast_origins(n_weeks))
        origin = np.repeat(origins, HORIZON_WEEKS)
        week = (origins[:, None] + np.arange(HORIZON_WEEKS)).ravel()

        def baseline(values: np.ndarray, first: np.ndarray = origin - BASELINE_WEEKS) -> np.ndarray:
            """Mean over the 8 weeks before the forecast origin."""
            return sliding_window_view(values, BASELINE_WEEKS, axis=0).mean(axis=-1)[first]

        def change(values: np.ndarray, week: np.ndarray = week, baseline=baseline) -> np.ndarray:
            return values[week] - baseline(values)

        columns["brand"].append(np.full(len(week), len(brands)))
        columns["week"].append(week)
        columns["origin"].append(origin)
        columns["n_weeks"].append(np.full(len(week), n_weeks))
        columns["block"].append(origin // BLOCK_WEEKS)
        columns["target"].append(np.log(sales[week] / baseline(sales)))
        columns["spend"].append(change(saturate(carried, scale)))
        columns["next_week_spend"].append(next_week[week] - baseline(plain))
        columns["promo"].append(change(history["discount_rate"].fillna(0).to_numpy()))
        columns["visits"].append(change(np.log1p(history["unpaid_visits"].to_numpy(dtype=float))))
        columns["season"].append(change(np.eye(WEEKS_IN_YEAR)[week_of_year.to_numpy(dtype=int) - 1]))
        brands.append(brand_key)
        scales.append(scale)
    arrays = {name: np.concatenate(parts) for name, parts in columns.items()}
    scale = np.vstack(scales)
    weight = share_weight(scale, share_power)
    for name in ("spend", "next_week_spend"):
        arrays[name] = arrays[name] * weight[arrays["brand"]]
    return Panel(**arrays, brands=brands, scale=scale, weight=weight)

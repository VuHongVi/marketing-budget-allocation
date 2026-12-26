"""Synthetic brands with known answers, so that a right estimate can be told from a wrong one.

In real data nobody knows the true effect of advertising. Here we choose it, let budgets chase demand
the way automated bidding does, and check which method finds the truth.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import ADSTOCK_DECAY, GROUPS, OPTIMISED
from .features import adstock, build_panel, saturate, typical_spend
from .natural_experiments import build_market, find_switches, ordinary_rows
from .policy import Estimator

TRUE_SLOPES = {"search": 0.15, "shopping_pmax": 0.35, "meta": 0.25, "display_video": 0.0, "tiktok": 0.0}
SWITCH_LENGTH = 14  # weeks a channel stays off after a manager stops it


def simulate(
    demand_following: float = 0.0, n_brands: int = 60, n_weeks: int = 120, seed: int = 1
) -> pd.DataFrame:
    """Weekly data in the shape of mart_model_input_weekly.

    Hidden demand moves sales. `demand_following` sets how strongly the three main channels spend
    into that same demand, the way automated bidding does. At 0 the spend is independent of demand;
    above 0 an ordinary regression gives advertising credit for sales that would have come anyway.

    Every brand also stops one or two channels for a while, for reasons unrelated to demand.
    """
    rng = np.random.default_rng(seed)
    frames = []
    for brand in range(n_brands):
        demand = np.zeros(n_weeks)
        for week in range(1, n_weeks):
            demand[week] = 0.8 * demand[week - 1] + rng.normal(0, 0.15)
        frame = pd.DataFrame(
            {
                "brand_key": f"brand_{brand:02d}",
                "week_start_date": pd.date_range("2022-01-03", periods=n_weeks, freq="7D"),
                "week_index": np.arange(1, n_weeks + 1),
                "discount_rate": rng.uniform(0.05, 0.15, n_weeks),
                "usd_per_unit": 1.0,
            }
        )
        log_sales = np.log(rng.uniform(2e4, 2e5)) + demand + rng.normal(0, 0.03, n_weeks)
        starts = rng.integers(0, 14, 3) + [16, 48, 80]  # every brand has its own dates
        stopped = dict(zip(rng.permutation(OPTIMISED)[: rng.integers(1, 3)], starts, strict=False))
        for group in GROUPS:
            wander = np.zeros(n_weeks)
            for week in range(1, n_weeks):
                wander[week] = 0.85 * wander[week - 1] + rng.normal(0, 0.2)
            follows = demand_following * demand if group in OPTIMISED else 0.0
            spend = rng.uniform(800, 4000) * np.exp(wander + follows)
            if group in stopped:
                spend[stopped[group] : stopped[group] + SWITCH_LENGTH] = 0.0
            frame[f"spend_{group}_local"] = spend
            pressure = saturate(adstock(spend, ADSTOCK_DECAY[group]), typical_spend(spend))
            log_sales = log_sales + TRUE_SLOPES[group] * pressure
        frame["net_sales_local"] = np.exp(log_sales)
        frame["unpaid_visits"] = np.round(1000 * np.exp(0.3 * demand + rng.normal(0, 0.1, n_weeks)))
        frames.append(frame)
    return pd.concat(frames, ignore_index=True)


def check(levels: tuple[float, ...] = (0.0, 0.5, 1.0), seeds: range = range(1, 5)) -> pd.DataFrame:
    """Average estimate per channel, before and after calibration, next to the true effect."""
    records = []
    for level in levels:
        for seed in seeds:
            weekly = simulate(demand_following=level, seed=seed)
            panel = build_panel(weekly, exclude_from_scale=0, share_power=0.0)
            switches = find_switches(build_market(weekly, panel))
            estimator = Estimator(panel, switches, ordinary_rows(panel, switches), brand_ridge=None)
            regression = estimator.average.elasticity(panel).mean(axis=0)
            for i, group in enumerate(OPTIMISED):
                calibrated = regression[i] * estimator.calibration.ratio[i]
                records.append((level, seed, group, TRUE_SLOPES[group], regression[i], calibrated))
    columns = ["demand_following", "seed", "channel_group_key", "truth", "regression", "calibrated"]
    table = pd.DataFrame(records, columns=columns)
    keys = ["demand_following", "channel_group_key"]
    return table.drop(columns="seed").groupby(keys, sort=False).mean().reset_index()

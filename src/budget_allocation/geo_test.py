"""Can a country holdout confirm the Meta estimate, and how long must it run?

The test pauses Meta in one country and keeps it on in the brand's other countries. Its precision
does not have to be assumed: replaying the same comparison on past weeks, when nothing was paused,
shows how large a difference appears by chance. The smallest effect the test can detect follows from
that spread.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm

TEST_LENGTHS = [2, 4, 6, 8]
RECOMMENDED_WEEKS = 4
BASELINE_WEEKS = 8
MIN_WEEKLY_ORDERS = 50
MIN_REPLAYS = 20
MIN_RELATIVE_INTENSITY = 0.5  # the test country must spend at least half the brand's Meta per order
# Two-sided 5% significance and 80% power: 1.96 + 0.84 standard errors.
DETECTION_FACTOR = 2.80


def replay_effects(treated: np.ndarray, controls: np.ndarray, test_weeks: int) -> np.ndarray:
    """Difference-in-differences of log orders for every past start week with no intervention.

    `treated` holds weekly orders of one country, `controls` one column per comparison country.
    The control series is the total of the comparison countries.
    """
    comparison = controls.sum(axis=1)
    effects = []
    for start in range(BASELINE_WEEKS, len(treated) - test_weeks + 1):
        before, during = slice(start - BASELINE_WEEKS, start), slice(start, start + test_weeks)
        change = np.log(treated[during].mean() / treated[before].mean())
        expected = np.log(comparison[during].mean() / comparison[before].mean())
        effects.append(change - expected)
    return np.array(effects)


def minimum_detectable_drop(spread: float) -> float:
    """Smallest relative drop in orders that the test detects, from the spread of replays."""
    return float(1 - np.exp(-DETECTION_FACTOR * spread))


def power(expected_drop: float, spread: float) -> float:
    """Chance that a two-sided 5% test finds the expected drop."""
    return float(norm.cdf(abs(np.log(1 - expected_drop)) / spread - norm.ppf(0.975)))


def design_table(geo_weekly: pd.DataFrame, brands: pd.DataFrame) -> pd.DataFrame:
    """Score every brand, country and test length on the last two years of data.

    `brands` is indexed by brand_key and holds `expected_drop` (the share of sales the model credits
    to Meta) and `order_value_usd`. Only brands with a meaningful Meta budget should be passed in.
    """
    records = []
    for brand_key, rows in geo_weekly.groupby("brand_key"):
        if brand_key not in brands.index:
            continue
        orders = rows.pivot(index="week_start_date", columns="territory_key", values="orders")
        spend = rows.pivot(index="week_start_date", columns="territory_key", values="meta_spend_usd")
        orders = orders.iloc[-104:]
        orders = orders.loc[:, orders.notna().mean() > 0.9].dropna()
        orders = orders.loc[:, orders.median() >= MIN_WEEKLY_ORDERS]
        if orders.shape[1] < 2:
            continue
        recent_orders = orders.iloc[-26:].mean()
        recent_spend = spend.loc[orders.index[-26:], orders.columns].mean()
        intensity = recent_spend / recent_orders
        brand_intensity = recent_spend.sum() / recent_orders.sum()
        for country in orders.columns:
            if not intensity[country] >= MIN_RELATIVE_INTENSITY * brand_intensity:
                continue
            controls = orders.drop(columns=country).to_numpy(dtype=float)
            for length in TEST_LENGTHS:
                effects = replay_effects(orders[country].to_numpy(dtype=float), controls, length)
                if len(effects) < MIN_REPLAYS:
                    continue
                spread = float(np.sqrt(np.mean(effects**2)))
                expected = float(brands.loc[brand_key, "expected_drop"])
                records.append(
                    {
                        "brand_key": brand_key,
                        "territory_key": country,
                        "test_weeks": length,
                        "n_replays": len(effects),
                        "n_control_countries": controls.shape[1],
                        "weekly_orders": float(recent_orders[country]),
                        "weekly_meta_spend_usd": float(recent_spend[country]),
                        "weekly_sales_at_risk_usd": float(
                            recent_orders[country] * expected * brands.loc[brand_key, "order_value_usd"]
                        ),
                        "spread": spread,
                        "minimum_detectable_drop": minimum_detectable_drop(spread),
                        "expected_drop": expected,
                        "power": power(expected, spread),
                    }
                )
    return pd.DataFrame(records)


def pooled_design(table: pd.DataFrame) -> pd.DataFrame:
    """Run the same test in several brands at once and average the effects.

    Takes one country per brand: the most precise one, and the one with fewer sales at risk when two
    countries are equally precise. Brands are added from the most to the least precise. Independent
    brands average out their noise: the spread of the mean is the root of the summed variances over
    the number of brands.
    """
    records = []
    for length, rows in table.groupby("test_weeks"):
        best = rows.sort_values(["spread", "weekly_sales_at_risk_usd"]).drop_duplicates("brand_key")
        for n_brands in range(1, len(best) + 1):
            chosen = best.head(n_brands)
            spread = float(np.sqrt((chosen["spread"] ** 2).sum()) / n_brands)
            expected = float(1 - np.exp(np.log(1 - chosen["expected_drop"]).mean()))
            records.append(
                {
                    "test_weeks": int(length),
                    "n_brands": n_brands,
                    "minimum_detectable_drop": minimum_detectable_drop(spread),
                    "expected_drop": expected,
                    "power": power(expected, spread),
                    "weekly_meta_spend_usd": float(chosen["weekly_meta_spend_usd"].sum()),
                    "weekly_sales_at_risk_usd": float(chosen["weekly_sales_at_risk_usd"].sum()),
                }
            )
    return pd.DataFrame(records)

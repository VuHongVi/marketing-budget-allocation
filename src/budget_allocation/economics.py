"""From coefficients to money: what does the next dollar in each channel bring?"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .config import GROUPS, MIN_AD_SHARE, MIN_SPEND_SHARE, OPTIMISED, PLANNING_WEEKS
from .features import Panel


def planning_baseline(weekly: pd.DataFrame, panel: Panel) -> tuple[pd.DataFrame, np.ndarray, np.ndarray]:
    """Average week of each brand over its last 52 complete weeks, in US dollars.

    Returns the brand table, weekly spend per channel group and the saturation scale in dollars.
    """
    recent = weekly[weekly["weeks_from_end"] <= PLANNING_WEEKS]
    recent = recent[recent["brand_key"].isin(panel.brands)].copy()
    recent["net_sales_usd"] = recent["net_sales_local"] * recent["usd_per_unit"]
    for group in GROUPS:
        recent[f"spend_{group}_usd"] = recent[f"spend_{group}_local"] * recent["usd_per_unit"]
    grouped = recent.groupby("brand_key", sort=True)
    spend = grouped[[f"spend_{group}_usd" for group in GROUPS]].mean().to_numpy()
    rate = grouped["usd_per_unit"].mean().to_numpy()
    baseline = pd.DataFrame(
        {
            "brand_key": panel.brands,
            "planning_start_date": grouped["week_start_date"].min().to_numpy(),
            "planning_weeks": grouped.size().to_numpy(),
            "weekly_orders": grouped["orders"].mean().to_numpy(),
            "weekly_net_sales_usd": grouped["net_sales_usd"].mean().to_numpy(),
            "weekly_spend_usd": spend.sum(axis=1),
        }
    )
    return baseline, spend, panel.scale * rate[:, None]


def can_be_moved(spend: np.ndarray, net_sales: np.ndarray) -> np.ndarray:
    """(brands, optimised groups) channels that hold a real share of a budget that is itself real.

    Effects are percentages of sales. For a brand that spends next to nothing on ads, even a small
    percentage is a fortune per dollar, so its return would be an artefact of the model.
    """
    total = spend.sum(axis=1, keepdims=True)
    share = np.divide(spend, total, out=np.zeros_like(spend), where=total > 0)
    return (share[:, : len(OPTIMISED)] >= MIN_SPEND_SHARE) & (total >= MIN_AD_SHARE * net_sales[:, None])


def marginal_roas(
    slope: np.ndarray, net_sales: np.ndarray, spend: np.ndarray, scale: np.ndarray
) -> np.ndarray:
    """Extra net sales per extra dollar at the current spend level. NaN where a channel is unused.

    Sales follow (1 + spend / scale) ** slope, so the derivative is slope * sales / (scale + spend).
    """
    pressure = np.where(scale > 0, scale + spend, np.nan)
    return slope * net_sales[:, None] / pressure


def relative_sales(
    slope: np.ndarray, spend: np.ndarray, new_spend: np.ndarray, scale: np.ndarray
) -> np.ndarray:
    """Sales under the new spend as a multiple of current sales, one value per brand."""
    used = scale > 0
    safe_scale = np.where(used, scale, 1.0)
    ratio = np.log((safe_scale + new_spend) / (safe_scale + spend))
    return np.exp(np.where(used, slope * ratio, 0.0).sum(axis=-1))


def transfer(spend: np.ndarray, movable: np.ndarray, cap: float, direction: np.ndarray) -> np.ndarray:
    """Move money between Meta and Shopping + PMax in brands that use both.

    `direction` is +1 to move towards Shopping and -1 to move towards Meta. The amount is `cap` of
    the smaller of the two budgets, so neither channel ever changes by more than `cap`.
    """
    shopping, meta = OPTIMISED.index("shopping_pmax"), OPTIMISED.index("meta")
    both = movable[:, meta] & movable[:, shopping]
    moved = np.where(both, cap * np.minimum(spend[:, meta], spend[:, shopping]) * direction, 0.0)
    plan = spend.copy()
    plan[:, meta] -= moved
    plan[:, shopping] += moved
    return plan


def single_rule(spend: np.ndarray, movable: np.ndarray, cap: float) -> np.ndarray:
    """What the average suggests: every brand moves Meta money to Shopping + PMax."""
    return transfer(spend, movable, cap, np.ones(len(spend)))


def balance_rule(spend: np.ndarray, movable: np.ndarray, cap: float) -> np.ndarray:
    """One sentence, no model: move money from the larger of the two channels to the smaller."""
    shopping, meta = OPTIMISED.index("shopping_pmax"), OPTIMISED.index("meta")
    return transfer(spend, movable, cap, np.where(spend[:, meta] > spend[:, shopping], 1.0, -1.0))

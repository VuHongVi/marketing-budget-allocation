"""Check the model against moments when a channel of a brand nearly stopped or came back.

In ordinary weeks, budgets follow demand: automated bidding spends more when more people search. A
regression then credits advertising with sales that would have come anyway. A switch is different. One
channel nearly stops, or comes back, from one week to the next. That is a decision more often than a
reaction to demand, so the change in sales afterwards is closer to the effect of the advertising.

It is still no clean experiment. "Off" means at most 20% of the spend on the other side of the switch,
not zero, and the rest of the budget may move by a factor of up to 1.5. Both enter with the size they
really had: the effect expected at a switch adds up the actual changes of all three steerable
channels. robustness.py shows what stricter definitions of "off" do to the plan.

The slopes are therefore learned from ordinary weeks only, the switches are held back, and the ratio
between observed and predicted effects at the switches corrects the slopes.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .config import ADSTOCK_DECAY, BASELINE_WEEKS, GROUPS, OPTIMISED
from .features import Panel, adstock, saturate

WINDOW = 4  # compare 4 weeks before the switch with 4 weeks after
OFF_LEVEL = 0.2  # "off" means at most 20% of the spend on the other side of the switch
MIN_SHARE = 0.10  # the channel held at least 10% of the brand's budget while it was on
OTHER_CHANNELS = 0.5  # the rest of the budget stayed within a factor of 1.5
MIN_CONTROLS = 10  # brands needed for the comparison in the same calendar weeks
STUDY_WEEKS = range(-8, 8)


@dataclass(frozen=True)
class History:
    """Weekly arrays of one brand."""

    spend: np.ndarray  # (weeks, groups) local currency
    pressure: np.ndarray  # saturated, carried-over spend, same shape
    first_week: int  # position of the brand's first week in the shared calendar


@dataclass(frozen=True)
class Market:
    """All brands on one calendar, so that each can be compared with the others."""

    sales: np.ndarray  # (calendar weeks, brands), NaN outside a brand's history
    histories: list[History]


def build_market(weekly: pd.DataFrame, panel: Panel) -> Market:
    kept = weekly[weekly["brand_key"].isin(panel.brands)]
    sales = kept.pivot(index="week_start_date", columns="brand_key", values="net_sales_local")
    sales = sales[panel.brands].clip(lower=1)
    calendar = {week: position for position, week in enumerate(sales.index)}
    histories = []
    for position, (_, rows) in enumerate(kept.groupby("brand_key", sort=True)):
        spend = np.column_stack([rows[f"spend_{g}_local"].to_numpy(dtype=float) for g in GROUPS])
        pressure = np.column_stack(
            [
                saturate(adstock(spend[:, i], ADSTOCK_DECAY[g]), panel.scale[position, i])
                for i, g in enumerate(GROUPS)
            ]
        )
        histories.append(History(spend, pressure, calendar[rows["week_start_date"].iloc[0]]))
    return Market(sales.to_numpy(), histories)


def relative_change(sales: np.ndarray, brand: int, before: slice, after: slice, busy: np.ndarray) -> float:
    """Log change of one brand's sales minus the median change of the control brands.

    Controls are all other brands with complete sales in both windows, except the `busy` ones, which
    switched a channel themselves around the same time.
    """
    first, second = sales[before], sales[after]
    complete = ~np.isnan(first).any(axis=0) & ~np.isnan(second).any(axis=0)
    controls = complete & ~busy
    controls[brand] = False
    if not complete[brand] or controls.sum() < MIN_CONTROLS:
        return np.nan
    change = np.full(sales.shape[1], np.nan)
    change[complete] = np.log(second[:, complete].mean(axis=0) / first[:, complete].mean(axis=0))
    return float(change[brand] - np.median(change[controls]))


def switch_weeks(
    spend: np.ndarray, channel: int, window: int, others: float, off_level: float = OFF_LEVEL
) -> list[tuple[int, str]]:
    """Weeks where `channel` went off or on while the rest stayed within a factor of 1 + `others`."""
    total = spend.sum(axis=1)
    rest = total - spend[:, channel]
    found = []
    for week in range(window, len(spend) - window + 1):
        before, after = slice(week - window, week), slice(week, week + window)
        level_before, level_after = spend[before, channel].mean(), spend[after, channel].mean()
        rest_before, rest_after = rest[before].mean(), rest[after].mean()
        off = level_before > 0 and level_after <= off_level * level_before
        on = level_after > 0 and level_before <= off_level * level_after
        if not (off or on):
            continue
        if max(level_before, level_after) < MIN_SHARE * total[before if off else after].mean():
            continue
        if (rest_before == 0) != (rest_after == 0):
            continue
        if rest_before > 0 and abs(np.log(rest_after / rest_before)) > np.log(1 + others):
            continue
        found.append((week, "off" if off else "on", abs(level_after - level_before)))
    # Neighbouring weeks describe the same switch: keep the one with the largest step in spend.
    switches = []
    while found:
        cluster = [item for item in found if item[0] - found[0][0] < window]
        week, kind, _ = max(cluster, key=lambda item: item[2])
        switches.append((week, kind))
        found = [item for item in found if item[0] >= week + window]
    return switches


def find_switches(
    market: Market, window: int = WINDOW, others: float = OTHER_CHANNELS, off_level: float = OFF_LEVEL
) -> pd.DataFrame:
    """All switches of the three steerable channels, with the sales change that followed."""
    found = [
        (brand, channel, week, kind)
        for brand, history in enumerate(market.histories)
        for channel in range(len(OPTIMISED))
        for week, kind in switch_weeks(history.spend, channel, window, others, off_level)
    ]
    calendar = np.zeros((len(market.sales), len(market.histories)), dtype=bool)
    for brand, _, week, _ in found:
        calendar[market.histories[brand].first_week + week, brand] = True

    def busy_between(first: int, last: int) -> np.ndarray:
        return calendar[max(first, 0) : last].any(axis=0)

    records = []
    for brand, channel, week, kind in found:
        history = market.histories[brand]
        now = history.first_week + week
        before, after = slice(now - window, now), slice(now, now + window)
        busy = busy_between(now - window + 1, now + window)
        effect = relative_change(market.sales, brand, before, after, busy)
        if np.isnan(effect):
            continue
        trend = np.nan
        if week >= 2 * window:
            earlier = slice(now - 2 * window, now - window)
            busy = busy_between(now - 2 * window + 1, now)
            trend = relative_change(market.sales, brand, earlier, before, busy)
        shift = history.pressure[week : week + window].mean(axis=0)
        shift = shift - history.pressure[week - window : week].mean(axis=0)
        records.append(
            {
                "brand": brand,
                "channel_group_key": OPTIMISED[channel],
                "direction": kind,
                "week": week,
                "calendar_week": now,
                "observed": effect,
                "trend_before": trend,
                **{f"shift_{g}": shift[i] for i, g in enumerate(OPTIMISED)},
            }
        )
    return pd.DataFrame(records)


def ordinary_rows(panel: Panel, switches: pd.DataFrame) -> np.ndarray:
    """Rows whose forecast week and baseline weeks stay clear of every switch of that brand."""
    keep = np.ones(len(panel.target), dtype=bool)
    for brand, week in zip(switches["brand"], switches["week"], strict=True):
        touches = (panel.week >= week - WINDOW) & (panel.origin - BASELINE_WEEKS < week + 2 * WINDOW)
        keep &= ~((panel.brand == brand) & touches)
    return keep


@dataclass(frozen=True)
class Calibration:
    """Observed effect divided by predicted effect, per channel."""

    ratio: np.ndarray  # after pooling across channels: this is what corrects the slopes
    own_ratio: np.ndarray  # each channel on its own
    own_error: np.ndarray  # standard error of own_ratio, clustered by brand


def expected_effects(switches: pd.DataFrame, elasticity: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """What the regression says each switch should have done to ln(sales).

    Returns the part caused by the switched channel and the total including the other channels.
    """
    shifts = switches[[f"shift_{group}" for group in OPTIMISED]].to_numpy()
    parts = shifts * elasticity[switches["brand"].to_numpy()]
    channel = switches["channel_group_key"].map(OPTIMISED.index).to_numpy()
    return parts[np.arange(len(parts)), channel], parts.sum(axis=1)


def calibrate(switches: pd.DataFrame, elasticity: np.ndarray, times: np.ndarray | None = None) -> Calibration:
    """Compare observed with expected effects per channel, then let the channels borrow strength.

    The switched channel's own expected effect is the instrument. The other channels are part of
    the expectation but not of the instrument, because their spend may still be following demand.

    Each channel alone has few switches. A random-effects average (DerSimonian and Laird) pulls the
    three ratios together when their differences are no larger than chance, and leaves them apart
    when the data show that they really differ.

    `times` says how often each brand counts, which is how the bootstrap resamples brands together
    with all their switches.
    """
    instrument, expected = expected_effects(switches, elasticity)
    n_brands, n_channels = len(elasticity), len(OPTIMISED)
    times = np.ones(n_brands) if times is None else times
    channel = switches["channel_group_key"].map(OPTIMISED.index).to_numpy()
    cell = switches["brand"].to_numpy() * n_channels + channel

    def total(values: np.ndarray) -> np.ndarray:
        return np.bincount(cell, values, n_brands * n_channels).reshape(n_brands, n_channels)

    cross, size = total(instrument * switches["observed"].to_numpy()), total(instrument * expected)
    own = (times @ cross) / (times @ size)
    error = np.sqrt(times @ (cross - own * size) ** 2) / np.abs(times @ size)

    weight = 1 / error**2
    centre = (weight @ own) / weight.sum()
    excess = weight @ (own - centre) ** 2 - (n_channels - 1)
    between = max(0.0, excess / (weight.sum() - (weight**2).sum() / weight.sum()))
    if between == 0:
        ratio = np.full(n_channels, centre)
    else:
        outer = 1 / (error**2 + between)
        centre = (outer @ own) / outer.sum()
        ratio = (own * weight + centre / between) / (weight + 1 / between)
    return Calibration(np.clip(ratio, 0.0, None), own, error)


def event_study(market: Market, switches: pd.DataFrame, draws: int, seed: int) -> pd.DataFrame:
    """Average path of sales around the switches, as if every switch were a switch-off.

    Each week is relative to the 4 weeks before the switch and to the other brands in the same
    calendar week. A flat line before week 0 means the brands were not already drifting.
    """
    log_sales = np.log(market.sales)
    paths, brands = [], []
    for brand, now, kind in zip(
        switches["brand"], switches["calendar_week"], switches["direction"], strict=True
    ):
        weeks = np.array([now + step for step in STUDY_WEEKS])
        if weeks[0] < 0 or weeks[-1] >= len(log_sales):
            continue
        base = np.log(market.sales[now - WINDOW : now].mean(axis=0))
        relative = log_sales[weeks] - base
        others = np.delete(relative, brand, axis=1)
        if np.isnan(relative[:, brand]).any():
            continue
        path = relative[:, brand] - np.nanmedian(others, axis=1)
        paths.append(path if kind == "off" else -path)
        brands.append(brand)
    paths, brands = np.array(paths), np.array(brands)
    rng = np.random.default_rng(seed)
    unique = np.unique(brands)
    members = [np.flatnonzero(brands == b) for b in unique]
    sample = np.array(
        [
            paths[np.concatenate([members[i] for i in rng.integers(0, len(unique), len(unique))])].mean(
                axis=0
            )
            for _ in range(draws)
        ]
    )
    return pd.DataFrame(
        {
            "week_from_switch": list(STUDY_WEEKS),
            "sales_change": np.expm1(paths.mean(axis=0)),
            "change_low": np.expm1(np.quantile(sample, 0.025, axis=0)),
            "change_high": np.expm1(np.quantile(sample, 0.975, axis=0)),
            "n_switches": len(paths),
        }
    )

"""Does the headline survive stricter questions? The answers go to results/robustness.json.

Run:  python -m budget_allocation.robustness [target.json]     after python -m budget_allocation

1. How clean are the switches, and what is the plan worth when "off" gets a stricter or looser meaning?
2. How much of the gain on unseen quarters comes from one shop?
3. What would spending less do for profit?
4. What can a first round in the largest shops show?
5. What does the Meta test see when the true drop is smaller than the expected one?

It uses the functions, the settings and the seed of the main run. The row for the published definition
of a switch therefore repeats the numbers of results/metrics.json. The input is the same too: two tables
of the warehouse, and the settings and the test design that the main run saved in results/metrics.json.
"""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable
from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd

from .config import METRICS, OPTIMISED, RECOMMENDED_CAP, ROBUSTNESS
from .data import read_table
from .economics import can_be_moved, marginal_roas, planning_baseline
from .features import build_panel
from .geo_test import DETECTION_FACTOR, minimum_detectable_drop, power
from .model import N_VARYING, interval
from .natural_experiments import (
    OFF_LEVEL,
    WINDOW,
    Market,
    build_market,
    find_switches,
    ordinary_rows,
    relative_change,
)
from .optimiser import allocate_all
from .pipeline import BREAK_EVEN
from .policy import Estimator, Money, score_on_unseen_quarters

OFF_LEVELS = [OFF_LEVEL, 0.10, 0.05]  # the published definition first, then two stricter ones
OTHER_OFF_LEVELS = [0.15, 0.25, 0.30, 0.40]  # every other limit that was tried
CUT = RECOMMENDED_CAP  # a cut takes as much from a channel as the plan may move
MARGIN = 1 / BREAK_EVEN  # gross margin, 40% of net sales
FIRST_ROUND_WEEKS = 8
MIN_FIRST_BRANDS = 8  # of the 11 largest: their histories end at different dates, so no week has them all
SMALLER_DROPS = [0.20, 0.17]  # where Meta only just pays for itself, and the average drop at the switches

Choice = Callable[[np.ndarray], np.ndarray]


def total(name: str, values: np.ndarray, draws: np.ndarray) -> dict[str, float]:
    """Sum over brands and its 95% interval, with the key names of results/metrics.json."""
    low, high = interval(draws.sum(axis=1))
    return {
        f"weekly_{name}_usd": float(values.sum()),
        f"{name}_low_usd": float(low),
        f"{name}_high_usd": float(high),
    }


def switch_quality(market: Market, switches: pd.DataFrame) -> dict:
    """Did the channel really stop, and did the rest of the budget hold still?"""
    left, moved = [], []
    for switch in switches.itertuples():
        spend, column = market.histories[switch.brand].spend, OPTIMISED.index(switch.channel_group_key)
        before = spend[switch.week - WINDOW : switch.week].mean(axis=0)
        after = spend[switch.week : switch.week + WINDOW].mean(axis=0)
        left.append(min(before[column], after[column]) / max(before[column], after[column]))
        rest_before, rest_after = before.sum() - before[column], after.sum() - after[column]
        moved.append(abs(rest_after / rest_before - 1) if rest_before > 0 else 0.0)
    left, moved = np.array(left), np.array(moved)
    return {
        "n_switches": len(switches),
        "n_fully_off": int((left == 0).sum()),
        "n_rest_moved_over_10pct": int((moved > 0.10).sum()),
        "n_rest_moved_over_20pct": int((moved > 0.20).sum()),
        "median_rest_change": float(np.median(moved)),
    }


def spend_options(money: Money, movable: np.ndarray) -> dict[str, Choice]:
    """Three ways to act on a set of effects: the plan with today's budget, and two smaller budgets."""
    meta = movable & (np.arange(N_VARYING) == OPTIMISED.index("meta"))

    def cut(channels: np.ndarray) -> np.ndarray:
        return np.where(channels, money.spend * (1 - CUT), money.spend)

    def below_break_even(effects: np.ndarray) -> np.ndarray:
        return movable & (marginal_roas(effects, money.net_sales, money.spend, money.scale) < BREAK_EVEN)

    return {
        "this_plan": partial(
            allocate_all, scales=money.scale, current=money.spend, movable=movable, cap=RECOMMENDED_CAP
        ),
        "cut_meta_everywhere": lambda effects: cut(meta),
        "cut_below_break_even": lambda effects: cut(below_break_even(effects)),
    }


def profit(money: Money, effects: np.ndarray, plan: np.ndarray) -> np.ndarray:
    """Extra gross profit per brand and week after the change in ad spend, for one set of effects or many."""
    return MARGIN * money.gain(effects, plan) - (plan - money.spend).sum(axis=1)


def profit_options(money: Money, movable: np.ndarray, effects: np.ndarray, draws: np.ndarray) -> dict:
    """What each option does to ad spend, net sales and gross profit, all per week."""
    table, samples = {}, {}
    for name, choose in spend_options(money, movable).items():
        plan = choose(effects)
        samples[name] = profit(money, draws, plan)
        table[name] = {
            # Whole cents, and + 0.0 turns the rounding dust of the plan into a plain zero.
            "weekly_spend_change_usd": round(float((plan - money.spend).sum()), 2) + 0.0,
            "weekly_net_sales_change_usd": float(money.gain(effects, plan).sum()),
            **total("profit", profit(money, effects, plan), samples[name]),
        }
    ahead = samples["cut_below_break_even"].sum(axis=1) > samples["this_plan"].sum(axis=1)
    table["cut_below_break_even"]["share_of_versions_ahead_of_plan"] = float(ahead.mean())
    return table


def gain_by_brand(gain: np.ndarray, draws: np.ndarray, names: list[str]) -> dict:
    """How many shops have a gain that is certain on its own, and how certain is the largest one?"""
    low, high = interval(draws)
    largest = int(gain.argmax())
    return {
        "n_brands_with_interval_above_zero": int((low > 0).sum()),
        "largest_brand": names[largest],
        "largest_gain_usd": float(gain[largest]),
        "largest_gain_low_usd": float(low[largest]),
        "largest_gain_high_usd": float(high[largest]),
    }


def unseen_by_brand(gain: np.ndarray, draws: np.ndarray, names: list[str]) -> dict:
    """Which shops carry the gain that the judge finds on unseen quarters?"""
    largest = int(gain.argmax())
    others = np.arange(len(gain)) != largest
    return {
        **total("gain", gain, draws),
        "n_brands_negative": int((gain < 0).sum()),
        "largest_brand": names[largest],
        "largest_brand_share": float(gain[largest] / gain.sum()),
        "without_largest_brand": total("gain", gain[others], draws[:, others]),
    }


def first_round(market: Market, money: Money, gain: np.ndarray, draws: np.ndarray, n_brands: int) -> dict:
    """What the largest shops of the plan should bring, and how far their sales drift without it.

    The drift replays the comparison a first round would be read from on every past week: the average
    change of these shops over 8 weeks against the 8 weeks before, relative to all other shops.
    """
    first = np.argsort(-gain)[:n_brands]
    busy = np.isin(np.arange(len(gain)), first)
    drifts = []
    for week in range(FIRST_ROUND_WEEKS, len(market.sales) - FIRST_ROUND_WEEKS + 1):
        before, after = slice(week - FIRST_ROUND_WEEKS, week), slice(week, week + FIRST_ROUND_WEEKS)
        changes = np.array([relative_change(market.sales, brand, before, after, busy) for brand in first])
        if np.isfinite(changes).sum() >= MIN_FIRST_BRANDS:
            drifts.append(np.nanmean(changes))
    drift = float(np.sqrt(np.mean(np.square(drifts))))
    return {
        "n_brands": n_brands,
        **total("gain", gain[first], draws[:, first]),
        "share_of_gain": float(gain[first].sum() / gain.sum()),
        "gain_share_of_net_sales": float(gain[first].sum() / money.net_sales[first].sum()),
        "usual_drift": drift,
        "smallest_visible_drop": minimum_detectable_drop(drift),
        "n_replays": len(drifts),
    }


def meta_test(design: dict) -> dict:
    """Chance that the recommended test sees the expected drop, and what is left of it for smaller drops.

    At the break-even drop the lost gross profit equals the ad spend saved, so Meta only just pays.
    """
    spread = -np.log(1 - design["minimum_detectable_drop"]) / DETECTION_FACTOR
    net_sales = design["weekly_sales_at_risk_usd"] / design["expected_drop"]
    drops = [design["expected_drop"], *SMALLER_DROPS]
    return {
        "break_even_drop": BREAK_EVEN * design["weekly_meta_spend_usd"] / net_sales,
        "power_by_drop": [{"true_drop": drop, "power": power(drop, spread)} for drop in drops],
    }


def by_channel(values: np.ndarray) -> dict[str, float]:
    return dict(zip(OPTIMISED, values.tolist(), strict=True))


def run(target: Path = ROBUSTNESS) -> dict:
    started = time.time()
    published = json.loads(METRICS.read_text(encoding="utf-8"))
    settings = published["validation"]
    weekly = read_table("mart_model_input_weekly", "brand_key, week_index")
    panel = build_panel(weekly, exclude_from_scale=0, share_power=settings["share_power"])
    labels = read_table("dim_brand", "brand_key").set_index("brand_key")["brand_label"]
    names = labels[panel.brands].tolist()
    market = build_market(weekly, panel)
    baseline, spend, scale = planning_baseline(weekly, panel)
    sales = baseline["weekly_net_sales_usd"].to_numpy()
    money, movable = Money(sales, spend, scale), can_be_moved(spend, sales)
    options = spend_options(money, movable)

    answers, by_off_level = {}, []
    for off_level in [*OFF_LEVELS, *OTHER_OFF_LEVELS]:
        switches = find_switches(market, off_level=off_level)
        estimator = Estimator(panel, switches, ordinary_rows(panel, switches), settings["brand_ridge"])
        effects, (draws, _) = estimator.calibrated(), estimator.draws()
        marginal = marginal_roas(effects, sales, money.spend, money.scale)
        profits = profit_options(money, movable, effects, draws)
        plan = options["this_plan"](effects)
        gain, gain_draws = money.gain(effects, plan), money.gain_draws(draws, plan)
        cut = profits["cut_below_break_even"]
        by_off_level.append(
            {
                "off_level": off_level,
                "n_switches": len(switches),
                "n_brands_with_switches": int(switches["brand"].nunique()),
                "ratio": by_channel(estimator.calibration.ratio),
                "median_next_dollar": by_channel(np.nanmedian(np.where(movable, marginal, np.nan), axis=0)),
                **total("gain", gain, gain_draws),
                "cut_below_break_even": {key: value for key, value in cut.items() if "profit" in key},
            }
        )
        answers[off_level] = switches, estimator, gain, gain_draws, profits

    switches, estimator, gain, gain_draws, profits = answers[OFF_LEVEL]
    halves = estimator.judged_halves()
    for name, choose in options.items():
        profits[name]["unseen_quarters"] = total(
            "profit", *score_on_unseen_quarters(halves, choose, partial(profit, money))
        )
    unseen = score_on_unseen_quarters(halves, options["this_plan"], money.gain)
    results = {
        "switches": switch_quality(market, switches),
        "by_off_level": by_off_level[: len(OFF_LEVELS)],
        "other_off_levels": by_off_level[len(OFF_LEVELS) :],
        "gain_by_brand": gain_by_brand(gain, gain_draws, names),
        "unseen_quarters": unseen_by_brand(*unseen, names),
        "spend_options": profits,
        "first_round": first_round(
            market, money, gain, gain_draws, published["recommended"]["n_brands_for_80pct_of_gain"]
        ),
        "meta_test": meta_test(published["geo_test"]["recommended"]),
    }
    target.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(f"done in {time.time() - started:.1f}s, results in {target}")
    return results


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:2]))

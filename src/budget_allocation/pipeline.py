"""Run the full analysis: validate, calibrate, optimise, judge, design the test, save the results.

Run:  python -m budget_allocation
"""

from __future__ import annotations

import json
import time
from concurrent.futures import Executor, ProcessPoolExecutor

import numpy as np
import pandas as pd

from . import economics, geo_test, natural_experiments, simulation, validation
from .config import (
    BOOTSTRAP_DRAWS,
    GROUPS,
    HORIZON_WEEKS,
    METRICS,
    OPTIMISED,
    RECOMMENDED_CAP,
    SEED,
    SHIFT_CAPS,
)
from .data import read_table, write_output
from .features import Panel, build_panel
from .model import N_VARYING, interval
from .optimiser import allocate_all
from .policy import Estimator, Money
from .validation import Settings

BREAK_EVEN = 2.5  # marginal ROAS that pays for itself when 40% of net sales is gross margin
EXPORTED_DRAWS = 200  # enough for a stable 95% interval in the Power BI simulator


def validate(weekly: pd.DataFrame) -> tuple[Settings, dict]:
    """Would the model have predicted weeks it never saw? The last 8 weeks are used only here."""
    settings, tuning = validation.tune(weekly)
    panel = build_panel(weekly, exclude_from_scale=HORIZON_WEEKS, share_power=settings.share_power)
    holdout_weekly, holdout_summary = validation.holdout(panel, settings.brand_ridge)
    by_fifth = validation.calibration(holdout_weekly)

    weeks = weekly[["brand_key", "week_index", "week_start_date"]]
    holdout_table = holdout_weekly.assign(
        brand_key=[panel.brands[i] for i in holdout_weekly["brand"]],
        week_index=holdout_weekly["week"] + 1,
    ).merge(weeks, on=["brand_key", "week_index"])
    columns = ["actual", "naive", "seasonal", "pooled", "partially_pooled"]
    write_output("holdout_weekly", holdout_table[["brand_key", "week_start_date", *columns]])
    write_output("holdout_summary", holdout_summary)
    write_output("holdout_calibration", by_fifth)
    write_output("tuning", tuning)

    return settings, {
        "share_power": settings.share_power,
        "brand_ridge": settings.brand_ridge,
        "holdout_weeks": len(holdout_weekly),
        "holdout": holdout_summary.set_index("candidate").to_dict("index"),
        "calibration": by_fifth.to_dict("records"),
    }


def summarise_adstock(sensitivity: pd.DataFrame) -> dict:
    """Does another assumption about carry-over change which channel has the largest effect?"""
    leader = sensitivity[[f"beta_{g}" for g in OPTIMISED]].idxmax(axis=1)
    return {
        "combinations": len(sensitivity),
        "same_leader_share": float((leader == leader.mode()[0]).mean()),
        "rmse_range": [float(sensitivity["rmse"].min()), float(sensitivity["rmse"].max())],
    }


def summarise_simulation(known_truth: pd.DataFrame) -> dict:
    """How far off is each method when spend chases demand and the truth is known?"""
    chasing = known_truth[known_truth["demand_following"] == known_truth["demand_following"].max()]
    return {
        "regression_over_truth": float((chasing["regression"] / chasing["truth"]).mean()),
        "calibrated_over_truth": float((chasing["calibrated"] / chasing["truth"]).mean()),
    }


def calibrate_on_switches(weekly: pd.DataFrame, panel: Panel, settings: Settings) -> tuple[Estimator, dict]:
    """Correct the regression with the moments when a channel was really switched off or on."""
    market = natural_experiments.build_market(weekly, panel)
    switches = natural_experiments.find_switches(market)
    ordinary = natural_experiments.ordinary_rows(panel, switches)
    estimator = Estimator(panel, switches, ordinary, settings.brand_ridge)

    _, expected = natural_experiments.expected_effects(switches, estimator.average.elasticity(panel))
    calendar = np.sort(weekly["week_start_date"].unique())
    write_output(
        "switches",
        pd.DataFrame(
            {
                "brand_key": [panel.brands[i] for i in switches["brand"]],
                "channel_group_key": switches["channel_group_key"],
                "direction": switches["direction"],
                "switch_week_start_date": calendar[switches["calendar_week"]],
                "observed_change": np.expm1(switches["observed"]),
                "regression_change": np.expm1(expected),
                "trend_before": np.expm1(switches["trend_before"]),
            }
        ),
    )
    study = natural_experiments.event_study(market, switches, BOOTSTRAP_DRAWS, SEED)
    write_output("event_study", study)

    sensitivity = []
    for window in (3, 4, 6):
        for others in (0.3, 0.5):
            found = natural_experiments.find_switches(market, window, others)
            rows = natural_experiments.ordinary_rows(panel, found)
            ratio = Estimator(panel, found, rows, settings.brand_ridge).calibration.ratio
            sensitivity.append((window, others, len(found), *ratio))
    sensitivity = pd.DataFrame(
        sensitivity, columns=["window_weeks", "other_channels_tolerance", "n_switches", *OPTIMISED]
    )
    write_output("switch_sensitivity", sensitivity)

    replication = validation.replication(panel, ordinary, settings.brand_ridge, BOOTSTRAP_DRAWS, SEED)
    write_output("replication", replication)
    after = study[study["week_from_switch"].between(1, 7)]["sales_change"].mean()
    return estimator, {
        "n_switches": len(switches),
        "n_brands_with_switches": int(switches["brand"].nunique()),
        "ordinary_row_share": float(ordinary.mean()),
        "average_change_weeks_1_to_7": float(after),
        "ratio_range_across_definitions": {
            g: [float(sensitivity[g].min()), float(sensitivity[g].max())] for g in OPTIMISED
        },
        "replication": replication.to_dict("records"),
    }


def evaluate_plans(
    estimator: Estimator, money: Money, movable: np.ndarray, effects: np.ndarray, draws: np.ndarray
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Score the brand-by-brand plan and two simple rules at every cap."""
    brands = estimator.panel.brands
    everything = estimator.judge(estimator.ordinary)
    everything_draws = estimator.judge_draws(estimator.ordinary, SEED)
    halves = [
        (estimator.calibrated(choose), estimator.judge(judge), estimator.judge_draws(judge, SEED + i))
        for i, (choose, judge) in enumerate(estimator.halves())
    ]
    plan_rows, gain_rows, portfolio_rows = [], [], []
    for cap in SHIFT_CAPS:
        plan = allocate_all(effects, money.scale, money.spend, movable, cap)
        strategies = {
            "brand_plan": plan,
            "balance_rule": economics.balance_rule(money.spend, movable, cap),
            "single_rule": economics.single_rule(money.spend, movable, cap),
        }
        for name, chosen in strategies.items():
            gain, sample = money.gain(effects, chosen), money.gain_draws(draws, chosen)
            low, high = interval(sample)
            total_low, total_high = interval(sample.sum(axis=1))
            if name == "brand_plan":
                # Choose on one half of the quarters, judge on the other, then swap.
                refitted = [allocate_all(c, money.scale, money.spend, movable, cap) for c, _, _ in halves]
                unseen = np.mean(
                    [money.gain(j, p) for p, (_, j, _) in zip(refitted, halves, strict=True)], axis=0
                )
                unseen_draws = np.mean(
                    [money.gain_draws(d, p) for p, (_, _, d) in zip(refitted, halves, strict=True)], axis=0
                )
            else:
                # The rules never looked at the estimates, so all quarters may judge them.
                unseen, unseen_draws = (
                    money.gain(everything, chosen),
                    money.gain_draws(everything_draws, chosen),
                )
            unseen_low, unseen_high = interval(unseen_draws.sum(axis=1))
            moved = np.abs(chosen - money.spend).sum(axis=1) / 2
            touched = moved > 0.5
            for brand, brand_key in enumerate(brands):
                gain_rows.append((brand_key, name, cap, gain[brand], low[brand], high[brand]))
            portfolio_rows.append(
                {
                    "strategy": name,
                    "shift_cap": cap,
                    "weekly_moved_usd": moved.sum(),
                    "n_brands_moved": int(touched.sum()),
                    "weekly_gain_usd": gain.sum(),
                    "gain_low_usd": total_low,
                    "gain_high_usd": total_high,
                    "n_brands_losing": int((gain < -0.5).sum()),
                    "unseen_gain_usd": unseen.sum(),
                    "unseen_low_usd": unseen_low,
                    "unseen_high_usd": unseen_high,
                    "unseen_share_brands_positive": float((unseen[touched] > 0).mean()),
                }
            )
        for brand, column in zip(*np.nonzero(movable), strict=True):
            plan_rows.append(
                (brands[brand], OPTIMISED[column], cap, money.spend[brand, column], plan[brand, column])
            )
    return (
        pd.DataFrame(portfolio_rows),
        pd.DataFrame(
            gain_rows,
            columns=[
                *("brand_key", "strategy", "shift_cap"),
                *("weekly_gain_usd", "gain_low_usd", "gain_high_usd"),
            ],
        ),
        pd.DataFrame(
            plan_rows, columns=["brand_key", "channel_group_key", "shift_cap", "current_usd", "planned_usd"]
        ),
    )


def channel_response(
    panel: Panel,
    spend: np.ndarray,
    scale: np.ndarray,
    movable: np.ndarray,
    effects: np.ndarray,
    raw: np.ndarray,
    marginal: np.ndarray,
    marginal_draws: np.ndarray,
) -> pd.DataFrame:
    """One row per brand and channel in use: spend, effect and marginal return."""
    with np.errstate(invalid="ignore"):
        low, high = interval(marginal_draws)
    totals = spend.sum(axis=1)
    records = []
    for brand, column in zip(*np.nonzero(spend > 0), strict=True):
        steer = column < N_VARYING
        records.append(
            {
                "brand_key": panel.brands[brand],
                "channel_group_key": GROUPS[column],
                "is_movable": bool(steer and movable[brand, column]),
                "weekly_spend_usd": spend[brand, column],
                "spend_share": spend[brand, column] / totals[brand],
                "scale_usd": scale[brand, column],
                # Display, YouTube and TikTok show no measurable weekly effect: they stay untouched.
                "slope": effects[brand, column] if steer else 0.0,
                "slope_before_calibration": raw[brand, column] if steer else 0.0,
                "marginal_roas": marginal[brand, column] if steer else np.nan,
                "marginal_roas_low": low[brand, column] if steer else np.nan,
                "marginal_roas_high": high[brand, column] if steer else np.nan,
            }
        )
    return pd.DataFrame(records)


def run() -> dict:
    with ProcessPoolExecutor(max_workers=3) as pool:
        return analyse(pool)


def analyse(pool: Executor) -> dict:
    started = time.time()
    weekly = read_table("mart_model_input_weekly", "brand_key, week_index")
    # Three checks need nothing from the main path, so they run beside it.
    simulated = pool.submit(simulation.check)
    settings, validation_metrics = validate(weekly)
    other_decays = pool.submit(validation.adstock_sensitivity, weekly, settings)

    # The decision is about the coming weeks, so the final fit uses the full history.
    panel = build_panel(weekly, exclude_from_scale=0, share_power=settings.share_power)
    ladder = pool.submit(validation.specification_ladder, panel)
    estimator, switch_metrics = calibrate_on_switches(weekly, panel, settings)
    effects, raw = estimator.calibrated(), estimator.raw()
    draws, ratio_draws = estimator.draws()

    baseline, spend, scale = economics.planning_baseline(weekly, panel)
    movable = economics.can_be_moved(spend)
    sales = baseline["weekly_net_sales_usd"].to_numpy()
    money = Money(sales, spend, scale)
    portfolio, plan_gain, budget_plan = evaluate_plans(estimator, money, movable, effects, draws)
    marginal = economics.marginal_roas(effects, sales, money.spend, money.scale)
    marginal_draws = np.stack(
        [economics.marginal_roas(draw, sales, money.spend, money.scale) for draw in draws]
    )
    response = channel_response(panel, spend, scale, movable, effects, raw, marginal, marginal_draws)

    # The experiment that could prove the Meta estimate wrong.
    meta, shopping = OPTIMISED.index("meta"), OPTIMISED.index("shopping_pmax")
    without_meta = money.spend.copy()
    without_meta[:, meta] = 0.0
    test_brands = pd.DataFrame(
        {
            "expected_drop": 1 - economics.relative_sales(effects, money.spend, without_meta, money.scale),
            "order_value_usd": sales / baseline["weekly_orders"].to_numpy(),
        },
        index=pd.Index(panel.brands, name="brand_key"),
    )[movable[:, meta]]
    geo = geo_test.design_table(
        read_table("mart_geo_weekly", "brand_key, territory_key, week_start_date"), test_brands
    )
    geo_pooled = geo_test.pooled_design(geo)

    ratio_low, ratio_high = interval(ratio_draws)
    counts = estimator.switches["channel_group_key"].value_counts()
    ratios = pd.DataFrame(
        {
            "channel_group_key": OPTIMISED,
            "n_switches": [int(counts[g]) for g in OPTIMISED],
            "own_ratio": estimator.calibration.own_ratio,
            "own_ratio_error": estimator.calibration.own_error,
            "ratio": estimator.calibration.ratio,
            "ratio_low": ratio_low,
            "ratio_high": ratio_high,
        }
    )
    exported = draws[:EXPORTED_DRAWS]
    index = np.argwhere(np.broadcast_to(movable, exported.shape))
    response_draws = pd.DataFrame(
        {
            "draw": index[:, 0] + 1,
            "brand_key": np.array(panel.brands)[index[:, 1]],
            "channel_group_key": np.array(OPTIMISED)[index[:, 2]],
            "slope": exported[tuple(index.T)],
        }
    )
    for name, table in {
        "brand_baseline": baseline,
        "channel_response": response,
        "response_draws": response_draws,
        "switch_ratios": ratios,
        "budget_plan": budget_plan,
        "plan_gain": plan_gain,
        "portfolio_gain": portfolio,
        "geo_test_design": geo,
        "geo_test_pooled": geo_pooled,
        "coefficients": ladder.result(),
        "simulation_check": simulated.result(),
    }.items():
        write_output(name, table)

    # Every number quoted in the README and the executive report comes from this file.
    both = movable[:, shopping] & movable[:, meta]
    pair = marginal[both][:, [shopping, meta]]
    recommended = portfolio[portfolio["shift_cap"] == RECOMMENDED_CAP].drop(columns="shift_cap")
    recommended = recommended.set_index("strategy")
    plan = allocate_all(effects, money.scale, money.spend, movable, RECOMMENDED_CAP)
    change = np.where(np.abs(plan - money.spend) > 0.5, np.sign(plan - money.spend), 0)
    gains = np.sort(money.gain(effects, plan))[::-1]
    raw_marginal = economics.marginal_roas(raw, sales, money.spend, money.scale)
    # Four weeks at least, to count purchases that follow an ad with a delay. Then as few brands as
    # an 80% chance of finding the effect allows.
    pooled = geo_pooled[geo_pooled["test_weeks"] == geo_test.RECOMMENDED_WEEKS]
    enough = pooled[pooled["power"] >= 0.8].sort_values("n_brands")
    single = geo[geo["test_weeks"] == geo_test.RECOMMENDED_WEEKS].sort_values("power").iloc[-1]
    metrics = {
        "portfolio": {
            "n_businesses": len(panel.brands),
            "weekly_spend_usd": float(spend.sum()),
            "weekly_net_sales_usd": float(sales.sum()),
            "spend_share": dict(zip(GROUPS, (spend.sum(axis=0) / spend.sum()).tolist(), strict=True)),
            "median_brand_mer": float(np.median(sales / spend.sum(axis=1))),
        },
        "validation": validation_metrics | {"adstock": summarise_adstock(other_decays.result())},
        "simulation": summarise_simulation(simulated.result()),
        "switches": switch_metrics | {"ratios": ratios.set_index("channel_group_key").to_dict("index")},
        "marginal_roas": {
            group: {
                "n_brands": int(movable[:, i].sum()),
                "median": float(np.median(marginal[movable[:, i], i])),
                "median_before_calibration": float(np.median(raw_marginal[movable[:, i], i])),
                "share_of_spend_below_break_even": float(
                    money.spend[movable[:, i] & (marginal[:, i] < BREAK_EVEN), i].sum()
                    / money.spend[movable[:, i], i].sum()
                ),
            }
            for i, group in enumerate(OPTIMISED)
        },
        "meta_versus_shopping": {
            "n_brands_with_both": int(both.sum()),
            "n_brands_meta_higher": int((pair[:, 1] > pair[:, 0]).sum()),
            "median_ratio_of_higher_to_lower": float(np.median(pair.max(axis=1) / pair.min(axis=1))),
        },
        "recommended": {
            "shift_cap": RECOMMENDED_CAP,
            **recommended.to_dict("index"),
            "gain_share_of_net_sales": float(recommended.loc["brand_plan", "weekly_gain_usd"] / sales.sum()),
            "moved_share_of_spend": float(recommended.loc["brand_plan", "weekly_moved_usd"] / spend.sum()),
            "n_brands_for_80pct_of_gain": int(np.searchsorted(gains.cumsum() / gains.sum(), 0.8) + 1),
            "brands_raising": dict(zip(OPTIMISED, (change > 0).sum(axis=0).tolist(), strict=True)),
            "brands_cutting": dict(zip(OPTIMISED, (change < 0).sum(axis=0).tolist(), strict=True)),
            "net_change_usd": dict(zip(OPTIMISED, (plan - money.spend).sum(axis=0).tolist(), strict=True)),
        },
        "geo_test": {
            "n_brands_testable": int(geo["brand_key"].nunique()),
            "best_single_brand": {
                key: float(single[key]) for key in ("power", "minimum_detectable_drop", "expected_drop")
            },
            "recommended": enough.iloc[0].to_dict() if len(enough) else None,
        },
        "run": {"bootstrap_draws": BOOTSTRAP_DRAWS, "seed": SEED, "break_even_roas": BREAK_EVEN},
    }
    METRICS.parent.mkdir(parents=True, exist_ok=True)
    METRICS.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    print(f"done in {time.time() - started:.1f}s, metrics in {METRICS}")
    return metrics

"""The stricter questions: the code that answers them, and the answers that the documents show.

No warehouse is needed. The profits are computed again from the tables behind the Power BI report.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from budget_allocation.config import BOOTSTRAP_DRAWS, METRICS, OPTIMISED, ROBUSTNESS
from budget_allocation.economics import marginal_roas
from budget_allocation.geo_test import minimum_detectable_drop
from budget_allocation.natural_experiments import History, Market, switch_weeks
from budget_allocation.pipeline import BREAK_EVEN
from budget_allocation.policy import Money
from budget_allocation.robustness import (
    first_round,
    gain_by_brand,
    meta_test,
    profit_options,
    spend_options,
    switch_quality,
)

ROOT = Path(__file__).resolve().parents[1]
SEARCH, SHOPPING, META = range(len(OPTIMISED))


@pytest.fixture(scope="module")
def metrics() -> dict:
    return json.loads(METRICS.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def published() -> dict:
    return json.loads(ROBUSTNESS.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def portfolio() -> tuple[Money, np.ndarray, np.ndarray, np.ndarray, list[str]]:
    """Money, movable channels, effects, 500 versions of the effects and the names of the 90 shops."""

    def table(name: str) -> pd.DataFrame:
        return pd.read_parquet(ROOT / "powerbi" / "data" / f"{name}.parquet")

    baseline = table("fct_brand_baseline").set_index("brand_key").sort_index()
    response = table("fct_channel_response").set_index(["brand_key", "channel_group_key"])
    draws = table("fct_response_draw").set_index(["draw_number", "brand_key", "channel_group_key"])["slope"]
    cells = pd.MultiIndex.from_product([baseline.index, OPTIMISED])
    samples = pd.MultiIndex.from_product([range(1, BOOTSTRAP_DRAWS + 1), baseline.index, OPTIMISED])

    def wide(column: str) -> np.ndarray:
        values = response[column].astype(float).reindex(cells, fill_value=0.0)
        return values.to_numpy().reshape(len(baseline), -1)

    money = Money(baseline["weekly_net_sales_usd"].to_numpy(), wide("weekly_spend_usd"), wide("scale_usd"))
    versions = draws.reindex(samples, fill_value=0.0).to_numpy().reshape(BOOTSTRAP_DRAWS, len(baseline), -1)
    names = table("dim_brand").set_index("brand_key")["brand_label"][baseline.index].tolist()
    return money, wide("is_movable") > 0, wide("slope"), versions, names


def assert_same_numbers(fresh: dict, expected: dict) -> None:
    """Every entry of `fresh` is also in `expected`. Libraries may differ in the last digits."""
    for key, value in fresh.items():
        assert expected[key] == (value if isinstance(value, str) else pytest.approx(value, rel=1e-6)), key


def test_a_stricter_off_level_ignores_a_channel_that_keeps_some_spend():
    spend = np.full((60, 5), 1000.0)
    spend[30:, META] = 150.0  # 15% of the old spend is left
    assert switch_weeks(spend, META, window=4, others=0.5) == [(30, "off")]
    assert switch_weeks(spend, META, window=4, others=0.5, off_level=0.10) == []


def test_complete_stops_and_moves_of_the_rest_are_counted():
    clean, messy = np.full((60, 5), 1000.0), np.full((60, 5), 1000.0)
    clean[30:, META] = 0.0
    messy[30:, META] = 150.0
    messy[30:, SEARCH] = 2000.0  # the rest of the budget grows from 4,000 to 5,000
    market = Market(np.empty((60, 2)), [History(clean, clean, 0), History(messy, messy, 0)])
    switches = pd.DataFrame({"brand": [0, 1], "channel_group_key": "meta", "week": 30})
    assert switch_quality(market, switches) == {
        "n_switches": 2,
        "n_fully_off": 1,
        "n_rest_moved_over_10pct": 1,
        "n_rest_moved_over_20pct": 1,
        "median_rest_change": pytest.approx(0.125),
    }


def test_the_plan_keeps_the_budget_and_a_cut_touches_only_what_it_should(portfolio):
    money, movable, effects, _, _ = portfolio
    options = spend_options(money, movable)
    plans = {name: choose(effects) for name, choose in options.items()}
    np.testing.assert_allclose(plans["this_plan"].sum(axis=1), money.spend.sum(axis=1))
    # The best split depends on how the effects compare, not on their size.
    np.testing.assert_allclose(options["this_plan"](effects / 2), plans["this_plan"], rtol=1e-6)
    less_meta = money.spend.copy()
    less_meta[movable[:, META], META] *= 0.8
    np.testing.assert_allclose(plans["cut_meta_everywhere"], less_meta)
    pays = marginal_roas(effects, money.net_sales, money.spend, money.scale) >= BREAK_EVEN
    np.testing.assert_array_equal(plans["cut_below_break_even"] < money.spend, movable & ~pays)


def test_profits_follow_from_the_published_effects(portfolio, published):
    money, movable, effects, versions, _ = portfolio
    for name, fresh in profit_options(money, movable, effects, versions).items():
        assert_same_numbers(fresh, published["spend_options"][name])


def test_a_single_shop_is_rarely_certain(portfolio, published, metrics):
    money, movable, effects, versions, names = portfolio
    plan = spend_options(money, movable)["this_plan"](effects)
    gain, draws = money.gain(effects, plan), money.gain_draws(versions, plan)
    assert_same_numbers(gain_by_brand(gain, draws, names), published["gain_by_brand"])
    first = np.sort(gain)[::-1][: metrics["recommended"]["n_brands_for_80pct_of_gain"]]
    assert published["first_round"]["share_of_gain"] == pytest.approx(first.sum() / gain.sum())
    assert 0.80 < published["first_round"]["share_of_gain"] < 0.82  # "just over 80%" in the documents


def test_growth_of_the_whole_market_is_no_drift_of_the_first_shops():
    n_weeks, n_shops = 40, 25
    growth = np.exp(np.linspace(0, 1, n_weeks))[:, None]
    market = Market(growth * np.ones(n_shops), histories=[])
    gain = np.arange(n_shops, 0, -1.0)
    money = Money(np.full(n_shops, 100.0), np.ones((n_shops, 3)), np.ones((n_shops, 3)))
    result = first_round(market, money, gain, np.tile(gain, (5, 1)), n_brands=11)
    assert result["usual_drift"] == pytest.approx(0, abs=1e-12)
    assert result["n_replays"] == n_weeks - 2 * 8 + 1
    assert result["weekly_gain_usd"] == gain[:11].sum()


def test_the_first_round_cannot_confirm_the_gain(published):
    first = published["first_round"]
    assert first["gain_share_of_net_sales"] < first["usual_drift"] / 10
    assert first["smallest_visible_drop"] == pytest.approx(minimum_detectable_drop(first["usual_drift"]))


def test_the_meta_test_is_weaker_for_smaller_drops(published, metrics):
    fresh = meta_test(metrics["geo_test"]["recommended"])
    assert fresh["power_by_drop"][0]["power"] == pytest.approx(metrics["geo_test"]["recommended"]["power"])
    for row, expected in zip(fresh["power_by_drop"], published["meta_test"]["power_by_drop"], strict=True):
        assert_same_numbers(row, expected)
    # The documents say that Meta only just pays for itself at a drop of about 20%.
    assert round(fresh["break_even_drop"], 2) == fresh["power_by_drop"][1]["true_drop"] == 0.20


def test_the_published_definition_repeats_the_headline(published, metrics):
    first, unseen = published["by_off_level"][0], published["unseen_quarters"]
    plan, switches = metrics["recommended"]["brand_plan"], metrics["switches"]
    for key in ("n_switches", "n_brands_with_switches"):
        assert first[key] == switches[key]
    for group in OPTIMISED:
        assert first["ratio"][group] == pytest.approx(switches["ratios"][group]["ratio"])
        assert first["median_next_dollar"][group] == pytest.approx(metrics["marginal_roas"][group]["median"])
    for key, unseen_key in (
        ("weekly_gain_usd", "unseen_gain_usd"),
        ("gain_low_usd", "unseen_low_usd"),
        ("gain_high_usd", "unseen_high_usd"),
    ):
        assert first[key] == pytest.approx(plan[key])
        assert unseen[key] == pytest.approx(plan[unseen_key])


def test_the_words_about_zero_are_true(published, metrics):
    """The documents say in words which intervals include zero."""

    def includes_zero(row: dict, name: str = "gain") -> bool:
        return row[f"{name}_low_usd"] <= 0 <= row[f"{name}_high_usd"]

    used, stricter, strictest = published["by_off_level"]
    assert used["weekly_gain_usd"] > stricter["weekly_gain_usd"] > strictest["weekly_gain_usd"]
    assert [includes_zero(row) for row in (used, stricter, strictest)] == [False, False, True]
    others = {row["off_level"]: row for row in published["other_off_levels"]}
    assert [level for level in sorted(others) if includes_zero(others[level])] == [0.25, 0.3, 0.4]
    assert all(row["weekly_gain_usd"] > 0 for row in others.values())
    cuts = [row["cut_below_break_even"] for row in (used, stricter, strictest)]
    assert [includes_zero(cut, "profit") for cut in cuts] == [False, True, True]
    assert includes_zero(published["unseen_quarters"]["without_largest_brand"])
    assert all(includes_zero(metrics["recommended"][rule]) for rule in ("balance_rule", "single_rule"))


def test_documents_show_the_published_numbers():
    spec = importlib.util.spec_from_file_location("check_docs", ROOT / "ci" / "check_docs.py")
    check_docs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check_docs)
    assert check_docs.missing_phrases() == []

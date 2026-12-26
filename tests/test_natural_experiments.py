"""The central claim of the project, tested on markets where the true effect is known."""

import numpy as np
import pytest

from budget_allocation.config import OPTIMISED
from budget_allocation.features import build_panel
from budget_allocation.model import fit
from budget_allocation.natural_experiments import (
    build_market,
    calibrate,
    find_switches,
    ordinary_rows,
    relative_change,
    switch_weeks,
)
from budget_allocation.policy import Estimator
from budget_allocation.simulation import SWITCH_LENGTH, TRUE_SLOPES

TRUTH = np.array([TRUE_SLOPES[group] for group in OPTIMISED])


def estimate(weekly):
    panel = build_panel(weekly, exclude_from_scale=0, share_power=0.0)
    switches = find_switches(build_market(weekly, panel))
    estimator = Estimator(panel, switches, ordinary_rows(panel, switches), brand_ridge=50.0)
    regression = fit(panel, estimator.design, estimator.ordinary, None).elasticity(panel).mean(axis=0)
    return regression, regression * estimator.calibration.ratio, switches


def test_switches_are_found_in_the_right_week():
    spend = np.full((60, 5), 1000.0)
    spend[20 : 20 + SWITCH_LENGTH, 1] = 0.0
    found = switch_weeks(spend, channel=1, window=4, others=0.5)
    assert found == [(20, "off"), (20 + SWITCH_LENGTH, "on")]


def test_a_cut_across_all_channels_is_not_a_switch():
    spend = np.full((60, 5), 1000.0)
    spend[20:40] = 0.0
    assert switch_weeks(spend, channel=1, window=4, others=0.5) == []


def test_market_wide_change_is_not_credited_to_the_brand():
    sales = np.full((8, 15), 100.0)
    sales[4:] *= 1.5  # every brand grows by half
    quiet = np.zeros(15, dtype=bool)
    assert np.isclose(relative_change(sales, 0, slice(0, 4), slice(4, 8), quiet), 0.0)
    sales[4:, 0] *= 0.8
    assert np.isclose(relative_change(sales, 0, slice(0, 4), slice(4, 8), quiet), np.log(0.8))


def test_fair_market_needs_little_correction(fair_market):
    regression, calibrated, _ = estimate(fair_market)
    np.testing.assert_allclose(regression, TRUTH, atol=0.08)
    np.testing.assert_allclose(calibrated, TRUTH, atol=0.10)


def test_calibration_removes_most_of_the_bias_when_spend_chases_demand(demand_led_market):
    regression, calibrated, _ = estimate(demand_led_market)
    assert np.all(regression > 1.8 * TRUTH)  # the plain regression is far too optimistic here
    assert np.all(np.abs(calibrated - TRUTH) < 0.35 * np.abs(regression - TRUTH))


@pytest.mark.parametrize("factor", [0.5, 1.0])
def test_ratio_is_exact_when_every_switch_has_the_same_error(fair_market, factor):
    panel = build_panel(fair_market, exclude_from_scale=0, share_power=0.0)
    switches = find_switches(build_market(fair_market, panel))
    effect = np.tile(TRUTH, (len(panel.brands), 1))
    shifts = switches[[f"shift_{group}" for group in OPTIMISED]].to_numpy()
    noise = np.random.default_rng(2).normal(0, 1e-4, len(switches))
    switches["observed"] = factor * (shifts * effect[switches["brand"]]).sum(axis=1) + noise
    np.testing.assert_allclose(calibrate(switches, effect).ratio, factor, atol=0.01)

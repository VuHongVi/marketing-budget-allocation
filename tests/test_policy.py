import numpy as np

from budget_allocation.features import build_panel
from budget_allocation.natural_experiments import build_market, find_switches, ordinary_rows
from budget_allocation.policy import Estimator, Money, score_on_unseen_quarters


def make_estimator(weekly):
    panel = build_panel(weekly, exclude_from_scale=0)
    switches = find_switches(build_market(weekly, panel))
    return Estimator(panel, switches, ordinary_rows(panel, switches), brand_ridge=50.0)


def test_plan_and_judge_never_share_a_quarter(fair_market):
    estimator = make_estimator(fair_market)
    for choose, judge in estimator.halves():
        assert not np.any(choose & judge)
        assert set(estimator.panel.block[choose] % 2) & set(estimator.panel.block[judge] % 2) == set()


def test_each_plan_is_scored_with_the_effects_of_the_other_half():
    first, second = np.array([1.0, 2.0]), np.array([10.0, 30.0])
    halves = [(first, second, second[None]), (second, first, first[None])]
    score, draws = score_on_unseen_quarters(halves, choose=np.copy, value=np.multiply)
    np.testing.assert_allclose(score, first * second)
    np.testing.assert_allclose(draws, [first * second])


def test_switch_weeks_are_kept_out_of_the_regression(fair_market):
    estimator = make_estimator(fair_market)
    panel, first = estimator.panel, estimator.switches.iloc[0]
    touched = (
        (panel.brand == first["brand"])
        & (panel.week >= first["week"] - 4)
        & (panel.origin - 8 < first["week"] + 8)
    )
    assert touched.any()
    assert not np.any(estimator.ordinary & touched)


def test_gain_draws_match_one_by_one(fair_market):
    rng = np.random.default_rng(0)
    money = Money(rng.uniform(1e4, 1e5, 6), rng.uniform(100, 900, (6, 5)), rng.uniform(100, 900, (6, 5)))
    plan, effects = money.spend * rng.uniform(0.8, 1.2, (6, 3)), rng.uniform(0, 0.5, (4, 6, 3))
    together = money.gain_draws(effects, plan)
    one_by_one = np.stack([money.gain(effect, plan) for effect in effects])
    np.testing.assert_allclose(together, one_by_one)

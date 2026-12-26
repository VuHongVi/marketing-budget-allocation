import numpy as np

from budget_allocation.economics import balance_rule, can_be_moved, marginal_roas, relative_sales, single_rule

SLOPE = np.array([[0.2, 0.5, 0.3], [0.1, 0.3, 0.4]])
SPEND = np.array([[500.0, 4000, 9000], [300.0, 6000, 1500]])
SCALE = np.array([[600.0, 3500, 8000], [0.0, 5000, 2000]])
SALES = np.array([80_000.0, 40_000.0])
MOVABLE = np.array([[False, True, True], [False, True, True]])


def test_marginal_roas_is_the_slope_of_the_sales_curve():
    formula = marginal_roas(SLOPE, SALES, SPEND, SCALE)
    for column in (1, 2):
        more = SPEND.copy()
        more[:, column] += 1.0
        numeric = SALES * (relative_sales(SLOPE, SPEND, more, SCALE) - 1)
        np.testing.assert_allclose(formula[:, column], numeric, rtol=1e-3)


def test_unused_channel_has_no_return_and_no_effect():
    assert np.isnan(marginal_roas(SLOPE, SALES, SPEND, SCALE)[1, 0])
    more = SPEND.copy()
    more[1, 0] *= 10
    assert relative_sales(SLOPE, SPEND, more, SCALE)[1] == 1.0


def test_only_real_channels_of_real_budgets_can_be_moved():
    spend = np.array([[40.0, 460, 500, 0, 0], [100.0, 400, 500, 0, 0], [0.0, 0, 0, 0, 0]])
    net_sales = np.array([20_000.0, 200_000.0, 5_000.0])  # ads are 5%, 0.5% and 0% of net sales
    expected = [[False, True, True], [False, False, False], [False, False, False]]
    np.testing.assert_array_equal(can_be_moved(spend, net_sales), expected)


def test_same_spend_means_same_sales():
    np.testing.assert_allclose(relative_sales(SLOPE, SPEND, SPEND, SCALE), 1.0)


def test_rules_keep_every_brand_budget_and_the_cap():
    for rule in (single_rule, balance_rule):
        plan = rule(SPEND, MOVABLE, 0.2)
        np.testing.assert_allclose(plan.sum(axis=1), SPEND.sum(axis=1))
        assert np.all(np.abs(plan / SPEND - 1) <= 0.2 + 1e-12)


def test_balance_rule_feeds_the_smaller_channel():
    plan = balance_rule(SPEND, MOVABLE, 0.2)
    assert plan[0, 2] < SPEND[0, 2]  # Meta is the larger budget: it gives
    assert plan[1, 2] > SPEND[1, 2]  # Meta is the smaller budget: it receives

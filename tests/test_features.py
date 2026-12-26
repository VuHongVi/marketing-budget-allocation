import numpy as np

from budget_allocation.features import adstock, build_panel, forecast_origins, saturate, share_weight


def test_adstock_moves_pressure_in_time_but_keeps_the_total():
    spend = np.array([100.0, 0, 50, *np.zeros(60)])
    carried = adstock(spend, 0.6)
    assert np.isclose(carried.sum(), spend.sum())
    assert carried[1] > 0


def test_each_extra_dollar_adds_less_than_the_one_before():
    steps = np.diff(saturate(np.arange(0, 1000, 100, dtype=float), scale=200.0))
    assert np.all(steps > 0)
    assert np.all(np.diff(steps) < 0)


def test_unused_channel_has_no_pressure():
    np.testing.assert_array_equal(saturate(np.zeros((3, 2)), np.array([0.0, 5.0])), np.zeros((3, 2)))


def test_share_weight_averages_one_and_treats_dollars_equally():
    scale = np.array([[100.0, 900.0], [500.0, 500.0], [0.0, 700.0]])
    weight = share_weight(scale, power=1.0)
    assert np.isclose(weight[:2, 0].mean(), 1.0)
    assert np.isclose(weight[:, 1].mean(), 1.0)
    assert weight[2, 0] == 0.0
    share = scale / scale.sum(axis=1, keepdims=True)
    assert np.isclose(weight[0, 1] / weight[1, 1], share[0, 1] / share[1, 1])
    np.testing.assert_allclose(share_weight(scale, power=0.0)[:2], 1.0)


def test_origins_contain_the_holdout_and_every_validation_window():
    for n_weeks in range(40, 70):
        origins = forecast_origins(n_weeks)
        assert {n_weeks - 8, n_weeks - 16, n_weeks - 24, n_weeks - 32} <= set(origins)
        assert min(origins) >= 8
        assert max(origins) + 8 <= n_weeks


def test_target_is_the_change_against_the_eight_weeks_before(fair_market):
    panel = build_panel(fair_market)
    history = fair_market[fair_market["brand_key"] == panel.brands[3]]["net_sales_local"].to_numpy()
    row = np.flatnonzero((panel.brand == 3) & (panel.origin == 20) & (panel.week == 25))[0]
    assert np.isclose(panel.target[row], np.log(history[25] / history[12:20].mean()))


def test_holdout_does_not_reach_the_training_rows(fair_market):
    """Change everything in the last 8 weeks: no training row may move."""
    before = build_panel(fair_market)
    changed = fair_market.copy()
    last = changed.groupby("brand_key")["week_index"].transform("max") - changed["week_index"] < 8
    columns = ["net_sales_local", "unpaid_visits", *[c for c in changed if c.startswith("spend_")]]
    changed.loc[last, columns] = changed.loc[last, columns] * 3
    after = build_panel(changed)
    train = before.rows_before(8)
    np.testing.assert_allclose(before.target[train], after.target[train])
    np.testing.assert_allclose(before.spend[train], after.spend[train])
    assert not np.allclose(before.target[~train], after.target[~train])

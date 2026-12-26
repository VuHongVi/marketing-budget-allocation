import numpy as np
import pytest

from budget_allocation.config import OPTIMISED, RIDGE
from budget_allocation.features import build_panel
from budget_allocation.model import N_VARYING, design_matrix, draw_block_weights, fit, refit
from budget_allocation.simulation import TRUE_SLOPES

TRUTH = np.array([TRUE_SLOPES[group] for group in OPTIMISED])


@pytest.fixture(scope="module")
def panel(fair_market):
    return build_panel(fair_market, exclude_from_scale=0, share_power=0.0)


def every_row(panel):
    return np.ones(len(panel.target), dtype=bool)


def test_known_effects_are_recovered_when_spend_ignores_demand(panel):
    effect = fit(panel, design_matrix(panel), every_row(panel), None).elasticity(panel)
    np.testing.assert_allclose(effect.mean(axis=0), TRUTH, atol=0.06)


def test_fast_solution_equals_the_textbook_ridge(fair_market):
    """The Schur shortcut must give the same numbers as one big least-squares problem."""
    panel = build_panel(fair_market[fair_market["brand_key"] < "brand_06"], exclude_from_scale=0)
    design, strength = design_matrix(panel), 20.0
    n_brands, n_shared = len(panel.brands), design.shape[1]
    wide = np.zeros((len(design), n_brands * N_VARYING))
    for column in range(N_VARYING):
        wide[np.arange(len(design)), panel.brand * N_VARYING + column] = design[:, column]
    full = np.hstack([design, wide])
    penalty = np.diag([RIDGE] * n_shared + [strength] * (n_brands * N_VARYING))
    direct = np.linalg.solve(full.T @ full + penalty, full.T @ panel.target)
    fast = fit(panel, design, every_row(panel), strength)
    np.testing.assert_allclose(fast.shared, direct[:n_shared], atol=1e-8)
    np.testing.assert_allclose(fast.deviation.ravel(), direct[n_shared:], atol=1e-8)


def test_a_strong_penalty_removes_the_brand_differences(panel):
    design = design_matrix(panel)
    tight = fit(panel, design, every_row(panel), 1e9)
    pooled = fit(panel, design, every_row(panel), None)
    np.testing.assert_allclose(tight.elasticity(panel), pooled.elasticity(panel), atol=1e-4)


def test_bootstrap_with_every_block_once_repeats_the_fit(panel):
    design, rows = design_matrix(panel), every_row(panel)
    weights = np.ones_like(draw_block_weights(panel, rows, draws=1, seed=1))
    again = refit(panel, design, rows, weights, 50.0)[0]
    np.testing.assert_allclose(again.shared, fit(panel, design, rows, 50.0).shared, atol=1e-8)

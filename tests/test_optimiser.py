import numpy as np
import pytest
from scipy.optimize import minimize

from budget_allocation.optimiser import allocate


def random_case(seed):
    rng = np.random.default_rng(seed)
    size = rng.integers(2, 4)
    return rng.uniform(0.05, 0.8, size), rng.uniform(200, 5000, size), rng.uniform(200, 9000, size)


@pytest.mark.parametrize("seed", range(40))
def test_plan_keeps_the_budget_and_respects_the_cap(seed):
    slope, scale, current = random_case(seed)
    plan = allocate(slope, scale, current, cap=0.2)
    assert np.isclose(plan.sum(), current.sum(), rtol=1e-9)
    assert np.all(np.abs(plan / current - 1) <= 0.2 + 1e-9)


@pytest.mark.parametrize("seed", range(15))
def test_plan_matches_a_general_solver(seed):
    slope, scale, current = random_case(seed)
    plan = allocate(slope, scale, current, cap=0.3)

    def value(spend):
        return float(np.sum(slope * np.log(scale + spend)))

    solver = minimize(
        lambda share: -value(share * current),
        x0=np.ones(len(current)),
        bounds=[(0.7, 1.3)] * len(current),
        constraints={"type": "eq", "fun": lambda share: (share * current).sum() / current.sum() - 1},
        method="SLSQP",
        options={"ftol": 1e-14, "maxiter": 500},
    )
    assert value(plan) >= -solver.fun - 1e-7


def test_marginal_returns_are_equal_where_the_cap_does_not_bind():
    slope, scale, current = np.array([0.3, 0.35]), np.array([1000.0, 1100.0]), np.array([2000.0, 2200.0])
    plan = allocate(slope, scale, current, cap=0.5)
    returns = slope / (scale + plan)
    assert np.isclose(returns[0], returns[1], rtol=1e-6)


def test_nothing_moves_without_two_channels_or_any_effect():
    current = np.array([1000.0, 500.0])
    np.testing.assert_array_equal(allocate(np.zeros(2), np.ones(2), current, 0.2), current)
    np.testing.assert_array_equal(allocate(np.ones(1), np.ones(1), current[:1], 0.2), current[:1])

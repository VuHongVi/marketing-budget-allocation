import numpy as np

from budget_allocation.geo_test import minimum_detectable_drop, power, replay_effects


def noisy_orders(rng, weeks, countries=2, noise=0.1):
    return 1000 * np.exp(rng.normal(0, noise, (weeks, countries)))


def test_replays_are_centred_on_zero_when_nothing_happened():
    orders = noisy_orders(np.random.default_rng(3), 400)
    effects = replay_effects(orders[:, 0], orders[:, 1:], test_weeks=4)
    assert abs(effects.mean()) < 0.01


def test_an_injected_drop_is_measured_correctly():
    orders = noisy_orders(np.random.default_rng(4), 60, noise=0.01)
    orders[-4:, 0] *= 0.8
    effect = replay_effects(orders[:, 0], orders[:, 1:], test_weeks=4)[-1]
    assert np.isclose(np.exp(effect) - 1, -0.2, atol=0.02)


def test_longer_tests_detect_smaller_effects_when_weeks_are_independent():
    orders = noisy_orders(np.random.default_rng(5), 600)
    spreads = [replay_effects(orders[:, 0], orders[:, 1:], length).std() for length in (2, 4, 8)]
    detectable = [minimum_detectable_drop(spread) for spread in spreads]
    assert detectable[0] > detectable[1] > detectable[2]


def test_power_is_80_percent_at_the_minimum_detectable_effect():
    assert np.isclose(power(minimum_detectable_drop(0.08), 0.08), 0.80, atol=0.005)

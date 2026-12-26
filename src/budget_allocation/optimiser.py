"""Best split of a fixed budget when every channel has diminishing returns.

Maximise  sum_g slope_g * ln(scale_g + spend_g)
subject to  sum_g spend_g = budget  and  |spend_g / current_g - 1| <= cap.

The objective is concave, so the optimum equalises marginal returns wherever the cap does not bind:
spend_g = slope_g / price - scale_g, clipped to the allowed range. Only `price` is unknown, and total
spend falls as it rises, so a bisection finds the exact answer. No general solver is needed;
tests/test_optimiser.py checks the result against scipy's SLSQP.
"""

from __future__ import annotations

import numpy as np

BISECTION_STEPS = 200


def allocate(slope: np.ndarray, scale: np.ndarray, current: np.ndarray, cap: float) -> np.ndarray:
    """Return the new weekly spend per channel for one brand. The total never changes."""
    slope = np.clip(slope, 0.0, None)
    lowest, highest = current * (1 - cap), current * (1 + cap)
    budget = current.sum()
    if len(current) < 2 or not np.any(slope > 0):
        return current.copy()

    def spend_at(price: float) -> np.ndarray:
        return np.clip(slope / price - scale, lowest, highest)

    low = np.min(slope[slope > 0]) / (scale + highest).max() * 1e-6
    high = np.max(slope / (scale + lowest)) * 10
    for _ in range(BISECTION_STEPS):
        price = np.sqrt(low * high)
        if spend_at(price).sum() > budget:
            low = price
        else:
            high = price
    plan = spend_at(np.sqrt(low * high))
    # When every channel sits on a bound, spread the last rounding remainder where there is room.
    remainder = budget - plan.sum()
    room = (highest - plan) if remainder > 0 else (plan - lowest)
    return plan + remainder * room / room.sum() if room.sum() > 0 else plan


def allocate_all(
    slopes: np.ndarray, scales: np.ndarray, current: np.ndarray, movable: np.ndarray, cap: float
) -> np.ndarray:
    """Apply `allocate` to each brand, touching only its movable channels."""
    plan = current.copy()
    for brand in range(len(current)):
        channels = np.flatnonzero(movable[brand])
        if len(channels) >= 2:
            plan[brand, channels] = allocate(
                slopes[brand, channels], scales[brand, channels], current[brand, channels], cap
            )
    return plan

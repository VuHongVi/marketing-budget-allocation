"""Partially pooled ridge regression, solved from per-brand summary matrices.

Shared coefficients describe the average brand. Each brand also gets its own deviation for the
channels we can steer, and a second penalty pulls that deviation towards zero. A brand with little
data therefore stays close to the average, and a brand with a clear pattern moves away from it.

Working from sums of squares per brand and quarter makes one fit take milliseconds, which is what
allows hundreds of bootstrap refits.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .config import OPTIMISED, RIDGE
from .features import Panel

N_VARYING = len(OPTIMISED)  # the optimised groups are the first columns of every design
REFIT_CHUNK = 25  # bootstrap draws handled at once, which keeps memory below 100 MB


@dataclass(frozen=True)
class Fit:
    """Shared coefficients plus one row of deviations per brand."""

    shared: np.ndarray
    deviation: np.ndarray

    def elasticity(self, panel: Panel) -> np.ndarray:
        """(brands, optimised groups) effect on ln(sales) of ln(1 + spend / scale)."""
        return (self.shared[:N_VARYING] + self.deviation) * panel.weight[:, :N_VARYING]


def design_matrix(
    panel: Panel, promo: bool = True, visits: bool = False, next_week: bool = False
) -> np.ndarray:
    """Stack the chosen regressors. Spend always comes first, seasonality last."""
    blocks = [panel.spend]
    if next_week:
        blocks.append(panel.next_week_spend)
    if promo:
        blocks.append(panel.promo[:, None])
    if visits:
        blocks.append(panel.visits[:, None])
    blocks.append(panel.season)
    return np.hstack(blocks)


def moments(design: np.ndarray, target: np.ndarray, unit: np.ndarray, n_units: int) -> np.ndarray:
    """Sums of squares and cross products of [design, target], one matrix per unit."""
    stacked = np.column_stack([design, target])
    width = stacked.shape[1]
    result = np.zeros((n_units, width, width))
    order = np.argsort(unit, kind="stable")
    bounds = np.searchsorted(unit[order], np.arange(n_units + 1))
    for index in range(n_units):
        rows = stacked[order[bounds[index] : bounds[index + 1]]]
        result[index] = rows.T @ rows
    return result


def fit_moments(brand_moments: np.ndarray, brand_ridge: float | None, ridge: float = RIDGE) -> Fit:
    """Solve the ridge problem by eliminating the brand deviations first (Schur complement).

    `brand_ridge=None` gives the fully pooled model: every brand shares the same slopes.
    """
    cross, target = brand_moments[:, :-1, :-1], brand_moments[:, :-1, -1]
    left = cross.sum(axis=0) + ridge * np.eye(cross.shape[1])
    right = target.sum(axis=0)
    if brand_ridge is None:
        return Fit(np.linalg.solve(left, right), np.zeros((len(cross), N_VARYING)))
    own = cross[:, :N_VARYING, :N_VARYING] + brand_ridge * np.eye(N_VARYING)
    link = cross[:, :N_VARYING, :]
    solved_link = np.linalg.solve(own, link)
    solved_target = np.linalg.solve(own, target[:, :N_VARYING, None])[..., 0]
    left = left - np.einsum("bki,bkj->ij", link, solved_link)
    right = right - np.einsum("bki,bk->i", link, solved_target)
    shared = np.linalg.solve(left, right)
    return Fit(shared, solved_target - solved_link @ shared)


def fit(panel: Panel, design: np.ndarray, rows: np.ndarray, brand_ridge: float | None) -> Fit:
    """Fit on the selected rows of a panel."""
    summary = moments(design[rows], panel.target[rows], panel.brand[rows], len(panel.brands))
    return fit_moments(summary, brand_ridge)


def predict(model: Fit, panel: Panel, design: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """Predicted log change of net sales against the baseline weeks."""
    own = np.einsum("ij,ij->i", panel.spend[rows][:, :N_VARYING], model.deviation[panel.brand[rows]])
    return design[rows] @ model.shared + own


def draw_block_weights(
    panel: Panel, rows: np.ndarray, draws: int, seed: int, resample: str = "quarters"
) -> np.ndarray:
    """How often each quarter-long block counts in each bootstrap draw: (draws, brands, blocks).

    `quarters` resamples blocks inside each brand: the brands are the portfolio we decide for, and
    the uncertainty is about time. `brands` resamples whole brands, which answers how the shared
    coefficients would look in a different set of brands.
    """
    rng = np.random.default_rng(seed)
    n_brands, n_blocks = len(panel.brands), int(panel.block.max()) + 1
    present = np.zeros((n_brands, n_blocks), dtype=bool)
    present[panel.brand[rows], panel.block[rows]] = True
    weights = np.zeros((draws, n_brands, n_blocks))
    for draw in range(draws):
        if resample == "brands":
            picked = np.bincount(rng.integers(0, n_brands, n_brands), minlength=n_brands)
            weights[draw] = present * picked[:, None]
            continue
        for brand in range(n_brands):
            blocks = np.flatnonzero(present[brand])
            chosen = rng.choice(blocks, len(blocks))
            weights[draw, brand] = np.bincount(chosen, minlength=n_blocks)
    return weights


def refit(
    panel: Panel,
    design: np.ndarray,
    rows: np.ndarray,
    weights: np.ndarray,
    brand_ridge: float | None,
) -> list[Fit]:
    """One fit per weight matrix. The same weights give paired draws across different designs."""
    draws, n_brands, n_blocks = weights.shape
    unit = panel.brand * n_blocks + panel.block
    by_block = moments(design[rows], panel.target[rows], unit[rows], n_brands * n_blocks)
    width = by_block.shape[-1]
    fits = []
    for start in range(0, draws, REFIT_CHUNK):
        chunk = weights[start : start + REFIT_CHUNK]
        # (brands, draws, blocks) @ (brands, blocks, width * width): one matrix product per brand
        summed = chunk.transpose(1, 0, 2) @ by_block.reshape(n_brands, n_blocks, width * width)
        summed = summed.reshape(n_brands, len(chunk), width, width)
        fits += [fit_moments(summed[:, draw], brand_ridge) for draw in range(len(chunk))]
    return fits


def interval(values: np.ndarray, level: float = 0.95) -> tuple[np.ndarray, np.ndarray]:
    """Percentile interval across bootstrap draws (first axis)."""
    tail = (1 - level) / 2
    return np.quantile(values, tail, axis=0), np.quantile(values, 1 - tail, axis=0)

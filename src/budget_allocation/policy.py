"""What would a budget plan be worth, and does the gain hold on quarters it never saw?

The model that proposes a plan is a bad judge of that plan: any optimiser looks good on the estimates
it optimised. So every plan is also scored on quarters it never saw, by a judge that gives every brand
its own spend effects, with no pull towards an average.

The judge is a check, not an independent proof. It has the same response curves as the model, and its
effects are corrected with the same ratios, which come from the switches of all quarters. Its terms
for season and promotions are the same for every brand.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from .config import BOOTSTRAP_DRAWS, SEED
from .economics import relative_sales
from .features import Panel
from .model import N_VARYING, Fit, design_matrix, draw_block_weights, fit, refit
from .natural_experiments import calibrate

JUDGE_RIDGE = 0.05  # just enough to keep a brand without spend variation solvable


class Estimator:
    """Calibrated spend effects per brand, from any subset or reweighting of the ordinary weeks."""

    def __init__(self, panel: Panel, switches, ordinary: np.ndarray, brand_ridge: float | None):
        self.panel, self.switches, self.ordinary = panel, switches, ordinary
        self.brand_ridge = brand_ridge
        self.design = design_matrix(panel)
        self.average = fit(panel, self.design, ordinary, None)
        self.calibration = calibrate(switches, self.average.elasticity(panel))

    def raw(self, rows: np.ndarray | None = None) -> np.ndarray:
        """Regression effects before calibration, never below zero."""
        rows = self.ordinary if rows is None else rows
        fitted = fit(self.panel, self.design, rows, self.brand_ridge)
        return np.clip(fitted.elasticity(self.panel), 0.0, None)

    def calibrated(self, rows: np.ndarray | None = None) -> np.ndarray:
        """Regression effects times the ratio learned from the switches."""
        return self.raw(rows) * self.calibration.ratio

    def draws(self) -> tuple[np.ndarray, np.ndarray]:
        """Bootstrap both sources of uncertainty: quarters for the regression, brands for the switches.

        Returns calibrated effects (draws, brands, channels) and calibration ratios (draws, channels).
        """
        weights = draw_block_weights(self.panel, self.ordinary, BOOTSTRAP_DRAWS, SEED)
        own = refit(self.panel, self.design, self.ordinary, weights, self.brand_ridge)
        average = refit(self.panel, self.design, self.ordinary, weights, None)
        rng = np.random.default_rng(SEED)
        switched = self.switches["brand"].unique()
        effects, ratios = [], []
        for own_fit, average_fit in zip(own, average, strict=True):
            picked = rng.choice(switched, len(switched))
            times = np.bincount(picked, minlength=len(self.panel.brands)).astype(float)
            ratio = calibrate(self.switches, average_fit.elasticity(self.panel), times).ratio
            effects.append(np.clip(own_fit.elasticity(self.panel), 0.0, None) * ratio)
            ratios.append(ratio)
        return np.stack(effects), np.stack(ratios)

    def judge(self, rows: np.ndarray) -> np.ndarray:
        """Calibrated effects, estimated for each brand on its own. Noisy, but not pulled to the average."""
        fitted = fit(self.panel, self.design, rows, JUDGE_RIDGE)
        return self._judged(fitted)

    def judge_draws(self, rows: np.ndarray, seed: int) -> np.ndarray:
        """Bootstrap the quarters of the judge. The calibration ratios stay fixed."""
        weights = draw_block_weights(self.panel, rows, BOOTSTRAP_DRAWS, seed)
        fits = refit(self.panel, self.design, rows, weights, JUDGE_RIDGE)
        return np.stack([self._judged(fitted) for fitted in fits])

    def _judged(self, fitted: Fit) -> np.ndarray:
        return fitted.elasticity(self.panel) * self.calibration.ratio

    def halves(self) -> list[tuple[np.ndarray, np.ndarray]]:
        """(rows to choose the plan on, rows to judge it on), once in each direction."""
        odd = self.panel.block % 2 == 1
        first, second = self.ordinary & odd, self.ordinary & ~odd
        return [(first, second), (second, first)]

    def judged_halves(self) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
        """Effects to choose a plan with, then the judge's effects and draws from the other quarters."""
        return [
            (self.calibrated(choose), self.judge(judge), self.judge_draws(judge, SEED + i))
            for i, (choose, judge) in enumerate(self.halves())
        ]


def score_on_unseen_quarters(
    halves: list[tuple[np.ndarray, np.ndarray, np.ndarray]],
    choose: Callable[[np.ndarray], np.ndarray],
    value: Callable[[np.ndarray, np.ndarray], np.ndarray],
) -> tuple[np.ndarray, np.ndarray]:
    """Choose a plan on one half of the quarters, judge it on the other, then swap and take the mean.

    `halves` comes from `Estimator.judged_halves`, `choose` turns effects into a spend plan, `value`
    scores a plan under given effects. Returns the score per brand and the same for every draw.
    """
    plans = [choose(effects) for effects, _, _ in halves]
    score = np.mean([value(judge, plan) for plan, (_, judge, _) in zip(plans, halves, strict=True)], axis=0)
    draws = np.mean([value(sample, plan) for plan, (_, _, sample) in zip(plans, halves, strict=True)], axis=0)
    return score, draws


class Money:
    """Turns effects and a spend plan into weekly net sales in dollars."""

    def __init__(self, net_sales: np.ndarray, spend: np.ndarray, scale: np.ndarray):
        self.net_sales = net_sales
        self.spend, self.scale = spend[:, :N_VARYING], scale[:, :N_VARYING]

    def gain(self, effect: np.ndarray, plan: np.ndarray) -> np.ndarray:
        """Extra weekly net sales per brand under `plan`."""
        return self.net_sales * (relative_sales(effect, self.spend, plan, self.scale) - 1)

    def gain_draws(self, effects: np.ndarray, plan: np.ndarray) -> np.ndarray:
        """The same for many draws of the effects at once: (draws, brands)."""
        return self.gain(effects, plan)

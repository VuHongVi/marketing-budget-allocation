"""Every choice the analysis makes, in one place. docs/decision_log.md gives the reasons."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATABASE = Path(os.environ.get("BUDGET_DB", ROOT / "data" / "warehouse.duckdb"))
MODEL_OUTPUT = ROOT / "data" / "model_output"
FIGURES = ROOT / "figures"
METRICS = ROOT / "results" / "metrics.json"
ROBUSTNESS = ROOT / "results" / "robustness.json"

# Channel groups in model order. The first three have enough data to steer a budget.
GROUPS = ["search", "shopping_pmax", "meta", "display_video", "tiktok"]
OPTIMISED = ["search", "shopping_pmax", "meta"]
GROUP_NAMES = {
    "search": "Google Search",
    "shopping_pmax": "Shopping + PMax",
    "meta": "Meta",
    "display_video": "Display + YouTube",
    "tiktok": "TikTok",
}

# Share of last week's advertising pressure that carries over into this week.
ADSTOCK_DECAY = {
    "search": 0.1,
    "shopping_pmax": 0.1,
    "meta": 0.3,
    "display_video": 0.5,
    "tiktok": 0.4,
}

BASELINE_WEEKS = 8  # each forecast is a change against the 8 weeks before it
HORIZON_WEEKS = 8  # how far ahead each forecast looks, and the length of the holdout
ORIGIN_STEP = 2  # a new forecast origin every 2 weeks
BLOCK_WEEKS = 13  # bootstrap block: one quarter, long enough to keep week-to-week correlation

RIDGE = 5.0  # penalty on shared coefficients
# Two settings are tuned on three validation windows, all of them before the holdout.
BRAND_RIDGE_GRID = [10, 20, 50, 100, 200, None]  # pull of a brand towards the average; None = no differences
SHARE_POWER_GRID = [0.0, 0.5, 1.0]  # 0: same % effect for small and large budgets, 1: same effect per dollar
TUNING_WINDOWS = [16, 24, 32]  # each window is the 8 weeks starting this many weeks before the end

PLANNING_WEEKS = 52  # current spend and sales = average of each brand's last 52 complete weeks
MIN_SPEND_SHARE = 0.05  # a channel below 5% of spend is left alone
MIN_AD_SHARE = 0.01  # so is a brand whose ads cost less than 1% of net sales: too little to steer by
SHIFT_CAPS = [0.05, 0.10, 0.15, 0.20, 0.25, 0.30]
RECOMMENDED_CAP = 0.20

BOOTSTRAP_DRAWS = 500
SEED = 7

"""The numbers in the README, its figure and the executive report must be the ones in results/metrics.json.

Run:  python ci/check_docs.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEEKS, MARGIN = 52, 0.40


def usd(value: float, digits: int = -2) -> str:
    """Dollars rounded to hundreds, with the sign the documents use."""
    return f"{'−' if value < 0 else ''}${abs(round(value, digits)):,.0f}"


def millions(value: float, digits: int = 1) -> str:
    return f"${value / 1e6:.{digits}f}M"


def expected_phrases(m: dict) -> dict[str, list[str]]:
    plan, switches, returns = m["recommended"]["brand_plan"], m["switches"], m["marginal_roas"]
    single, test, holdout = (
        m["recommended"]["single_rule"],
        m["geo_test"]["recommended"],
        m["validation"]["holdout"],
    )
    gain, low, high = (plan[k] for k in ("weekly_gain_usd", "gain_low_usd", "gain_high_usd"))
    shared = [
        usd(plan["weekly_moved_usd"]),
        f"{m['recommended']['moved_share_of_spend']:.1%} of the budget",
        usd(gain),
        f"{usd(low)} to {usd(high)}",
        millions(gain * WEEKS),
        millions(gain * WEEKS * MARGIN, 2),
        f"{millions(low * WEEKS * MARGIN, 2)} to {millions(high * WEEKS * MARGIN, 2)}",
        f"{single['n_brands_losing']} of {single['n_brands_moved']} shops",
        f"{m['recommended']['n_brands_for_80pct_of_gain']} shops",
        f"{switches['n_switches']}",
        usd(plan["unseen_gain_usd"], -3),
        *(f"{returns[g]['share_of_spend_below_break_even']:.0%}" for g in returns),
        f"${returns['search']['median_before_calibration']:.2f}",
        f"${returns['search']['median']:.2f}",
    ]
    readme = [
        f"{plan['n_brands_moved']} of {m['portfolio']['n_businesses']} shops",
        f"{millions(m['portfolio']['weekly_spend_usd'], 2)} a week",
        *(f"${returns[g]['median_before_calibration']:.2f} | ${returns[g]['median']:.2f}" for g in returns),
        f"{switches['n_brands_with_switches']} shops",
        f"Search keeps {switches['ratios']['search']['ratio']:.0%}",
        f"Shopping and Meta {switches['ratios']['meta']['ratio']:.0%}",
        f"factor of {m['simulation']['regression_over_truth']:.1f}",
        f"estimate by {m['simulation']['calibrated_over_truth']:.2f}",
        f"{holdout['partially_pooled']['median_ape']:.0%} error against {holdout['naive']['median_ape']:.0%}",
        f"effect is {test['power']:.0%}",
        f"1 of {m['geo_test']['n_brands_testable']} shops",
    ]
    report = [
        f"{plan['n_brands_moved']} of the {m['portfolio']['n_businesses']} shops",
        f"{millions(low * WEEKS)} to {millions(high * WEEKS)}",
        f"about {-switches['average_change_weeks_1_to_7']:.0%} of net sales",
        f"grow in {m['recommended']['brands_raising']['meta']} shops",
        f"shrink in {m['recommended']['brands_cutting']['meta']}",
        f"drop of {test['expected_drop']:.0%}",
        f"above {test['minimum_detectable_drop']:.0%}",
        f"{usd(test['weekly_meta_spend_usd'])} of Meta spend",
        f"{usd(test['weekly_sales_at_risk_usd'])} of net sales",
        f"positive in {plan['unseen_share_brands_positive']:.0%} of the shops",
    ]
    figure = [f"Correct on {switches['n_switches']} real switches"]
    return {
        "README.md": shared + readme,
        "docs/executive_report.md": shared + report,
        "docs/images/pipeline_dark.svg": figure,
        "docs/images/pipeline_light.svg": figure,
    }


def main() -> None:
    metrics = json.loads((ROOT / "results" / "metrics.json").read_text(encoding="utf-8"))
    missing = [
        f"{name}: {phrase}"
        for name, phrases in expected_phrases(metrics).items()
        for phrase in phrases
        if phrase not in (ROOT / name).read_text(encoding="utf-8")
    ]
    if missing:
        sys.exit("Numbers in the documents that do not match results/metrics.json:\n" + "\n".join(missing))
    print("The documents match results/metrics.json")


if __name__ == "__main__":
    main()

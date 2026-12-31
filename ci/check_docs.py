"""The numbers in the README, its figure and the reports must be the ones in the results folder.

Run:  python ci/check_docs.py
"""

from __future__ import annotations

import json
import sys
from collections.abc import Iterable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEEKS, MARGIN = 52, 0.40


def usd(value: float, digits: int = -2) -> str:
    """Dollars rounded to hundreds, with the sign the documents use."""
    return f"{'−' if value < 0 else ''}${abs(round(value, digits)):,.0f}"


def signed(value: float) -> str:
    """The same for a change: a gain gets a plus sign."""
    return f"{'+' if value > 0 else ''}{usd(value)}"


def span(row: dict, name: str) -> str:
    return f"{usd(row[f'{name}_low_usd'])} to {usd(row[f'{name}_high_usd'])}"


def line(cells: Iterable[str]) -> str:
    """The numbers of one table row."""
    return f"| {' | '.join(cells)} |"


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
        f"{m['recommended']['gain_share_of_net_sales']:.1%} of net sales",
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
        f"is {holdout['partially_pooled']['median_ape']:.1%}, against {holdout['naive']['median_ape']:.1%}",
        f"for all shops gets {holdout['pooled']['median_ape']:.1%}",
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
        f"lose about {usd(-single['weekly_gain_usd'], -3)} a week (95% interval {span(single, 'gain')})",
        f"{usd(test['weekly_meta_spend_usd'])} of Meta spend",
        f"{usd(test['weekly_sales_at_risk_usd'])} of net sales",
        f"positive in {plan['unseen_share_brands_positive']:.0%} of the shops",
    ]
    unseen_losers = round(single["n_brands_moved"] * (1 - single["unseen_share_brands_positive"]))
    log = [
        f"loss of {usd(-single['weekly_gain_usd'])} a week",
        f"loss in {single['n_brands_losing']} of {single['n_brands_moved']} shops",
        f"({usd(single['unseen_gain_usd'])}), but sees a loss in only {unseen_losers} of the",
    ]
    figure = [f"Correct on {switches['n_switches']} real switches"]
    return {
        "README.md": shared + readme,
        "docs/executive_report.md": shared + report,
        "docs/decision_log.md": log,
        "docs/images/pipeline_dark.svg": figure,
        "docs/images/pipeline_light.svg": figure,
    }


def every_limit(r: dict) -> list[str]:
    """One table row for each limit that was tried, strictest first, and the sentence about them."""
    rows = sorted([*r["by_off_level"], *r["other_off_levels"]], key=lambda row: row["off_level"])
    gains = [row["weekly_gain_usd"] for row in rows]
    return [
        *(
            line(
                [
                    f"{row['n_switches']} ({row['n_brands_with_switches']})",
                    f"${row['median_next_dollar']['meta']:.2f}",
                    usd(row["weekly_gain_usd"]),
                    span(row, "gain"),
                ]
            )
            for row in rows
        ),
        f"point to a gain, between {usd(min(gains))} and {usd(max(gains))} a week",
    ]


def robustness_tables(r: dict) -> dict[str, list[str]]:
    """The tables with stricter switches and with smaller budgets."""
    rows, options = r["by_off_level"], r["spend_options"].values()
    dollars = [[f"${dollar:.2f}" for dollar in row["median_next_dollar"].values()] for row in rows]
    cuts = [row["cut_below_break_even"] for row in rows]
    stricter_switches = [
        line(f"{row['n_switches']} ({row['n_brands_with_switches']})" for row in rows),
        line(usd(row["weekly_gain_usd"]) for row in rows),
        line(span(row, "gain") for row in rows),
    ]
    smaller_budgets = [
        line(signed(option["weekly_spend_change_usd"]) for option in options),
        line(signed(option["weekly_net_sales_change_usd"]) for option in options),
        line(signed(option["weekly_profit_usd"]) for option in options),
        line(span(option, "profit") for option in options),
    ]
    summary = [*every_limit(r), *smaller_budgets]
    log = [
        *every_limit(r),
        *stricter_switches,
        line(" / ".join(f"{ratio:.2f}" for ratio in row["ratio"].values()) for row in rows),
        line(" / ".join(dollar) for dollar in dollars),
        line(usd(cut["weekly_profit_usd"]) for cut in cuts),
        line(span(cut, "profit") for cut in cuts),
    ]
    return {"README.md": summary, "docs/executive_report.md": summary, "docs/decision_log.md": log}


def robustness_phrases(r: dict) -> dict[str, list[str]]:
    """The sentences about switches, single shops, smaller budgets, the first round and the test."""
    switches, unseen, options = r["switches"], r["unseen_quarters"], r["spend_options"]
    first, shops, rest = r["first_round"], r["gain_by_brand"], unseen["without_largest_brand"]
    plan, cut, strict = options["this_plan"], options["cut_below_break_even"], r["by_off_level"][-1]
    cut_unseen, plan_unseen = (o["unseen_quarters"]["weekly_profit_usd"] for o in (cut, plan))
    n_moved, rest_change = switches["n_rest_moved_over_10pct"], f"{switches['median_rest_change']:.0%}"
    ahead, share = f"{cut['share_of_versions_ahead_of_plan']:.0%}", f"{unseen['largest_brand_share']:.0%}"
    added, drift = f"{first['gain_share_of_net_sales']:.1%}", f"{first['usual_drift']:.0%}"
    visible = f"only a fall of about {first['smallest_visible_drop']:.0%} would stand out"
    largest = f"{usd(shops['largest_gain_low_usd'])} to {usd(shops['largest_gain_high_usd'])}"
    chance = [f"{row['power']:.0%}" for row in r["meta_test"]["power_by_drop"]]
    drop = [f"{row['true_drop']:.0%}" for row in r["meta_test"]["power_by_drop"]]
    readme = [
        f"but {share} of it comes from one shop",
        f"{share} of its gain comes from one shop, and it is negative in {unseen['n_brands_negative']} of",
        f"finds {signed(rest['weekly_gain_usd'])} (95% interval {span(rest, 'gain')})",
        f"{chance[0]} for the expected sales drop of {drop[0]}, {chance[1]} for {drop[1]}",
        f"it is {chance[1]}, and for {drop[2]} it is {chance[2]}",
        f"by {rest_change} in the median case",
        f"Only {switches['n_fully_off']} are complete stops or restarts, and in {n_moved} the rest",
        f"all keep {strict['ratio']['meta']:.0%}",
        f"ahead of the plan in {ahead} of the model versions",
        f"({signed(cut_unseen)} against {signed(plan_unseen)})",
        f"only {shops['n_brands_with_interval_above_zero']} of the",
        f"({usd(shops['largest_gain_usd'])} in {shops['largest_brand']}) runs from {largest}",
        f"add {added} to the sales of the {first['n_brands']} shops, and those drift by about {drift}",
        visible.capitalize(),
    ]
    report = [
        f"of expected net sales ({largest})",
        f"Only {shops['n_brands_with_interval_above_zero']} of the",
        f"{usd(first['weekly_gain_usd'])} a week expected (95% interval {span(first, 'gain')})",
        f"{visible.capitalize()}. The expected {added} is too small to confirm",
        f"these shops drift by about {drift}",
        f"the chance to see it is {chance[0]}",
        f"the chance is {chance[1]}, and for {drop[2]} it is {chance[2]}",
        f"{share} of it comes from one shop",
    ]
    log = [
        f"more than 10% in {n_moved} of the {switches['n_switches']} switches",
        f"more than 20% in {switches['n_rest_moved_over_20pct']}, by {rest_change} in the median case",
        f"Only {switches['n_fully_off']} of the {switches['n_switches']} switches are complete stops",
        f"takes {usd(-cut['weekly_spend_change_usd'])} a week out of the budget",
        f"{usd(cut['weekly_profit_usd'])} of gross profit a week against {usd(plan['weekly_profit_usd'])}",
        f"ahead in {ahead} of the model versions",
        f"brings {usd(cut_unseen)} against {usd(plan_unseen)}",
        f"{usd(first['weekly_gain_usd'])} a week ({span(first, 'gain')})",
        f"on {first['n_replays']} past windows, and these shops usually drift by {drift}",
        f"should add {added}, so the round cannot confirm the gain, and {visible}",
        f"finds {usd(unseen['weekly_gain_usd'], -3)} a week ({span(unseen, 'gain')})",
        f"negative in {unseen['n_brands_negative']} of",
        f"{share} of the total comes from {unseen['largest_brand']}",
        f"finds {usd(rest['weekly_gain_usd'])} ({span(rest, 'gain')})",
        f"the chance is {chance[1]} for {drop[1]}",
        f"{chance[2]} for {drop[2]}",
    ]
    return {"README.md": readme, "docs/executive_report.md": report, "docs/decision_log.md": log}


def missing_phrases() -> list[str]:
    metrics, robustness = (
        json.loads((ROOT / "results" / f"{name}.json").read_text(encoding="utf-8"))
        for name in ("metrics", "robustness")
    )
    expected = [expected_phrases(metrics), robustness_tables(robustness), robustness_phrases(robustness)]
    return [
        f"{name}: {phrase}"
        for documents in expected
        for name, phrases in documents.items()
        for phrase in phrases
        if phrase not in (ROOT / name).read_text(encoding="utf-8")
    ]


def main() -> None:
    missing = missing_phrases()
    if missing:
        sys.exit("Numbers in the documents that do not match the results:\n" + "\n".join(missing))
    print("The documents match results/metrics.json and results/robustness.json")


if __name__ == "__main__":
    main()
